import json
import os
from unittest.mock import patch
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from server import Handler


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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

    def test_live_failure_is_distinct_from_invalid_input_and_empty_results(self):
        status, result = self.live_search([TimeoutError("private"), {"error": "private"}])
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
