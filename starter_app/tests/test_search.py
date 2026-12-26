"""Exercise the real adapter with sanitized provider-shaped fixtures and no network."""
import json
import os
import threading
import time
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from unittest.mock import patch
from urllib.error import HTTPError

from travel.engine import compare
from travel.providers import ProviderError
from travel.search import LiveSearch
from test_providers import FLIGHT_OUT, FLIGHT_BACK, HOTELS, live_query


def fixture(params, key, **kwargs):
    if params["engine"] == "google_hotels":
        return {"properties": HOTELS["properties"][:2]}
    return FLIGHT_OUT if params["departure_id"] == "DFW" else FLIGHT_BACK


class SearchTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, SERPAPI_KEY="local-test")
        env.start()
        self.addCleanup(env.stop)
        self.now = 0
        self.service = LiveSearch(ttl=60, capacity=2, clock=lambda: self.now)
        self.addCleanup(self.service.close)
        self.query = live_query()

    def test_reprice_expire_refresh_and_separate_dates(self):
        with patch("travel.providers._request", side_effect=fixture) as calls:
            first = self.service.search(self.query)
            self.assertEqual(calls.call_count, 3)
            self.now = 15
            edited = dict(self.query, point_value_cents=3, card_name="Personal", award_points_balance=42)
            hit = self.service.search(edited)
            self.assertEqual(hit.report["request_count"], 0)
            self.assertEqual(hit.report["cache"], "hit")
            self.assertEqual(hit.report["age_seconds"], 15)
            self.assertEqual(hit.flights[0]["observed_utc"], first.flights[0]["observed_utc"])
            def cost(q, data):
                return compare(q, data.flights, data.hotels)["flights"][0]["cash_after_rewards_estimate_usd"]
            self.assertNotEqual(cost(edited, hit), cost(self.query, first))
            self.assertNotIn("Personal", repr(self.service.cache))
            self.assertNotIn("local-test", repr(self.service.cache))
            self.service.search(dict(edited, return_date="2027-03-16"))
            self.assertEqual(calls.call_count, 6)
            self.now = 60
            self.service.search(edited)
            self.assertEqual(calls.call_count, 9)
            refreshed = self.service.search(edited, refresh=True)
            self.assertEqual(refreshed.report["cache"], "refresh")
            self.assertEqual(calls.call_count, 12)
            self.assertTrue(all(c.args[0]["no_cache"] == "true" for c in calls.call_args_list[-3:]))
            self.service.search(dict(edited, travelers=2))
            self.service.search(dict(edited, travelers=3))
            self.assertEqual(len(self.service.cache), 2)

    def test_nonstop_search_has_separate_cache_and_rejects_connections(self):
        with patch("travel.providers._request", side_effect=fixture) as calls:
            self.assertTrue(self.service.search(self.query).flights)
            nonstop = dict(self.query, nonstop=True)
            self.assertFalse(self.service.search(nonstop).flights)
            self.assertEqual(calls.call_count, 6)
            for call in calls.call_args_list[-3:]:
                params = call.args[0]
                if params["engine"] == "google_flights":
                    self.assertEqual(params["stops"], 1)
            self.assertTrue(self.service.search(self.query).flights)
            self.assertEqual(calls.call_count, 6)

    def test_shared_work_and_parallel_legs(self):
        barrier = threading.Barrier(3)
        joined = threading.Event()

        class Joined(Future):
            def result(self, timeout=None):
                joined.set()
                return super().result(timeout)


        def respond(params, key, **kwargs):
            barrier.wait(timeout=3)
            self.assertTrue(joined.wait(timeout=3))
            return fixture(params, key)
        with patch("travel.search.Future", Joined), patch(
                "travel.providers._request", side_effect=respond) as calls, ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.service.search, self.query)
            second = pool.submit(self.service.search, dict(self.query, point_value_cents=2))
            results = [first.result(timeout=5), second.result(timeout=5)]
            self.assertEqual(calls.call_count, 3)
            self.assertEqual({r.report["cache"] for r in results}, {"miss", "shared"})
            self.assertEqual(sum(r.report["request_count"] for r in results), 3)
            self.assertTrue(all(r.flights and r.hotels for r in results))

    def test_partial_empty_and_failure_are_not_cached(self):
        for kind in ("partial", "empty", "failed"):
            with self.subTest(kind=kind):
                def broken(params, key, **kwargs):
                    if kind == "empty":
                        return {}
                    if kind == "failed" or params["engine"] == "google_hotels":
                        raise TimeoutError("private")
                    return fixture(params, key)
                with patch("travel.providers._request", side_effect=broken):
                    result = self.service.search(self.query, refresh=True)
                self.assertEqual(result.report["status"], kind)
                self.assertFalse(self.service.cache)
                with patch("travel.providers._request", side_effect=fixture) as calls:
                    self.assertEqual(self.service.search(self.query).report["status"], "complete")
                    self.assertEqual(calls.call_count, 3)

    def test_refresh_wins_over_older_inflight_work(self):
        waiting, release = threading.Event(), threading.Event()
        def respond(params, key, **kwargs):
            if params["engine"] == "google_hotels" and not params.get("no_cache"):
                waiting.set()
                release.wait(3)
                return {"properties": [{"name": "Old price", "total_rate": {"extracted_lowest": 10}}]}
            return fixture(params, key)
        with patch("travel.providers._request", side_effect=respond), ThreadPoolExecutor(1) as pool:
            old = pool.submit(self.service.search, self.query)
            self.assertTrue(waiting.wait(2))
            try:
                fresh = self.service.search(self.query, refresh=True)
            finally:
                release.set()
            self.assertNotEqual(old.result(3).hotels, fresh.hotels)
            hit = self.service.search(self.query)
            self.assertEqual(hit.report["cache"], "hit")
            self.assertEqual(hit.hotels, fresh.hotels)

    def test_timeout_keeps_completed_hotels_and_discards_late_flights(self):
        service = LiveSearch(deadline=0.3)
        self.addCleanup(service.close)
        release = threading.Event()
        def respond(params, key, timeout):
            if params["engine"] == "google_flights":
                release.wait(3)
            return fixture(params, key)
        with patch("travel.providers._request", side_effect=respond):
            start = time.monotonic()
            try:
                result = service.search(self.query)
                self.assertLess(time.monotonic() - start, 2)
                self.assertEqual(result.report["status"], "partial")
                self.assertFalse(result.flights)
                self.assertTrue(result.hotels)
            finally:
                release.set()

    def test_non_retryable_statuses_and_retry_after(self):
        for code, headers in [(400, {}), (401, {}), (403, {}), (429, {}), (503, {"Retry-After": "8"})]:
            with self.subTest(code=code):
                def respond(params, key, **kwargs):
                    if params["engine"] == "google_hotels":
                        raise HTTPError("private", code, "private", headers, None)
                    return fixture(params, key)
                with patch("travel.providers._request", side_effect=respond) as calls:
                    result = self.service.search(self.query)
                self.assertEqual(calls.call_count, 3)
                self.assertEqual(result.report["status"], "partial")
                self.assertNotIn("private", str(result.details))
                if code == 429:
                    self.assertEqual(result.details[0]["code"], "rate_limited")

    def test_retry_and_second_page_share_one_spare_attempt(self):
        from travel.providers import SearchBudget, live_offers
        def advance(t):
            self.now += t
        budget = SearchBudget(clock=lambda: self.now, sleep=advance, refresh=True)
        first = {**HOTELS, "serpapi_pagination": {"next_page_token": "page2"}}
        retry = HTTPError("private", 503, "private", {}, None)
        details = []
        with patch("travel.providers._request", side_effect=[retry, FLIGHT_OUT, FLIGHT_BACK, first]) as calls:
            flights, hotels, _ = live_offers(self.query, budget=budget, warning_details=details)
        self.assertTrue(flights and hotels)
        self.assertEqual(self.now, 0.25)
        self.assertEqual(calls.call_count, 4)
        self.assertTrue(all(c.args[0]["no_cache"] == "true" for c in calls.call_args_list))
        self.assertEqual(details[0]["cause"], "request_limit")
        self.assertEqual(calls.call_args_list[-1].kwargs["timeout"], 19.75)

    def test_deadline_skips_backoff_and_late_success(self):
        from travel.providers import SearchBudget
        budget = SearchBudget(clock=lambda: self.now, deadline=0.2)
        def late(*args, **kwargs):
            self.now += 1
            return HOTELS
        params = {"engine": "google_hotels"}
        with patch("travel.providers._request", side_effect=HTTPError("x", 502, "", {}, None)) as calls:
            with self.assertRaises(ProviderError):
                budget.fetch(params, "fake")
            self.assertEqual(calls.call_count, 1)
        with patch("travel.providers._request", side_effect=late) as calls:
            for _ in range(2):
                with self.assertRaises(ProviderError) as exc:
                    budget.fetch(params, "fake")
                self.assertEqual(exc.exception.code, "provider_timeout")
            self.assertEqual(calls.call_count, 1)

    def test_documented_response_shapes_preserve_missing_costs_and_times(self):
        from pathlib import Path
        sample = json.loads((Path(__file__).parent / "fixtures/serpapi.json").read_text(encoding="utf-8"))
        def respond(params, key, **kwargs):
            return sample["hotel" if params["engine"] == "google_hotels" else "flight"]
        with patch("travel.providers._request", side_effect=respond):
            result = self.service.search(self.query)
        flight, hotel = result.flights[0], result.hotels[0]
        self.assertEqual(flight["provider_processed_utc"], "2023-10-02T05:42:48+00:00")
        self.assertNotEqual(flight["observed_utc"], flight["provider_processed_utc"])
        self.assertIsNone(flight["quote_utc"])
        self.assertIsNone(flight["checked_bag_per_traveler_usd"])
        self.assertIsNone(hotel["provider_processed_utc"])
        self.assertIsNone(hotel["mandatory_fees_usd"])
        self.assertEqual(hotel["stay_rate_usd"], 374)
        self.assertEqual(hotel["stay_rate_before_taxes_usd"], 309)

    def test_disabled_reuse_and_dependent_refresh_page(self):
        service = LiveSearch()
        self.addCleanup(service.close)
        def respond(params, key, **kwargs):
            if params["engine"] != "google_hotels":
                return fixture(params, key)
            if "next_page_token" not in params:
                return {"properties": [], "serpapi_pagination": {"next_page_token": "next"}}
            self.assertEqual(params["next_page_token"], "next")
            return fixture(params, key)
        with patch("travel.providers._request", side_effect=respond) as calls:
            service.search(self.query)
            service.search(self.query)
            self.assertEqual(calls.call_count, 8)
            result = service.search(self.query, refresh=True)
            self.assertEqual(result.report["hotel_requests"], 2)
            self.assertTrue(all(c.args[0]["no_cache"] == "true" for c in calls.call_args_list[8:]))
        self.assertFalse(service.cache)
