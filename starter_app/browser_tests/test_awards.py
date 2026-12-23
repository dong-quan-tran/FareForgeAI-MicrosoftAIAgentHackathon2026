"""Exercise the real search form, HTTP handler and pricing engine in Chromium."""
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from server import Handler
from travel.engine import demo_offers


class AwardBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Do not load a local .env or allow paid searches during tests.
        env = patch.dict(os.environ, {"SERPAPI_KEY": ""})
        env.start()
        cls.addClassCleanup(env.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.addClassCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(server.shutdown)
        cls.origin = f"http://127.0.0.1:{server.server_port}"
        with urlopen(cls.origin + "/api/health", timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("FareForge failed its startup check")
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def open_demo(self, mobile):
        context = self.browser.new_context(
            viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900},
            is_mobile=mobile, has_touch=mobile, service_workers="block",
        )
        self.addCleanup(context.close)
        errors = []
        self.addCleanup(self.assertEqual, errors, [])

        def local_only(route):
            if route.request.url.startswith(self.origin + "/"):
                route.continue_()
            else:
                errors.append("Unexpected external request")
                route.abort()

        context.route("**/*", local_only)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(self.origin)
        expect(page.locator("#modeBanner")).to_contain_text("DEMO MODE")
        expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
        return page

    def search(self, page):
        with page.expect_response(self.origin + "/api/search") as result:
            page.locator("#searchButton").click()
        self.assertEqual(result.value.status, 200)
        expect(page.locator("#results")).to_have_attribute("aria-busy", "false")

    def test_unknown_checked_bag_keeps_hotel_and_restores_flight(self):
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                summary = page.locator("#recommendations")
                flight = page.locator('[data-offer-id="NYC-F2"]')
                # At 90,000 points the hotel ties cash and beats the flight.
                expect(summary).to_contain_text("hotel award: NYC-H2")
                expect(summary).to_contain_text("Cash and points have equal modeled value")
                expect(flight).to_contain_text("Selected bags: $0.00")
                bag = page.locator("#checkedBag")
                bag.focus()
                bag.press("Space")
                expect(bag).to_be_checked()
                self.search(page)
                expect(summary).to_contain_text("$1,048.00")
                expect(summary).to_contain_text("hotel award: NYC-H2")
                expect(summary).to_contain_text("Excluded flight award NYC-F2")
                expect(flight).to_contain_text("Unknown: checked bag fees")
                expect(summary).not_to_contain_text("Points offer better modeled value by $8.00")
                page.locator('[data-list="flights"] [data-sort="points"]').click()
                expect(page.locator("#flights article").first).to_have_attribute("data-offer-id", "NYC-F2")
                expect(flight).to_contain_text("Unknown: checked bag fees")
                # Isolate the affordable flight without changing any fixture.
                page.locator("#pointsBalance").fill("18000")
                self.search(page)
                expect(summary).to_contain_text("No eligible points scenario to compare")
                bag.uncheck()
                self.search(page)
                expect(summary).to_contain_text("flight award: NYC-F2")
                expect(flight).not_to_contain_text("Excluded from comparison")

    def test_known_award_bag_verdicts(self):
        for mobile in (False, True):
            page = self.open_demo(mobile)
            page.locator("#checkedBag").check()
            for fee, verdict, outlay in (
                (0, "Points offer better modeled value by $8.00", "$770.00"),
                (40, "Cash offers better modeled value by $32.00", "$810.00"),
                (8, "Cash and points have equal modeled value", "$778.00"),
            ):
                with self.subTest(mobile=mobile, fee=fee):
                    # Isolate the flight comparison. Only the input fixtures change.
                    def offers(query):
                        flights, hotels = demo_offers(query)
                        award = next(f for f in flights if f["id"] == "NYC-F2")
                        award["award_checked_bag_per_traveler_usd"] = fee
                        return flights, [h for h in hotels if h["id"] == "NYC-H1"]

                    with patch("server.demo_offers", side_effect=offers):
                        self.search(page)
                    summary = page.locator("#recommendations")
                    expect(summary).to_contain_text(verdict)
                    expect(summary).to_contain_text(outlay)
                    for box in (summary, page.locator('[data-offer-id="NYC-F2"]')):
                        expect(box).to_contain_text("Award taxes: $20.00")
                        expect(box).to_contain_text(f"Selected bags: ${fee}.00")

    def test_live_cash_badges_survive_points_sort(self):
        def provider(params, key):
            if params["engine"] == "google_hotels":
                return {"properties": [
                    {"name": f"Hilton {i}", "total_rate": {"extracted_lowest": 200 + i}}
                    for i in range(10)
                ] + [{"name": "Independent", "total_rate": {"extracted_lowest": 100}}]}
            outbound = params["departure_id"] == "DFW"
            return {"best_flights": [
                {"price": 200 + i, "flights": [{"airline": "United"}]} for i in range(13)
            ], "other_flights": [{"price": 50 if outbound else 100, "flights": [{"airline": "Spirit"}]}]}

        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                page.locator("#mode").select_option("live")
                with patch.dict(os.environ, {"SERPAPI_KEY": "fictional"}), \
                        patch("travel.providers._request", side_effect=provider) as request:
                    self.search(page)
                self.assertEqual(request.call_count, 3)
                expect(page.locator("#recommendations")).to_contain_text("$250.00")
                expect(page.locator("#warnings")).to_contain_text("retrieved listings only")
                for kind, price in (("flights", "$150.00"), ("hotels", "$100.00")):
                    cards = page.locator(f"#{kind} article")
                    expect(cards).to_have_count(10)
                    badge = cards.filter(has_text="Lowest retrieved cash estimate")
                    expect(badge).to_have_count(1)
                    expect(cards.first).to_contain_text(price)
                    winner = badge.get_attribute("data-offer-id")
                    page.locator(f'[data-list="{kind}"] [data-sort="points"]').click()
                    expect(cards.first).to_contain_text("Fewest points shown")
                    expect(badge).to_have_attribute("data-offer-id", winner)
                    expect(badge.locator(".cost")).to_contain_text(price)

    def test_live_partial_page_outage_and_recovery(self):
        from travel.hotel_points import table

        first = {"properties": [{"name": "Hilton Test", "total_rate": {"extracted_lowest": 230}}],
                 "serpapi_pagination": {"next_page_token": "next"}}
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                page.locator("#mode").select_option("live")
                with patch.dict(os.environ, {"SERPAPI_KEY": "fake"}), patch(
                    "travel.providers._request", side_effect=[
                        {"best_flights": [{"price": 50}]}, {"best_flights": [{"price": 100}]},
                        first, TimeoutError("private"), TimeoutError("private"), {"error": "private"},
                        {}, {}, {"properties": []},
                    ]
                ) as request:
                    self.search(page)
                    expect(page.locator("#status")).to_contain_text("Partial results")
                    expect(page.locator("#warnings")).to_contain_text("first page")
                    hotel = page.locator("#hotels article")
                    expect(hotel).to_contain_text("$230.00")
                    expect(hotel).to_contain_text("Retrieved")
                    expect(hotel).to_contain_text("Transfer ratios last checked " + table()["checked_on"])
                    expect(page.locator("#recommendations")).to_contain_text("$380.00")
                    with page.expect_response(self.origin + "/api/search") as response:
                        page.locator("#searchButton").click()
                    self.assertEqual(response.value.status, 502)
                    expect(page.locator("#status")).to_contain_text("Live search failed")
                    expect(page.locator("#results")).not_to_contain_text("private")
                    expect(page.locator("#results article")).to_have_count(0)
                    expect(page.locator("#searchButton")).to_be_enabled()
                    expect(page.locator("#results")).to_have_attribute("aria-busy", "false")
                    self.search(page)
                    expect(page.locator("#status")).to_contain_text("Search complete")
                    expect(page.locator("#hotels")).to_contain_text("No priced live hotels")
                    expect(page.locator("#results article")).to_have_count(0)
                    self.assertEqual(request.call_count, 9)
