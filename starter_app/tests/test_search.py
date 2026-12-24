"""Exercise the real adapter with sanitized provider-shaped fixtures and no network."""
import json
import os
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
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

    def test_shared_work_and_parallel_legs(self):
        barrier = threading.Barrier(3)
        release = threading.Event()
        def respond(params, key, **kwargs):
            barrier.wait(timeout=3)
            release.wait(timeout=3)
            return fixture(params, key)
        with patch("travel.providers._request", side_effect=respond) as calls, ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.service.search, self.query)
            second = pool.submit(self.service.search, dict(self.query, point_value_cents=2))
            release.set()
            results = [first.result(timeout=5), second.result(timeout=5)]
            self.assertEqual(calls.call_count, 3)
            self.assertEqual(sum(r.report["request_count"] for r in results), 3)
            self.assertTrue(all(r.flights and r.hotels for r in results))
