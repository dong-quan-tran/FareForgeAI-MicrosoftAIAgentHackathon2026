import json
import os
from unittest.mock import patch
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from server import Handler, LiveSearch


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ordered response scripts use a single worker. Parallelism is tested in test_search.
        service = LiveSearch(workers=1)
        cls.addClassCleanup(service.close)
        service_patch = patch.object(Handler, "searches", service)
        service_patch.start()
        cls.addClassCleanup(service_patch.stop)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def test_health(self):
        with urlopen(self.base + "/api/health", timeout=5) as resp:
            self.assertTrue(json.load(resp)["ok"])

    def test_static_html(self):
        with urlopen(self.base + "/", timeout=5) as resp:
            text = resp.read().decode()
        self.assertIn("FareForge", text)

    def test_search_api(self):
        body = json.dumps({"origin":"DALLAS","destination":"NYC", "depart_date":"2027-03-11",
                           "return_date":"2027-03-15","travelers":1,"mode":"demo"}).encode()
        req = Request(self.base + "/api/search", data=body, headers={"Content-Type":"application/json"}, method="POST")
        with urlopen(req, timeout=5) as resp:
            result = json.load(resp)
        self.assertNotIn("provider_search", result)
        self.assertGreaterEqual(len(result["flights"]), 2)
        self.assertIsNotNone(result["summary"]["modeled_trip_cash_usd"])

    def live_search(self, responses, **changes):
        body = {"origin": "DFW", "destination": "JFK", "depart_date": "2027-03-11",
                "return_date": "2027-03-15", "mode": "live", **changes}
        req = Request(self.base + "/api/search", data=json.dumps(body).encode())
        with patch.dict(os.environ, {"SERPAPI_KEY": "fake"}), patch(
                "travel.providers._request", side_effect=responses):
            try:
                with urlopen(req, timeout=5) as response:
                    return response.status, json.load(response)
            except HTTPError as exc:
                return exc.code, json.load(exc)

    def test_operator_switch_and_outage_recovery(self):
        with patch.dict(os.environ, FAREFORGE_DISABLE_LIVE="1", SERPAPI_KEY="fake"), patch.object(
                Handler.searches, "search") as search:
            status, data = self.live_search([])
            self.assertEqual((status, data["code"]), (403, "live_disabled"))
            search.assert_not_called()
            with urlopen(self.base + "/api/health", timeout=5) as response:
                self.assertFalse(json.load(response)["live_configured"])
        with patch("telemetry.print") as output:
            status, data = self.live_search([TimeoutError("private") for _ in range(3)])
            self.assertEqual(status, 502)
            event = json.loads(output.call_args.args[0])
            self.assertEqual(event["calls"], data["provider_search"]["request_count"])
            self.assertEqual(event["provider"], "failed")
            self.assertEqual(event["error"], "upstream_failure")
            self.assertNotIn("private", json.dumps(event))
            self.assertNotIn("DFW", json.dumps(event))
        self.assertEqual(self.live_search([{}, {}, {}])[0], 200)

    def test_provider_search_baseline(self):
        leg = {"best_flights": [{"price": 100}]}
        hotel = {"properties": [{"name": "Example", "total_rate": {"extracted_lowest": 300}}]}
        first = {**hotel, "serpapi_pagination": {"next_page_token": "private-token"}}
        cases = (
            ("ordinary", [leg, leg, hotel], 200, "complete", 3),
            ("paginated", [leg, leg, first, hotel], 200, "complete", 4),
            ("page timeout", [leg, leg, first, TimeoutError("private")], 200, "partial", 4),
            ("empty", [{}, {}, {}], 200, "empty", 3),
            ("outage", [TimeoutError("private"), {}, {"error": "private"}], 502, "failed", 3),
        )
        for name, responses, status, outcome, calls in cases:
            with self.subTest(name=name):
                elapsed = 0
                pending = iter(responses)

                def respond(params, key, **kwargs):
                    nonlocal elapsed
                    elapsed += 0.125
                    response = next(pending)
                    if isinstance(response, Exception):
                        raise response
                    return response

                with patch.object(Handler.searches, "clock", side_effect=lambda: elapsed):
                    code, result = self.live_search(respond)
                self.assertEqual(code, status)
                report = result["provider_search"]
                self.assertEqual(report["scope"]["origin"], "DFW")
                self.assertEqual(report["scope"]["hotel_adults"], 1)
                self.assertEqual(report["cache"], "miss")
                self.assertEqual({k: v for k, v in report.items() if k not in {"scope", "cache", "age_seconds"}}, {
                    "provider": "SerpApi", "status": outcome, "request_count": calls,
                    "request_limit": 4, "elapsed_ms": 125 * calls,
                    "flight_requests": 2,
                    "hotel_requests": 2 if calls == 4 else 1,
                })
                self.assertNotIn("private", json.dumps(result))
                if name == "page timeout":
                    self.assertEqual(result["hotels"][0]["total_cash_usd"], 300)

    def test_unsupported_scope_and_invalid_refresh_cost_nothing(self):
        for change in ({"currency": "EUR"}, {"scope": "all"}, {"refresh": "false"},
                       {"mode": "demo", "refresh": True}):
            with self.subTest(change=change):
                self.assertEqual(self.live_search([], **change)[0], 400)

    def test_live_failure_is_distinct_from_invalid_input_and_empty_results(self):
        status, result = self.live_search([TimeoutError("private"), {}, {"error": "private"}])
        self.assertEqual(status, 502)
        self.assertNotIn("private", str(result))
        self.assertEqual(result["warning_details"][0]["code"], "provider_timeout")
        self.assertEqual(self.live_search([], travelers=0)[0], 400)
        status, result = self.live_search([{}, {}, {"properties": []}])
        self.assertEqual(status, 200)
        self.assertEqual(result["flights"] + result["hotels"], [])
        self.assertEqual([d["code"] for d in result["warning_details"]], ["missing_leg", "empty_results"])
        self.assertFalse(result["partial_results"])

    def test_live_partial_page_reports_cause_without_inventing_prices(self):
        first = {"properties": [{"name": "No rate"}], "serpapi_pagination": {"next_page_token": "x"}}
        status, result = self.live_search([{}, {}, first, TimeoutError("private")])
        self.assertEqual(status, 200)
        self.assertTrue(result["partial_results"])
        self.assertEqual(result["hotels"], [])
        self.assertIsNone(result["summary"]["known_trip_cash_usd"])
        by_code = {d["code"]: d for d in result["warning_details"]}
        self.assertEqual(by_code["partial_page"]["cause"], "provider_timeout")
        self.assertIn("unpriced_listing", by_code)
        self.assertNotIn("private", str(result))

    def test_static_path_escape_blocked(self):
        with self.assertRaises(HTTPError) as ex:
            urlopen(self.base + "/%2e%2e/server.py", timeout=5)
        self.assertEqual(ex.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
