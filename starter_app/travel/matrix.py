"""Plan first, then evaluate whole round trips under one provider budget."""
from datetime import date, timedelta
from itertools import product
import re

from .engine import CITY_AIRPORTS, compare
from .providers import (CITY_PRIMARY_AIRPORT, ProviderError, SearchBudget,
                        flight_params, hotel_params, live_offers)
from .search import partial


def resolve(value, metro):
    codes = []
    for item in value.upper().split(","):
        item = item.strip()
        primary = CITY_PRIMARY_AIRPORT.get(item, item)
        if not re.fullmatch("[A-Z]{3}", primary):
            raise ValueError("Enter three-letter airport codes or a supported city.")
        codes.append(primary)
        if metro:
            for group in CITY_AIRPORTS.values():
                if primary in group:
                    codes.extend(sorted(group - {primary}))
                    break
    codes = list(dict.fromkeys(codes))
    if len(codes) > 3:
        raise ValueError("Choose at most three airports per side.")
    return codes


def signature(params):
    return tuple(sorted(params.items()))


def plan(request):
    days = request.get("flex_days", 0)
    if type(days) is not int or days not in (0, 1, 2):
        raise ValueError("Choose zero, one or two flexible days.")
    for field in ("origin_metro", "destination_metro"):
        if not isinstance(request.get(field, False), bool):
            raise ValueError("Metro options must be true or false.")
    origins = resolve(request["origin"], request.get("origin_metro"))
    destinations = resolve(request["destination"], request.get("destination_metro"))
    if set(origins) & set(destinations):
        raise ValueError("Departure and destination airports must be different.")
    start, end = (date.fromisoformat(request[k]) for k in ("depart_date", "return_date"))
    if end <= start:
        raise ValueError("Return date must be after departure date.")
    rows, projected, scheduled = [], set(), set()
    shifts = [0] + [s for n in range(1, days + 1) for s in (-n, n)]
    for shift, origin, destination in product(shifts, origins, destinations):
        try:
            depart, back = ((d + timedelta(days=shift)).isoformat() for d in (start, end))
        except OverflowError as exc:
            raise ValueError("Flexible dates fall outside the calendar.") from exc
        row = dict(origin=origin, destination=destination, depart_date=depart, return_date=back)
        trip = {**request, **row}
        keys = {signature(p) for p in (*flight_params(trip), hotel_params(trip))}
        projected.update(keys)
        if len(scheduled | keys) <= MatrixBudget.limit:
            scheduled.update(keys)
            row["planned"] = True
        else:
            row["planned"] = False
        rows.append(row)
    return dict(origins=origins, destinations=destinations, rows=rows,
                projected=len(projected), limit=len(scheduled) if len(rows) > 1 else SearchBudget.limit)


class MatrixBudget(SearchBudget):
    """Reserve quota for distinct routes and stays. No retries or pagination."""
    expanded = True
    limit = 15

    def __init__(self, service, refresh):
        super().__init__(pool=service.pool, refresh=refresh, deadline=service.deadline, clock=service.clock)
        self.extra_used = True
        self.responses = {}

    def submit(self, params, key):
        token = signature(params)
        if token not in self.responses:
            self.responses[token] = super().submit(params, key)
        return self.responses[token]


def check_arrival(result):
    for flight in result["flights"]:
        arrival = flight["legs"][0].get("arrive_time")
        if arrival and str(arrival)[:10] != result["query"]["depart_date"]:
            result["warnings"].append("An outbound flight arrives on a different day. "
                                      "Check hotel dates before booking. The stay starts on departure day.")
            return True
    return False


def search_matrix(service, query, matrix, *, refresh=False):
    start = service.clock()
    budget = MatrixBudget(service, refresh)
    attempted = successful = 0
    best = None
    rank = (3, 0)
    incomplete = False
    try:
        stopped = False
        for index, row in enumerate(matrix["rows"]):
            row.update(status="unsearched", price=None)
            if stopped or not row["planned"] or not budget.remaining():
                continue
            trip = {**query, **{k: row[k] for k in ("origin", "destination", "depart_date", "return_date")}}
            attempted += 1
            details = []
            try:
                flights, hotels, notes = live_offers(trip, budget=budget, warning_details=details)
            except ProviderError as exc:
                flights, hotels, notes = [], [], [str(exc)]
            result = compare(trip, flights, hotels, notes)
            result["warning_details"] = details
            row["arrival_change"] = check_arrival(result)
            row["price"] = result["summary"]["known_trip_cash_usd"]
            incomplete |= partial(details)
            if any(d["code"] in {"rate_limited", "provider_rejected"} for d in details):
                stopped = True
                matrix["stopped"] = "Provider refused a request. Further routes were skipped."
            if row["price"] is not None:
                successful += 1
                row["status"] = "complete" if result["summary"]["price_complete"] else "unknown fees"
                candidate = (0, row["price"])
            else:
                row["status"] = "failed" if partial(details) else "no result"
                candidate = (1 if flights or hotels else 2, 0)
            if candidate < rank:
                best, rank = result, candidate
                matrix["selected"] = index
    finally:
        budget.cancel_pending()
    if best is None:
        raise ProviderError("provider_timeout", "Search deadline expired before the first route.")
    matrix.update(attempted=attempted, successful=successful)
    incomplete |= attempted < len(matrix["rows"])
    report = budget.report("partial" if incomplete else "complete" if successful else "empty",
                           service.clock() - start)
    chosen = best["query"]
    report.update(cache="refresh" if refresh else "miss", age_seconds=0, request_limit=matrix["limit"],
                  scope=dict(origin=chosen["origin"], destination=chosen["destination"],
                             hotel_query=hotel_params(chosen)["q"], flight_adults=1,
                             hotel_adults=chosen["travelers"], currency="USD", locale="en-US",
                             flight_basis="two_one_way"))
    if matrix.get("stopped"):
        best["warnings"].append(matrix["stopped"])
    best.update(matrix=matrix, provider_search=report, partial_results=incomplete)
    return best
