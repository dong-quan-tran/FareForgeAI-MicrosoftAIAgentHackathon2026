"""Optional SerpApi adapter; requires user's own authorized API key.

Flight route uses TWO SEPARATE ONE-WAY SEARCHES, NOT A ROUND-TRIP BOOKING
QUOTE. Hotel listings may omit mandatory fees, taxes and exact room terms.
No scraping, bookings, payment collection, or unauthorized API access.
"""
from __future__ import annotations

import json
import os
import time
from time import monotonic
from concurrent.futures import TimeoutError as FutureTimeout
from threading import Lock
from datetime import date, datetime, timezone
from heapq import nsmallest
from typing import NamedTuple
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import Request, urlopen
from .engine import airports, hotel_city, number
from .airline_points import top_compatible as top_compatible_flights
from .hotel_points import TOP_HOTELS, card_count as hotel_card_count, top_compatible

ENDPOINT = "https://serpapi.com/search.json"
HOTEL_SEARCH_NAMES = {"DALLAS": "Dallas hotels", "NYC": "New York City hotels", "TYO": "Tokyo hotels", "LAS": "Las Vegas hotels"}
CITY_PRIMARY_AIRPORT = {"DALLAS": "DFW", "NYC": "JFK", "NEW YORK": "JFK", "TYO": "HND", "TOKYO": "HND", "LAS VEGAS": "LAS"}
FLIGHT_SOURCE = "Google Flights search via SerpApi"
HOTEL_SOURCE = "Google Hotels search via SerpApi"
LIVE_STATUS = "LIVE SEARCH ESTIMATE / NOT CHECKOUT VERIFIED"


def _request(params: dict, key: str, *, timeout=20) -> dict:
    url = ENDPOINT + "?" + urlencode({**params, "api_key": key})
    request = Request(url, headers={"User-Agent": "HackathonTravelAgent/1.0"})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


class ProviderError(ValueError):
    """Only expose fixed messages to callers, never upstream bodies or request URLs."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _fetch(params: dict, key: str, *, timeout=20) -> dict:
    try:
        payload = _request(params, key, timeout=timeout)
    except HTTPError as exc:
        exc.close()
        if exc.code == 429:
            raise ProviderError("rate_limited", "Provider quota or rate limit reached.") from exc
        if exc.code in (502, 503, 504) and not (exc.headers and "Retry-After" in exc.headers):
            raise ProviderError("transient", "The provider is temporarily unavailable.") from exc
        raise ProviderError("provider_rejected", "The provider rejected this search.") from exc
    except (OSError, HTTPException) as exc:
        reason = exc.reason if isinstance(exc, URLError) else exc
        if isinstance(reason, TimeoutError):
            raise ProviderError("provider_timeout", "The provider timed out.") from exc
        raise ProviderError("provider_unavailable", "Could not retrieve listings.") from exc
    except ValueError as exc:
        raise ProviderError("invalid_response", "The provider returned unreadable data.") from exc

    fields = ("properties",) if params["engine"] == "google_hotels" else ("best_flights", "other_flights")
    if not isinstance(payload, dict) or any(not isinstance(payload.get(f, []), list) for f in fields):
        raise ProviderError("invalid_response", "The provider returned an unexpected format.")
    if payload.get("error"):
        raise ProviderError("provider_rejected", "The provider rejected this search.")
    if payload and not any(f in payload for f in fields) and "search_metadata" not in payload:
        raise ProviderError("invalid_response", "The provider omitted the listing data.")
    return payload


class SearchBudget:
    """One deadline and four attempts, including any retry or second page."""

    limit = 4
    expanded = False

    def __init__(self, *, pool=None, refresh=False, deadline=20, clock=monotonic, sleep=time.sleep):
        self.pool = pool
        self.refresh = refresh
        self.clock, self.sleep = clock, sleep
        self.end = clock() + deadline
        self.lock = Lock()
        self.flight_requests = self.hotel_requests = 0
        self.extra_used = False
        self.closed = False
        self.jobs = []

    @property
    def request_count(self):
        return self.flight_requests + self.hotel_requests

    def remaining(self):
        return max(0, self.end - self.clock())

    def _attempt(self, params, key, extra=False):
        with self.lock:
            remaining = self.remaining()
            if self.closed or not remaining:
                raise ProviderError("provider_timeout", "The search deadline expired.")
            # Reserve three initial attempts even if a worker fails immediately.
            if self.request_count >= self.limit or (extra and self.extra_used):
                raise ProviderError("request_limit", "The search reached its provider request limit.")
            self.extra_used |= extra
            if params["engine"] == "google_flights":
                self.flight_requests += 1
            else:
                self.hotel_requests += 1
        payload = _fetch(params, key, timeout=remaining)
        if not self.remaining():
            raise ProviderError("provider_timeout", "The search deadline expired.")
        return {**payload, "_retrieved": _now_utc()}

    def fetch(self, params, key):
        if self.refresh:
            params = {**params, "no_cache": "true"}
        try:
            return self._attempt(params, key, extra="next_page_token" in params)
        except ProviderError as exc:
            if exc.code != "transient" or "next_page_token" in params or self.remaining() <= 0.25:
                raise
            with self.lock:
                if self.closed or self.extra_used:
                    raise
            self.sleep(0.25)
            return self._attempt(params, key, extra=True)

    def submit(self, params, key):
        # The synchronous path supports deterministic adapter tests and scripts.
        if self.pool is None:
            return lambda: self.fetch(params, key)
        job = self.pool.submit(self.fetch, params, key)
        self.jobs.append(job)

        def receive():
            try:
                return job.result(timeout=self.remaining())
            except FutureTimeout as exc:
                job.cancel()
                raise ProviderError("provider_timeout", "The search deadline expired.") from exc
        return receive

    def cancel_pending(self):
        with self.lock:
            self.closed = True
        for job in self.jobs:
            job.cancel()

    def report(self, status: str, elapsed_seconds: float) -> dict:
        with self.lock:
            return {
                "provider": "SerpApi", "status": status,
                "request_count": self.request_count, "request_limit": self.limit,
                "flight_requests": self.flight_requests, "hotel_requests": self.hotel_requests,
                "elapsed_ms": round(elapsed_seconds * 1000),
            }


def _processed(payload):
    """SerpApi processing time is not the airline or hotel's quote time."""
    metadata = payload.get("search_metadata")
    value = metadata.get("processed_at") if isinstance(metadata, dict) else None
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace(" UTC", "+00:00").replace("Z", "+00:00"))
        return stamp.astimezone(timezone.utc).isoformat() if stamp.tzinfo else None
    except (ValueError, OverflowError):
        return None


def _notice(details: list[dict], component: str, code: str, message: str, **extra) -> str:
    details.append({"component": component, "code": code, "message": message, **extra})
    return message


def _now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe_url(value: object) -> str | None:
    """Return a provider-supplied http(s) URL, or None. Never builds or guesses links."""
    if not isinstance(value, str) or len(value) > 2000:
        return None
    try:
        parts = urlsplit(value.strip())
        if parts.username is not None or any(k.lower() == "api_key" for k, _ in parse_qsl(parts.query)):
            return None
    except ValueError:
        return None
    return value.strip() if parts.scheme in {"http", "https"} and parts.netloc else None


def _search_url(payload: dict, field: str) -> str | None:
    metadata = payload.get("search_metadata")
    return _safe_url(metadata.get(field)) if isinstance(metadata, dict) else None


def _primary_airport(value: str) -> str:
    value = value.strip().upper()
    if value in CITY_PRIMARY_AIRPORT:
        return CITY_PRIMARY_AIRPORT[value]
    selected = sorted(airports(value))
    if not selected:
        raise ValueError("Invalid airport or city")
    return selected[0]


def _valid_fare(item: object) -> bool:
    if not isinstance(item, dict) or isinstance(item.get("price"), bool) or number(item.get("price")) <= 0:
        return False
    segments = item.get("flights", [])
    return isinstance(segments, list) and all(
        isinstance(segment, dict) and
        all(isinstance(segment.get(field, {}), dict) for field in ("departure_airport", "arrival_airport"))
        for segment in segments
    )


def _flight_leg_fares(payload: dict) -> list[dict]:
    items = payload.get("best_flights", []) + payload.get("other_flights", [])
    return [item for item in items if _valid_fare(item)]


def _leg_summary(item: dict, direction: str, search_url: str | None = None) -> dict:
    """Describe one one-way itinerary using only fields the provider supplied."""
    segments = [s for s in (item.get("flights") or []) if isinstance(s, dict)]
    carriers: list[str] = []
    for segment in segments:
        airline = str(segment.get("airline") or "").strip()
        if airline and airline not in carriers:
            carriers.append(airline)
    first = (segments[0].get("departure_airport") or {}) if segments else {}
    last = (segments[-1].get("arrival_airport") or {}) if segments else {}
    duration = int(number(item.get("total_duration")))
    return {
        "direction": direction,
        "carrier": " / ".join(carriers) or "Unknown airline",
        "segment_carriers": [s.get("airline") if isinstance(s, dict) else None
                             for s in (item.get("flights") or [])],
        "flight_numbers": [str(s["flight_number"])[:20] for s in segments if s.get("flight_number")],
        "from": first.get("id"), "to": last.get("id"),
        "depart_time": first.get("time"), "arrive_time": last.get("time"),
        "stops": max(0, len(segments) - 1) if segments else None,
        "duration_minutes": duration or None,
        "price_per_adult_usd": round(number(item.get("price")), 2),
        "search_url": search_url,
    }


def _flight_combo_data(outbound: dict, inbound: dict, query: dict, origin: str, destination: str, index: int,
                       observed_utc: str | None = None, out_url: str | None = None, back_url: str | None = None) -> dict:
    out_leg = _leg_summary(outbound, "outbound", out_url)
    back_leg = _leg_summary(inbound, "return", back_url)
    carriers = []
    for leg in (out_leg, back_leg):
        for name in leg["carrier"].split(" / "):
            if name not in carriers:
                carriers.append(name)
    durations = [leg["duration_minutes"] for leg in (out_leg, back_leg)]
    stops = [leg["stops"] for leg in (out_leg, back_leg)]
    return {
        "id": f"LIVE-F{index}", "source": FLIGHT_SOURCE, "carrier": " / ".join(carriers),
        "origin": origin, "destination": destination,
        "depart_date": query["depart_date"], "return_date": query["return_date"],
        "duration_minutes": sum(durations) if all(durations) else None,
        "stops": sum(stops) if all(s is not None for s in stops) else None,
        "legs": [out_leg, back_leg],
        "fare_label": "Two independent one-way search results; NOT a round-trip bookable quote",
        "price_basis": f"Searched for 1 adult, multiplied by {query['travelers']} traveler(s); party seat availability not confirmed",
        "base_per_traveler_usd": round(out_leg["price_per_adult_usd"] + back_leg["price_per_adult_usd"], 2),
        "mandatory_per_traveler_usd": None, "checked_bag_per_traveler_usd": None,
        "carry_on_per_traveler_usd": None, "carry_on_included": None,
        "checked_bag_included": None,
        "award_points_per_traveler": 0, "award_taxes_per_traveler_usd": None,
        "award_program": None, "data_status": LIVE_STATUS,
        "fees_incomplete": True, "checkout_verified": False, "booking_url": None,
        "source_url": out_url,
        "observed_utc": observed_utc or _now_utc(),
    }


def _nights(query: dict) -> int:
    try:
        return (date.fromisoformat(query["return_date"]) - date.fromisoformat(query["depart_date"])).days
    except (KeyError, ValueError):
        return 0


def _hotel_data(prop: dict, query: dict, index: int, observed_utc: str | None = None) -> dict | None:
    total_rate = prop.get("total_rate")
    if not isinstance(total_rate, dict) or isinstance(total_rate.get("extracted_lowest"), bool):
        total_rate = {}
    total = number(total_rate.get("extracted_lowest"), -1)
    before_taxes = number(total_rate.get("extracted_before_taxes_fees"), -1)
    basis = "Listing total-stay rate (lowest, after listed taxes/fees)"
    if total <= 0:
        nightly_rate = prop.get("rate_per_night")
        if not isinstance(nightly_rate, dict) or isinstance(nightly_rate.get("extracted_lowest"), bool):
            return None
        nightly = number(nightly_rate.get("extracted_lowest"), -1)
        nights = _nights(query)
        if nightly <= 0 or nights <= 0:
            return None
        total = round(nightly * nights, 2)
        nightly_before = number(nightly_rate.get("extracted_before_taxes_fees"), -1)
        before_taxes = round(nightly_before * nights, 2) if nightly_before > 0 else -1
        basis = f"Estimate: listed nightly rate × {nights} night(s); no total-stay rate supplied"
    return {"id": f"LIVE-H{index}", "source": HOTEL_SOURCE,
            "name": str(prop.get("name", "Unnamed hotel"))[:120],
            "property_type": str(prop.get("type") or "")[:40] or None,
            "city": hotel_city(query["destination"]), "checkin": query["depart_date"], "checkout": query["return_date"],
            "nights": _nights(query) or None,
            "room_type": "Unspecified listing (confirm occupancy and room type)",
            "rate_basis": basis,
            "stay_rate_usd": total, "mandatory_fees_usd": None, "refundable": None,
            "stay_rate_before_taxes_usd": before_taxes if 0 < before_taxes <= total else None,
            "max_occupancy": None, "searched_adults": query["travelers"],
            "award_points_total": 0, "award_taxes_usd": None,
            "award_program": None, "data_status": LIVE_STATUS,
            "fees_incomplete": True, "checkout_verified": False, "booking_url": None,
            "source_url": _safe_url(prop.get("link")),
            "observed_utc": observed_utc or _now_utc()}


class _Leg(NamedTuple):
    item: dict
    price: float
    destination_time: datetime


def _priced_legs(payload: dict, origin: str, destination: str, day: str, *, returning: bool) -> list[_Leg]:
    """Use the full fare as a tie-breaker so different ticket conditions stay distinct."""
    unique = {}
    for item in _flight_leg_fares(payload):
        leg = _leg_summary(item, "")
        if (leg["from"] and leg["from"] != origin) or (leg["to"] and leg["to"] != destination):
            continue
        departure = leg["depart_time"]
        if departure and str(departure)[:10] != day:
            continue
        # Both times refer to the same airport in provider local time.
        value = departure if returning else leg["arrive_time"]
        try:
            when = datetime.fromisoformat(str(value)).replace(tzinfo=None)
        except ValueError:
            # Missing times leave the independent one-way estimate unverified.
            when = datetime.max if returning else datetime.min
        unique[json.dumps(item, sort_keys=True)] = _Leg(item, leg["price_per_adult_usd"], when)
    return [unique[key] for key in sorted(unique)]


def _candidate_pairs(outbound: list[_Leg], inbound: list[_Leg]):
    """Consider every leg but materialize at most 36 pairs for card ranking."""
    returns = sorted(inbound, key=lambda leg: leg.destination_time)
    departures = sorted(outbound, key=lambda leg: leg.destination_time, reverse=True)

    def candidates():
        # As arrivals get earlier, eligible returns can only be added. Each
        # return enters once. Replacing the list preserves earlier snapshots.
        best = []
        for out in departures:
            while returns and returns[-1].destination_time > out.destination_time:
                best = sorted([*best, returns.pop()], key=lambda leg: leg.price)[:6]
            if best:
                yield out.price + best[0].price, out, best

    for _, out, options in nsmallest(6, candidates(), key=lambda row: row[0]):
        for back in options:
            yield out.item, back.item


def flight_params(query):
    origin = _primary_airport(query["origin"])
    destination = _primary_airport(query["destination"])
    common = {"engine": "google_flights", "type": 2, "currency": "USD", "gl": "us", "hl": "en", "adults": 1}
    if query.get("nonstop"):
        common["stops"] = 1
    return (
        {**common, "departure_id": origin, "arrival_id": destination, "outbound_date": query["depart_date"]},
        {**common, "departure_id": destination, "arrival_id": origin, "outbound_date": query["return_date"]},
    )


def _live_flights(query, details, outbound, inbound):
    origin, destination = _primary_airport(query["origin"]), _primary_airport(query["destination"])
    observed = max(outbound["_retrieved"], inbound["_retrieved"])
    out_url, back_url = _search_url(outbound, "google_flights_url"), _search_url(inbound, "google_flights_url")
    out_prices = _priced_legs(outbound, origin, destination, query["depart_date"], returning=False)
    back_prices = _priced_legs(inbound, destination, origin, query["return_date"], returning=True)
    if query.get("nonstop"):
        out_prices = [leg for leg in out_prices if len(leg.item.get("flights") or []) == 1]
        back_prices = [leg for leg in back_prices if len(leg.item.get("flights") or []) == 1]
    combos = [_flight_combo_data(o, i, query, origin, destination, index, observed, out_url, back_url)
              for index, (o, i) in enumerate(_candidate_pairs(out_prices, back_prices), 1)]
    for combo in combos:
        for leg, payload in zip(combo["legs"], (outbound, inbound)):
            leg["observed_utc"] = payload["_retrieved"]
            leg["provider_processed_utc"] = _processed(payload)
        times = [leg["provider_processed_utc"] for leg in combo["legs"]]
        combo["provider_processed_utc"] = min(times) if all(times) else None
        combo["quote_utc"] = None
    flights, compatible = top_compatible_flights(combos)
    notes = []
    skipped = sum(1 for payload in (outbound, inbound) for field in ("best_flights", "other_flights")
                  for item in payload.get(field, []) if not _valid_fare(item))
    if skipped:
        notes.append(_notice(details, "flights", "unpriced_listing",
                             f"Skipped {skipped} malformed or unpriced flight listing(s)."))
    if not out_prices or not back_prices:
        missing = " and ".join(name for name, legs in (("outbound", out_prices), ("return", back_prices)) if not legs)
        notes.append(_notice(details, "flights", "missing_leg",
                             f"Live flight search returned no priced {missing} listings for {origin} ↔ {destination} on these dates."))
    elif not flights:
        notes.append(_notice(details, "flights", "missing_leg", "No retrieved return departs after a matching outbound arrival."))
    else:
        notes.append(_shortlist_note("outbound + return pairings", len(flights), len(combos), compatible,
                                     "the airline's own program or an alliance partner on both legs"))
    return flights, notes


def _shortlist_note(kind: str, shown: int, total: int, compatible: int, how: str) -> str:
    note = (f"Showing {shown} of {total} {kind}. The lowest retrieved cash estimate is retained. "
            f"Other slots favor Chase or Amex transfer estimates via {how}, then lower prices.")
    if compatible < shown:
        note += f" Only {compatible} qualified for a transfer estimate among the displayed options."
    return note


def hotel_params(query):
    city = hotel_city(query["destination"])
    hotel_query = HOTEL_SEARCH_NAMES.get(city, query["destination"] + " hotels")
    return {"engine": "google_hotels", "q": hotel_query, "gl": "us", "hl": "en",
              "currency": "USD", "check_in_date": query["depart_date"],
              "check_out_date": query["return_date"], "adults": query["travelers"]}


def _live_hotels(query, key, details, budget, params, response):
    hotel_query = params["q"]
    properties: list[dict] = []
    priced: list[dict] = []
    seen = set()
    qualifying = 0
    notes = []
    for page in range(2):  # at most one extra page (one more API credit) to find enough card-compatible hotels
        observed = response["_retrieved"]
        records = response.get("properties", [])
        page_properties = [p for p in records if isinstance(p, dict)]
        if len(page_properties) != len(records):
            notes.append(_notice(details, "hotels", "invalid_listing",
                                 f"Skipped {len(records) - len(page_properties)} malformed hotel listing(s)."))
        for property_item in page_properties:
            # Preserve the existing request budget even when a cash-only hotel
            # displaces a compatible one or duplicate listings are collapsed.
            hotel = _hotel_data(property_item, query, len(properties) + 1, observed)
            if hotel and hotel_card_count(hotel["name"]):
                qualifying += 1
            identity = json.dumps(property_item, sort_keys=True)
            if identity in seen:
                continue
            seen.add(identity)
            properties.append(property_item)
            if hotel:
                hotel.update(provider_processed_utc=_processed(response), quote_utc=None)
                priced.append(hotel)
        if budget.expanded or page == 1 or qualifying >= TOP_HOTELS:
            break
        pagination = response.get("serpapi_pagination", {})
        token = pagination.get("next_page_token") if isinstance(pagination, dict) else None
        if not isinstance(pagination, dict) or (token is not None and not isinstance(token, str)):
            notes.append(_notice(details, "hotels", "partial_page",
                                 "Only the first page of hotels was retrieved. Invalid pagination data.",
                                 cause="invalid_response"))
            break
        if not token:
            break
        try:
            response = budget.submit({**params, "next_page_token": token}, key)()
        except ProviderError as exc:
            notes.append(_notice(details, "hotels", "partial_page",
                                 f"Only the first page of hotels was retrieved. {exc} More prices may be available.",
                                 cause=exc.code))
            break
    hotels, compatible = top_compatible(priced)
    if not properties:
        notes.append(_notice(details, "hotels", "empty_results",
                             f"Live hotel search for “{hotel_query}” returned no listings on the retrieved pages."))
    elif not priced:
        notes.append(_notice(details, "hotels", "unpriced_listing",
                             f"Live hotel search returned {len(properties)} listing(s), but none included a price for these dates."))
    else:
        if len(priced) < len(properties):
            notes.append(_notice(details, "hotels", "unpriced_listing",
                                 f"{len(properties) - len(priced)} hotel listing(s) had no price and were left out."))
        notes.append(_shortlist_note("priced hotels", len(hotels), len(priced), compatible,
                                     "the hotel chain's loyalty program"))
    if any(h["rate_basis"].startswith("Estimate") for h in hotels):
        notes.append("Some hotel totals are nightly rate × nights estimates because the provider gave no total-stay rate.")
    return hotels, notes


def live_offers(query: dict, *, budget: SearchBudget | None = None,
                warning_details: list[dict] | None = None) -> tuple[list[dict], list[dict], list[str]]:
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if not key:
        raise ValueError("Live mode requires SERPAPI_KEY. Copy .env.example to .env and provide your own key, or use Demo mode.")
    if budget is None:
        budget = SearchBudget()
    details = warning_details if warning_details is not None else []
    notes: list[str] = []
    errors = []

    def search(component, fetch):
        try:
            offers, messages = fetch()
            notes.extend(messages)
            return offers
        except ProviderError as exc:
            errors.append(f"{component}s ({exc})")
            notes.append(_notice(details, component + "s", exc.code,
                                 f"Live {component} search failed: {exc} No {component} results are shown. "
                                 "Demo prices were NOT substituted."))
            return []

    out, back = (budget.submit(params, key) for params in flight_params(query))
    params = hotel_params(query)
    first = budget.submit(params, key)
    try:
        flights = search("flight", lambda: _live_flights(query, details, out(), back()))
        hotels = search("hotel", lambda: _live_hotels(query, key, details, budget, params, first()))
    finally:
        if not budget.expanded:
            budget.cancel_pending()
    if len(errors) == 2:
        raise ProviderError("upstream_failure", "Live search failed for " + " and ".join(errors))
    warnings = notes + [
        "Cash minima cover retrieved listings only. Other pages may have lower prices. Points rankings cover displayed estimates only.",
        "Flights combine separate outbound and return one-way searches. These are not verified round-trip fares, and booking separately can change cost/protection.",
        "Flight prices were searched for 1 adult and multiplied by the traveler count. Seats for the whole party are not confirmed.",
        "Bag fees are not supplied by this live search. They are shown as Unknown and are NOT included in any price. Do not call this the all-in cheapest price.",
        "Hotel prices are search-listing estimates. Room type, occupancy, cancellation terms and resort/mandatory fees are not confirmed.",
        "Each flight pairing uses the same airports in reverse. Ground transfer costs are unknown and excluded.",
        "Flight and hotel points shown in live mode are ESTIMATES (cash ÷ published cents-per-point value), not real award prices. Confirm award space, partner eligibility and any transfer bonus with the program.",
    ]
    return flights, hotels, warnings
