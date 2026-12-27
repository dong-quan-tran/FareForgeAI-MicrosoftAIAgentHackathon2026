"""Run without a provider key, network, Docker or installed WSGI server."""
import io
import json
import os
import unittest
from unittest.mock import patch

from staging import Application, Window

TRIP = dict(origin="DALLAS", destination="NYC", depart_date="2027-03-11",
            return_date="2027-03-15", travelers=1, mode="demo")


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.app = Application(emit=self.events.append)

    def request(self, path, data=None):
        raw = json.dumps(data).encode() if data is not None else b""
        env = {"REQUEST_METHOD": "POST" if raw else "GET", "PATH_INFO": path,
               "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw)}
        response = []
        body = b"".join(self.app(env, lambda status, headers: response.extend([status, dict(headers)])))
        self.assertEqual(response[1]["X-Request-ID"], self.events[-1]["request_id"])
        return int(response[0][:3]), body

    def test_demo_and_readiness(self):
        self.assertEqual(self.request("/api/ready")[0], 200)
        self.assertNotIn(b'value="live"', self.request("/")[1])
        for path in ("/styles.css", "/app.js", "/planner.js", "/alerts.js"):
            self.assertEqual(self.request(path)[0], 200)
        code, body = self.request("/api/search", TRIP)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["summary"]["modeled_trip_cash_usd"], 1003)
        self.app.draining = True
        self.assertEqual(self.request("/api/ready")[0], 503)
        self.assertEqual(self.request("/api/search", TRIP)[0], 503)
        self.assertEqual(self.request("/api/health")[0], 200)

    def test_no_paid_routes_even_with_credentials(self):
        with patch.dict(os.environ, SERPAPI_KEY="private-key"), patch("travel.providers._request") as call:
            for path in ("/api/search", "/api/plan", "/api/transfers"):
                self.assertEqual(self.request(path, dict(TRIP, mode="live"))[0], 403)
            call.assert_not_called()
        self.assertEqual(self.request("/api/search", dict(TRIP, award_points_balance=9827351))[0], 200)
        for value in ("9827351", "DALLAS", "private-key", "2027-03-11"):
            self.assertNotIn(value, json.dumps(self.events))
        self.assertTrue(all(e["calls"] == 0 for e in self.events))

    def test_limits_and_recovery(self):
        now = [0]
        self.app.window = Window(1, lambda: now[0])
        self.assertEqual(self.request("/api/search", TRIP)[0], 200)
        self.assertEqual(self.request("/api/search", TRIP)[0], 429)
        self.assertEqual(self.request("/api/ready")[0], 200)
        now[0] = 60
        self.assertEqual(self.request("/api/search", TRIP)[0], 200)

    def test_readiness_requires_working_pricing(self):
        with patch("staging.compare", side_effect=ValueError("unavailable pricing")):
            self.assertEqual(self.request("/api/ready")[0], 503)
            self.assertEqual(self.request("/api/health")[0], 200)
        self.assertEqual(self.request("/api/ready")[0], 200)
        self.assertEqual(self.request("/api/search", TRIP)[0], 200)

    def test_failure_and_recovery(self):
        with patch("staging.demo_offers", side_effect=OSError("private details")):
            self.assertEqual(self.request("/api/ready")[0], 503)
            code, body = self.request("/api/search", TRIP)
            self.assertEqual(code, 503)
            self.assertNotIn(b"private details", body)
        self.assertEqual(self.request("/api/ready")[0], 200)
        self.assertEqual(self.request("/api/search", ["invalid"])[0], 400)
        self.assertEqual(self.request("/api/search", {"big": "x"*20001})[0], 413)
