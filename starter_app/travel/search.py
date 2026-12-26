"""Bounded live work for one local provider account. Never store a user's wallet."""
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FutureTimeout
from copy import deepcopy
from dataclasses import dataclass
from threading import Lock
from time import monotonic
import json
import os

from .providers import ProviderError, SearchBudget, flight_params, hotel_params, live_offers


@dataclass
class Listings:
    flights: list
    hotels: list
    warnings: list
    details: list
    report: dict
    error: str = ""


def partial(details):
    return any(d["code"] not in {"empty_results", "missing_leg", "unpriced_listing"} for d in details)


class LiveSearch:
    """Share unpriced listings. Each HTTP caller runs compare() with its own preferences."""

    def __init__(self, *, ttl=0, capacity=32, workers=3, deadline=20, clock=monotonic):
        if not (0 <= ttl <= 300 and 1 <= capacity <= 128 and 1 <= workers <= 4 and 0 < deadline <= 60):
            raise ValueError("Invalid live search limits")
        self.ttl, self.capacity, self.deadline = ttl, capacity, deadline
        self.clock = clock
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="listings")
        self.lock = Lock()
        self.cache = OrderedDict()
        self.pending = {}

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

    def _load(self, trip, refresh, start):
        budget = SearchBudget(pool=self.pool, refresh=refresh, clock=self.clock, deadline=self.deadline - (self.clock() - start))
        details = []
        error = ""
        try:
            flights, hotels, warnings = live_offers(trip, budget=budget, warning_details=details)
            status = "complete" if flights or hotels else "empty"
            if partial(details):
                status = "partial"
        except ProviderError as exc:
            flights, hotels, warnings = [], [], []
            status, error = "failed", str(exc)
        report = budget.report(status, self.clock() - start)
        outbound, _ = flight_params(trip)
        report.update(cache="refresh" if refresh else "miss", age_seconds=0,
                      scope={"origin": outbound["departure_id"], "destination": outbound["arrival_id"],
                             "flight_adults": 1, "hotel_adults": trip["travelers"],
                             "hotel_query": hotel_params(trip)["q"], "currency": "USD",
                             "locale": "en-US", "flight_basis": "two_one_way"})
        return Listings(flights, hotels, warnings, details, report, error)

    def _reuse(self, result, source, start, created):
        copy = Listings(**json.loads(result)) if isinstance(result, bytes) else deepcopy(result)
        now = self.clock()
        copy.report.update(cache=source, request_count=0, flight_requests=0, hotel_requests=0,
                           elapsed_ms=round((now - start) * 1000), age_seconds=int(now - created))
        return copy

    def search(self, query, *, refresh=False):
        if query["mode"] != "live" or not os.environ.get("SERPAPI_KEY", "").strip():
            raise ValueError("Live mode requires SERPAPI_KEY.")
        start = self.clock()
        # Baggage is priced locally. Neither it nor rewards affect the listing requests.
        trip = {k: query[k] for k in ("origin", "destination", "depart_date", "return_date", "travelers")}
        trip["nonstop"] = query.get("nonstop", False)
        params = (*flight_params(trip), hotel_params(trip))
        key = ("SerpApi", "live", *(tuple(sorted(p.items())) for p in params))
        with self.lock:
            for old, (created, _) in list(self.cache.items()):
                if start - created >= self.ttl:
                    del self.cache[old]
            if refresh:
                self.cache.pop(key, None)
            elif key in self.cache:
                self.cache.move_to_end(key)
                return self._reuse(self.cache[key][1], "hit", start, self.cache[key][0])
            pending = self.pending.get(key)
            # A force-refresh must never wait on or be overwritten by an older ordinary lookup.
            owner = pending is None or (refresh and not pending[1])
            if owner:
                future = Future()
                self.pending[key] = (future, refresh, start)
            else:
                future, _, created = pending
        if not owner:
            try:
                result = future.result(timeout=max(0, self.deadline - (self.clock() - start)))
            except FutureTimeout as exc:
                raise ProviderError("provider_timeout", "Shared search timed out.") from exc
            return self._reuse(result, "shared", start, created)

        try:
            result = self._load(trip, refresh, start)
            encoded = None
            if self.ttl and result.flights and result.hotels and not result.details:
                encoded = json.dumps(vars(result), separators=(",", ":")).encode()
            with self.lock:
                if (encoded and len(encoded) <= 256 * 1024 and self.clock() - start < self.ttl
                        and self.pending.get(key, (None,))[0] is future):
                    self.cache[key] = (start, encoded)
                    while len(self.cache) > self.capacity:
                        self.cache.popitem(last=False)
            future.set_result(result)
            return result
        except Exception as exc:
            future.set_exception(exc)
            raise
        finally:
            with self.lock:
                if self.pending.get(key, (None,))[0] is future:
                    del self.pending[key]
