import unittest

from travel.loyalty import Catalog


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog("unused.json")
        self.routes = [{"program": p, "points": 1, "program_points": 1} for p in "abc"]
        self.catalog.data = {
            "checked_on": "2026-01-01",
            "valuation_source": {"name": "Fixture", "url": "https://example.org"},
            "programs": {p: {"name": p, "short": p, "cents_per_point": 1} for p in "abc"},
            "cards": {"test": {"name": "Test", "short": "T", "increment": 1000,
                               "partners": self.routes, "source_url": "https://example.org/card",
                               "source_updated": "2025-12-01"}},
        }

    def test_minimum_reverses_raw_preference(self):
        self.routes[0].update(program_points=2, minimum=5000)
        result = self.catalog.estimate([("a", ["b"], 12, "stay")])
        self.assertEqual(result["lowest_card_points"], 2000)
        self.assertEqual(result["programs"][0]["program"], "b")

    def test_minimum_must_also_meet_the_increment(self):
        self.routes[0].update(minimum=1250, increment=500)
        result = self.catalog.estimate([("a", [], 1, "stay")])
        self.assertEqual(result["lowest_card_points"], 1500)

    def test_shared_partner_rounds_once(self):
        result = self.catalog.estimate([("a", ["c"], 4, "out"), ("b", ["c"], 6, "back")])
        self.assertEqual(result["lowest_card_points"], 1000)
        self.assertEqual(result["programs"][0]["covers"], ["out", "back"])

    def test_own_program_wins_rounded_tie(self):
        self.routes[1]["program_points"] = 2
        result = self.catalog.estimate([("a", ["b"], 8, "out")])
        self.assertEqual(result["programs"][0]["program"], "a")

    def test_ratio_and_transfer_evidence(self):
        for points, units, expected in [(1, 1, 1600), (1, 2, 800), (5, 4, 2000)]:
            self.routes[0].update(points=points, program_points=units, increment=200)
            result = self.catalog.estimate([("a", [], 16, "stay")])
            transfer = result["programs"][0]["transfer"]
            self.assertEqual(transfer["card_points"], expected)
            self.assertEqual(transfer["increment"], 200)
            self.assertEqual(transfer["catalog_checked_on"], "2026-01-01")

    def test_missing_price(self):
        for cash in (0, True, float("nan"), float("inf")):
            self.assertIsNone(self.catalog.estimate([("a", [], cash, "stay")]))


class RateTests(unittest.TestCase):
    def setUp(self):
        from datetime import datetime, timedelta, timezone
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        import os

        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "feed.json"
        env = patch.dict(os.environ, {"FAREFORGE_RATE_FILE": str(self.path)})
        env.start()
        self.addCleanup(env.stop)
        now = datetime.now(timezone.utc)
        self.past = (now - timedelta(days=2)).isoformat()
        self.future = (now + timedelta(days=1)).isoformat()
        self.row = dict(issuer="amex_mr", program="hilton", effective_at=self.past,
                        verified_at=now.isoformat(), source_url="https://example.org/feed",
                        points=1, program_points=1, minimum=1000, increment=1000)

    def quote(self):
        import json
        from travel.rates import refresh
        self.path.write_text(json.dumps([self.row]), encoding="utf-8")
        payload = dict(travelers=1, flights=[], hotels=[dict(name="Hilton", basis=200)])
        return refresh(payload)["hotels"][0]["programs"][0]["transfer"]

    def test_rate_change_and_expired_bonus(self):
        self.assertEqual(self.quote()["card_points"], 50000)
        self.row["program_points"] = 2
        self.assertEqual(self.quote()["card_points"], 25000)
        self.row["bonus"] = dict(starts_at=self.past, expires_at=self.future, program_points=4)
        self.assertEqual(self.quote()["card_points"], 13000)
        self.row["bonus"]["expires_at"] = self.row["verified_at"]
        expired = self.quote()
        self.assertEqual(expired["card_points"], 25000)
        self.assertIsNone(expired["bonus_expires_at"])

    def test_stale_and_unavailable(self):
        from travel.hotel_points import estimate
        self.row["verified_at"] = self.past
        self.assertIn("stale feed", self.quote()["status"])
        self.path.unlink()
        result = estimate("Hilton", 200)
        self.assertEqual(result["lowest_card_points"], 25000)
        self.assertIn("feed unavailable", result["programs"][0]["transfer"]["status"])

    def test_unknown_issuer_and_invalid_evidence(self):
        self.row["issuer"] = "unknown"
        self.assertIn("missing route", self.quote()["status"])
        self.row["issuer"] = "amex_mr"
        for value in (0, True, -1, 0.5):
            self.row["increment"] = value
            self.assertIn("invalid evidence", self.quote()["status"])
        del self.row["source_url"]
        self.assertIn("invalid evidence", self.quote()["status"])

    def test_every_segment_requires_a_common_program(self):
        from travel.airline_points import estimate
        leg = dict(carrier="United", price_per_adult_usd=100)
        for carrier in ("Spirit", "Delta", None, "", "United / Spirit", "United operated by Delta"):
            leg["segment_carriers"] = ["United", carrier]
            self.assertIsNone(estimate({"legs": [leg]}, 1))
        leg["segment_carriers"] = ["United", "Air Canada"]
        self.assertIsNotNone(estimate({"legs": [leg]}, 1))

    def test_snapshot_is_consistent_across_offers(self):
        from travel.rates import snapshot
        self.quote()
        with snapshot():
            self.row["program_points"] = 2
            self.assertEqual(self.quote()["card_points"], 50000)
        self.assertEqual(self.quote()["card_points"], 25000)

    def test_invalid_refresh(self):
        from travel.rates import refresh
        for flights in ([[]] * 11, [[{}]], [[{}] * 3], None):
            with self.assertRaises(ValueError):
                refresh(dict(travelers=1, flights=flights, hotels=[]))
