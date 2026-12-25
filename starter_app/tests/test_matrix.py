"""Offline coverage of resolved routes, matching stays and provider limits."""
import os
import unittest
from unittest.mock import patch

from travel.matrix import plan, search_matrix
from travel.search import LiveSearch
from test_providers import live_query


def provider(params, key, **kwargs):
    if params["engine"] == "google_hotels":
        rate = 100 if params["check_in_date"] == "2027-03-12" else 300
        return {"properties": [{"name": "Test", "total_rate": {"extracted_lowest": rate}}],
                "serpapi_pagination": {"next_page_token": "skip"}}
    start, end = params["departure_id"], params["arrival_id"]
    day = params["outbound_date"]
    return {"best_flights": [{"price": 50 if "DAL" in (start, end) else 120, "flights": [
        {"airline": "Test", "departure_airport": {"id": start, "time": day + " 06:00"},
         "arrival_airport": {"id": end, "time": day + " 08:00"}}]}]}


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.service = LiveSearch()
        self.addCleanup(self.service.close)
        env = patch.dict(os.environ, SERPAPI_KEY="mock")
        env.start()
        self.addCleanup(env.stop)

    def run_search(self, **changes):
        query = dict(live_query(), **changes)
        with patch("travel.providers._request", side_effect=provider) as calls:
            result = search_matrix(self.service, query, plan(query), refresh=True)
            self.assertTrue(all(c.args[0]["no_cache"] == "true" for c in calls.call_args_list))
            self.assertEqual(calls.call_count, result["provider_search"]["request_count"])
            return result

    def test_dal_beats_dfw_with_matching_stay(self):
        result = self.run_search(origin="DFW, DAL,DFW", flex_days=1)
        self.assertEqual(result["query"]["origin"], "DAL")
        self.assertEqual(result["hotels"][0]["checkin"], "2027-03-12")
        self.assertEqual(result["hotels"][0]["checkout"], "2027-03-16")
        self.assertEqual(result["summary"]["known_trip_cash_usd"], 200)
        self.assertEqual(result["provider_search"]["hotel_requests"], 3)
        self.assertEqual(result["matrix"]["successful"], 6)

    def test_large_metro_grid_and_shared_hotel(self):
        result = self.run_search(origin_metro=True, destination_metro=True, flex_days=2)
        grid = result["matrix"]
        self.assertEqual((grid["projected"], len(grid["rows"])), (65, 30))
        self.assertEqual(grid["attempted"], 6)
        self.assertEqual(result["provider_search"]["request_count"], 13)
        self.assertTrue(result["partial_results"])
        self.assertEqual([r["status"] for r in grid["rows"]],
                         ["unknown fees"] * 6 + ["unsearched"] * 24)

    def test_exact_airports_and_list_order(self):
        grid = self.run_search(origin="DAL", destination="NRT", flex_days=2)["matrix"]
        self.assertEqual(grid["successful"], 5)
        self.assertEqual({(r["origin"], r["destination"]) for r in grid["rows"]}, {("DAL", "NRT")})
        self.assertEqual(plan(dict(live_query(), destination="HND", destination_metro=True))
                         ["destinations"], ["HND", "NRT"])
        result = self.run_search(destination="EWR, JFK, EWR")
        self.assertEqual(result["matrix"]["destinations"], ["EWR", "JFK"])
        self.assertEqual(result["provider_search"]["hotel_requests"], 1)
        self.assertEqual(result["hotels"][0]["city"], "NYC")

    def test_invalid_expansion(self):
        for changes in (dict(origin="DFW,"), dict(destination="DFW"), dict(flex_days=True),
                        dict(origin_metro=1), dict(flex_days=3), dict(destination="LAS,SFO,JFK,EWR"),
                        dict(return_date="2027-03-11"), dict(return_date="9999-12-31", flex_days=1)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                plan(dict(live_query(), **changes))

    def test_failure_empty_and_overnight(self):
        def respond(params, key, **kwargs):
            if params.get("departure_id") == "DFW":
                raise OSError()
            if params.get("departure_id") == "SFO":
                return {}
            data = provider(params, key)
            if params.get("departure_id") == "DAL":
                data["best_flights"][0]["flights"][0]["arrival_airport"]["time"] = "2027-03-12 04:00"
            return data

        query = dict(live_query(), origin="DFW,SFO,DAL")
        with patch("travel.providers._request", side_effect=respond):
            result = search_matrix(self.service, query, plan(query))
        self.assertEqual([r["status"] for r in result["matrix"]["rows"]],
                         ["failed", "no result", "unknown fees"])
        self.assertEqual(result["matrix"]["selected"], 2)
        self.assertTrue(any("Check hotel dates" in w for w in result["warnings"]))
        self.assertTrue(result["partial_results"])

    def test_rejection_stops_remaining_routes(self):
        query = dict(live_query(), flex_days=2)
        with patch("travel.providers._request", return_value={"error": "rejected"}) as calls:
            result = search_matrix(self.service, query, plan(query))
        self.assertLessEqual(calls.call_count, 3)
        self.assertEqual(result["matrix"]["attempted"], 1)
        self.assertEqual(result["matrix"]["successful"], 0)
        self.assertIsNone(result["summary"]["known_trip_cash_usd"])
        self.assertTrue(result["partial_results"])
