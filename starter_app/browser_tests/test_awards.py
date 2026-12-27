"""Exercise the real search form, HTTP handler and pricing engine in Chromium."""
import json
import os
from pathlib import Path
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from server import Handler, LiveSearch
from travel.engine import demo_offers


class AwardBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Do not load a local .env or allow paid searches during tests.
        env = patch.dict(os.environ, {"SERPAPI_KEY": "", "FAREFORGE_RATE_FILE": ""})
        env.start()
        cls.addClassCleanup(env.stop)
        service = LiveSearch(workers=1)
        cls.addClassCleanup(service.close)
        service_patch = patch.object(Handler, "searches", service)
        service_patch.start()
        cls.addClassCleanup(service_patch.stop)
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

        def trace(event, status=None):
            # Keep only fixed event names and numeric statuses, never URLs or payloads.
            destination = os.environ.get("FAREFORGE_TEST_TRACE")
            if destination:
                with open(destination, "a", encoding="utf-8") as stream:
                    record = {"test": self.id(), "mobile": mobile, "event": event, "status": status}
                    stream.write(json.dumps(record) + "\n")

        def local_only(route):
            if route.request.url.startswith(self.origin + "/"):
                route.continue_()
            else:
                trace("external_request_blocked")
                errors.append("Unexpected external request")
                route.abort()

        context.route("**/*", local_only)
        page = context.new_page()
        def page_error(_):
            trace("page_error")
            errors.append("Unexpected page error")

        page.on("pageerror", page_error)
        page.on("requestfailed", lambda _: trace("request_failed"))
        page.on("response", lambda response: trace(
            "search" if response.url == self.origin + "/api/search" else "resource", response.status
        ))
        page.goto(self.origin)
        expect(page.locator("#modeBanner")).to_contain_text("Fictional demo")
        expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
        return page

    def search(self, page):
        with page.expect_response(self.origin + "/api/search") as result:
            page.locator("#searchButton").click()
        self.assertEqual(result.value.status, 200)
        expect(page.locator("#results")).to_have_attribute("aria-busy", "false")

    def test_transfer_wallet_and_independent_refresh(self):
        from datetime import datetime, timezone

        def provider(params, key, **kwargs):
            if params["engine"] == "google_hotels":
                return {"properties": [{"name": "Hilton Test", "total_rate": {"extracted_lowest": 200}}]}
            return {"best_flights": [{"price": 50, "flights": [{"airline": "United"}, {}]}]}

        for mobile in (True, False):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                expect(page.locator("#wallet")).to_be_hidden()
                page.locator("#mode").select_option("live")
                with patch.dict(os.environ, {"SERPAPI_KEY": "fake", "FAREFORGE_RATE_FILE": ""}), patch(
                    "travel.providers._request", side_effect=provider
                ) as request:
                    self.search(page)
                    expect(page.locator("#flights")).to_contain_text("coverage unverified")
                    hotel = page.locator("#hotels article")
                    expect(hotel).to_contain_text("Catalog fallback")
                    issuer = page.get_by_label("Amex Membership Rewards", exact=True)
                    issuer.fill("24999")
                    expect(hotel).to_contain_text("1 issuer point short")
                    issuer.fill("25000")
                    expect(hotel).to_contain_text("Issuer balance covers")
                    program = page.get_by_label("Hilton Honors", exact=True)
                    program.fill("49999")
                    expect(hotel).to_contain_text("1 Hilton point short")
                    program.fill("50000")
                    expect(hotel).to_contain_text("Program balances cover")
                    program.fill("")
                    now = datetime.now(timezone.utc).isoformat()
                    row = dict(points=1, program_points=1, minimum=1000, increment=1000,
                               effective_at=now, verified_at=now, source_url="https://example.org")
                    with patch("travel.rates.read_feed", return_value=({("amex_mr", "hilton"): row}, "missing route")):
                        with page.expect_response(self.origin + "/api/transfers") as refreshed:
                            page.locator("#refreshRates").click()
                        self.assertNotIn("25000", refreshed.value.request.post_data)
                        expect(hotel).to_contain_text("Reviewed feed")
                        expect(hotel).to_contain_text("25,000 issuer points short")
                    page.locator("#refreshRates").click()
                    expect(hotel).to_contain_text("Catalog fallback")
                    expect(hotel).to_contain_text("Issuer balance covers")
                    expect(hotel).to_contain_text("$200.00")
                    self.assertEqual(request.call_count, 3)
                    page.locator("#clearWallet").click()
                    expect(hotel).to_contain_text("Issuer balance unknown")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_combined_demo_transfers(self):
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                panel = page.locator("#combinations")
                both = panel.locator('[data-plan="both"]')
                expect(both).to_contain_text("63,000 points spent")
                expect(both).to_contain_text("Lowest cash outlay")
                expect(both).to_contain_text("$1,040.00")
                page.locator("#demoOptions summary").click()
                page.locator("#demoStepped").check()
                page.locator("#pointsBalance").fill("45999")
                expect(panel).to_have_count(0)
                self.search(page)
                expect(both).to_have_count(0)
                expect(panel).to_contain_text("insufficient shared points")
                page.locator("#pointsBalance").fill("46000")
                self.search(page)
                hotel = panel.locator('[data-plan="hotel"]')
                expect(hotel).to_contain_text("Lowest economic cost")
                expect(hotel).to_contain_text("$673.00")
                expect(both).to_contain_text("Lowest cash outlay")
                expect(both).to_contain_text("$95.00")
                expect(both).to_contain_text("$785.00")
                both.locator("summary").click()
                expect(both.locator("details")).to_contain_text("400 from rounding")
                expect(both.locator("details")).to_contain_text("1,000 from rounding")
                expect(both.locator("details")).to_contain_text("46,000 sent · 0 left")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.locator("#pointsBalance").fill("0")
                page.locator("#demoMiles").fill("18000")
                page.locator("#demoHotel").fill("45000")
                self.search(page)
                expect(both).to_contain_text("63,000 points spent")
                expect(page.locator("#recommendations")).to_contain_text("No eligible points scenario")
                page.locator("#mode").select_option("live")
                expect(panel).to_have_count(0)
                expect(page.locator("#demoOptions")).to_be_hidden()

    def test_live_matrix_preview_coverage_and_edit(self):
        def provider(params, key, **kwargs):
            if params["engine"] == "google_hotels":
                return {"properties": [{"name": "Test", "total_rate": {"extracted_lowest": 100}}]}
            price = 50 if "DAL" in params.values() else 125
            return {"best_flights": [{"price": price}]}

        for mobile in (True, False):
            page = self.open_demo(mobile)
            with patch.dict(os.environ, SERPAPI_KEY="fake"), patch(
                    "travel.providers._request", side_effect=provider) as calls:
                page.locator("#mode").select_option("live")
                expect(page.locator("#scopePreview")).to_contain_text("DFW ↔ JFK")
                page.locator("#originMetro").check()
                page.locator("#flexDays").select_option("2")
                preview = page.locator("#scopePreview")
                expect(preview).to_contain_text("3 of 5 departure dates fit")
                page.locator("#destinationMetro").check()
                expect(preview).to_contain_text("6 of 30")
                expect(preview).to_contain_text("Only your original dates fit")
                page.locator("#destinationMetro").uncheck()
                expect(preview).to_contain_text("6 of 10")
                expect(preview).not_to_contain_text("Only your original dates fit")
                calls.assert_not_called()
                self.search(page)
                self.assertEqual(calls.call_count, 15)
                expect(page.locator("#coverage")).to_contain_text("6 of 10 attempted")
                expect(page.locator("#coverage")).to_contain_text("unsearched")
                expect(page.locator("#coverage .chosen")).to_contain_text("$200.00")
                expect(page.locator("#tripRoute")).to_contain_text("DAL")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.locator("#origin").fill("SFO")
                expect(page.locator("#coverage")).to_be_empty()

    def test_demo_layouts(self):
        page = self.open_demo(False)
        for width in (320, 375, 768, 1440):
            with self.subTest(width=width):
                page.set_viewport_size({"width": width, "height": 900})
                expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
                destination = os.environ.get("FAREFORGE_DEMO_SCREENSHOTS")
                if destination:
                    folder = Path(destination)
                    folder.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=folder / f"demo-{width}.png", full_page=True, animations="disabled")
                    page.locator("#recommendations").screenshot(
                        path=folder / f"comparison-{width}.png", animations="disabled")
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                for total in page.locator(".payment-comparison strong, .offer .cost").all():
                    self.assertTrue(total.evaluate("node => node.scrollWidth <= node.clientWidth"))

    def alert_page(self, live=False):
        page = self.open_demo(False)
        page.clock.install(time="2027-01-01T00:00:00Z")
        page.reload()
        expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
        if live:
            page.locator("#mode").select_option("live")
            expect(page.locator("#scopePreview")).to_contain_text("provider requests")
        page.locator("#saveTrip").click()
        page.locator("#alertOptions summary").click()
        return page

    def test_alert_live_consent_budget_and_freshness(self):
        page = self.alert_page(live=True)
        calls = []

        def quote(route):
            q = route.request.post_data_json
            calls.append(q)
            now = page.evaluate("new Date().toISOString()")
            item = dict(price_complete=False, total_cash_usd=450, data_status="LIVE SEARCH ESTIMATE",
                        observed_utc=now, origin=q["origin"], destination=q["destination"],
                        depart_date=q["depart_date"], return_date=q["return_date"],
                        checkin=q["depart_date"], checkout=q["return_date"])
            query = dict(q, currency="USD")
            if len(calls) == 2:
                item["observed_utc"] = "2026-12-01T00:00:00Z"
            if len(calls) == 3:
                query["checked_bag"] = not q["checked_bag"]
            route.fulfill(json=dict(query=query, flights=[dict(item, id="F")], hotels=[dict(item, id="H")],
                                    summary=dict(known_trip_cash_usd=900, flight_offer_id="F", hotel_offer_id="H",
                                                 price_complete=False, modeled_trip_cash_usd=None),
                                    provider_search=dict(status="complete", cache="refresh")))

        page.route("**/api/search", quote)
        page.locator("#alertLimit").fill("950")
        page.locator("#enableAlert").click()
        self.assertEqual(calls, [])
        page.locator("#paidAlert").check()
        page.locator("#enableAlert").click()
        state = page.locator("#alertState")
        expect(state).to_contain_text("No fresh")
        expect(page.locator("#alertInbox li")).to_have_count(0)
        page.locator("#cancelAlert").click()
        expect(state).to_contain_text("cancelled")
        page.locator("#alertLimit").fill("950")
        page.locator("#alertEvery").select_option("6")
        page.locator("#alertDays").select_option("7")
        page.locator("#paidAlert").check()
        page.locator("#subtotalAlert").check()
        page.locator("#enableAlert").click()
        expect(state).to_contain_text("Checks completed · 1")
        for count in (2, 3):
            expect(page.locator("#alertInbox li")).to_have_count(0)
            page.clock.fast_forward("06:01:00")
            expect(state).to_contain_text(f"Checks completed · {count}")
        expect(page.locator("#alertInbox li")).to_contain_text("Known subtotal")
        self.assertTrue(all(q["refresh"] and q["origin"] == "DFW" and q["destination"] == "JFK" for q in calls))
        page.clock.fast_forward("06:01:00")
        expect(state).to_contain_text("Check limit reached")
        self.assertEqual(len(calls), 4)
        page.locator("#cancelAlert").click()
        expect(page.locator("#alertInbox li")).to_have_count(0)
        page.clock.fast_forward("12:00:00")
        self.assertEqual(len(calls), 4)

    def test_alert_deletion_during_check(self):
        page = self.alert_page()
        held = []
        page.route("**/api/search", lambda route: held.append((route, route.fetch())))
        page.locator("#alertLimit").fill("1500")
        with page.expect_request(self.origin + "/api/search"):
            page.locator("#enableAlert").click()
        page.locator("#eraseTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("erased")
        route, response = held[0]
        route.fulfill(response=response)
        page.clock.fast_forward(2 * 86400000)
        expect(page.locator("#alertOptions")).to_be_hidden()
        expect(page.locator("#alertInbox li")).to_have_count(0)
        self.assertEqual(len(held), 1)
        self.assertFalse(page.evaluate("Object.keys(localStorage).some(k=>k.startsWith('fareforge.trip.'))"))

    def test_alert_tabs_share_one_check_and_cancel(self):
        page = self.alert_page()
        page.locator("#alertLimit").fill("1200")
        page.locator("#alertEvery").select_option("6")
        page.locator("#enableAlert").click()
        expect(page.locator("#alertInbox li")).to_have_count(1)
        second = page.context.new_page()
        second.goto(self.origin)
        expect(second.locator("#recommendations")).to_contain_text("$1,003.00")
        second.locator("#alertOptions summary").click()
        expect(second.locator("#alertState")).to_contain_text("Checks completed · 1")
        calls = []
        page.context.on("request", lambda r: calls.append(r.url) if r.url.endswith("/api/search") else None)
        page.clock.fast_forward("06:01:00")
        for tab in (page, second):
            expect(tab.locator("#alertState")).to_contain_text("Checks completed · 2")
        self.assertEqual(len(calls), 1)
        second.locator("#cancelAlert").click()
        expect(page.locator("#cancelAlert")).to_be_hidden()
        expect(page.locator("#alertInbox li")).to_have_count(0)
        page.clock.fast_forward("06:01:00")
        self.assertEqual(len(calls), 1)

    def test_alert_survives_resave_and_reload(self):
        page = self.alert_page()
        page.locator("#alertLimit").fill("1500")
        page.locator("#alertDays").select_option("7")
        page.locator("#enableAlert").click()
        expect(page.locator("#alertInbox li")).to_have_count(1)
        page.locator("#saveTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("Saved in")
        page.reload()
        expect(page.locator("#alertState")).to_contain_text("Checks completed · 1")
        page.clock.fast_forward(86460000)
        expect(page.locator("#alertState")).to_contain_text("Checks completed · 2")
        expect(page.locator("#alertInbox li")).to_have_count(0)
        page.locator("#eraseTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("erased")
        page.clock.fast_forward(86460000)
        expect(page.locator("#savedTrips")).to_be_disabled()

    def test_alert_crossings_and_expiry(self):
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                page.clock.install(time="2027-01-01T00:00:00Z")
                page.reload()
                expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
                calls = []
                quotes = [1003, 1003, None, 1003, 1010, 1003]

                def quote(route):
                    calls.append(route.request.post_data_json)
                    response = route.fetch()
                    data = response.json()
                    price = quotes.pop(0)
                    data["summary"]["modeled_trip_cash_usd"] = price
                    if price is None:
                        data["summary"]["price_complete"] = False
                    else:
                        data["summary"]["known_trip_cash_usd"] = price
                        data["flights"][0]["total_cash_usd"] += price - 1003
                    route.fulfill(response=response, json=data)

                page.route("**/api/search", quote)
                page.locator("#saveTrip").click()
                self.assertEqual(page.locator("#alertLimit").count(), 1)
                page.locator("#alertOptions summary").click()
                page.locator("#alertLimit").fill("1003")
                page.locator("#alertEvery").select_option("6")
                page.locator("#alertDays").select_option("7")
                self.assertEqual(calls, [])
                page.locator("#enableAlert").click()
                notices = page.locator("#alertInbox li")
                expect(notices).to_have_count(1)
                expect(notices.first).to_contain_text("$1,003.00")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                for count, expected in enumerate((1, 1, 1, 1, 2), 2):
                    page.clock.fast_forward("06:01:00")
                    expect(page.locator("#alertState")).to_contain_text(f"Checks completed · {count}")
                    expect(notices).to_have_count(expected)
                self.assertEqual(len(calls), 6)
                self.assertNotIn("card_name", calls[0])
                page.clock.fast_forward(7 * 86400000)
                expect(page.locator("#alertState")).to_contain_text("Expired")
                self.assertEqual(len(calls), 6)

    def test_saved_search_lifecycle(self):
        for mobile in (True, False):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                self.assertEqual(page.locator("#saveTrip").count(), 1)
                self.assertEqual(page.evaluate("localStorage.length"), 0)
                page.locator("#cardName").fill("Private card")
                page.locator("#pointsBalance").fill("87329")
                page.locator("#mode").select_option("live")
                page.locator("#origin").fill("DFW")
                page.locator("#originMetro").check()
                page.locator("#flexDays").select_option("1")
                page.locator("#nonstop").check()
                page.locator("#saveTrip").click()
                page.locator("#saveTrip").click()
                expect(page.locator("#restoreTrip")).to_be_enabled()
                expect(page.locator("#savedTrips option")).to_have_count(1)
                stored = page.evaluate("JSON.stringify(localStorage)")
                for private in ("Private card", "87329", "total_cash", "wallet", "message"):
                    self.assertNotIn(private, stored)
                page.reload()
                expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
                searches = []
                page.on("request", lambda r: searches.append(r.url) if r.url.endswith("/api/search") else None)
                page.locator("#restoreTrip").click()
                expect(page.locator("#scopePreview")).to_contain_text("provider requests")
                expect(page.locator("#origin")).to_have_value("DFW")
                expect(page.locator("#nonstop")).to_be_checked()
                expect(page.locator("#originMetro")).to_be_checked()
                expect(page.locator("#flexDays")).to_have_value("1")
                expect(page.locator("#recommendations")).to_be_empty()
                expect(page.locator("#results article")).to_have_count(0)
                self.assertEqual(searches, [])
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.locator("#eraseTrip").click()
                expect(page.locator("#savedStatus")).to_contain_text("erased")
                self.assertEqual(page.evaluate("localStorage.length"), 0)
                page.reload()
                expect(page.locator("#restoreTrip")).to_be_disabled()

    def test_saved_search_invalid_storage_and_isolation(self):
        page = self.open_demo(False)
        page.evaluate("""() => {
          localStorage.setItem('other', 'keep');
          localStorage.setItem('fareforge.trip.v1.broken', '{');
        }""")
        page.reload()
        page.locator("#restoreTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("unavailable")
        page.locator("#eraseTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("erased")
        self.assertEqual(page.evaluate("localStorage.getItem('other')"), "keep")
        page.locator("#returnDate").fill("2027-03-10")
        page.locator("#saveTrip").click()
        expect(page.locator("#savedStatus")).to_contain_text("Check the route")
        page.locator("#returnDate").fill("2027-03-15")
        page.locator("#saveTrip").click()
        other = self.open_demo(False)
        expect(other.locator("#restoreTrip")).to_be_disabled()
        other.add_init_script("""Object.defineProperty(window, 'localStorage', {
            get() { throw new Error('Storage blocked'); }
        });""")
        other.reload()
        expect(other.locator("#savedStatus")).to_contain_text("unavailable")
        other.locator("#saveTrip").click()
        expect(other.locator("#savedStatus")).to_contain_text("Could not save")
        self.search(other)
        expect(other.locator("#recommendations")).to_contain_text("$1,003.00")

    def test_saved_search_invalidates_pending_results(self):
        page = self.open_demo(False)
        page.locator("#saveTrip").click()
        held = []
        page.route("**/api/search", lambda route: held.append((route, route.fetch())))
        with page.expect_request(self.origin + "/api/search"):
            page.locator('[data-case="tokyo"]').click()
        page.locator("#restoreTrip").click()
        expect(page.locator("#destination")).to_have_value("NYC")
        route, response = held[0]
        with page.expect_event("requestfinished", predicate=lambda req: req == route.request):
            route.fulfill(response=response)
        expect(page.locator("#recommendations")).to_be_empty()
        expect(page.locator("#searchButton")).to_be_enabled()

    def test_planner_v1(self):
        page = self.open_demo(False)
        cases = json.loads((Path(__file__).resolve().parents[2] / "evaluation/planner_v1.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cases), 30)
        for message, expected in cases:
            with self.subTest(message=message):
                actual = page.evaluate("""message => {
                  try {
                    return TripPlanner.parse(message, {departDate:'2027-04-23', returnDate:'2027-04-30', nights:7});
                  } catch(error) {return error.message;}
                }""", message)
                if isinstance(expected, str):
                    self.assertIsInstance(actual, str)
                    self.assertIn(expected, actual)
                else:
                    self.assertEqual(actual, expected)

    def test_planner_followups(self):
        for mobile in (True, False):
            page = self.open_demo(mobile)
            calls = []
            page.on("request", lambda req: calls.append(req.url) if req.method == "POST" else None)
            page.locator("#planner summary").click()

            def send(message):
                page.locator("#message").fill(message)
                page.locator("#plannerForm button[type=submit]").click()

            send("Two travelers from Dallas to Tokyo for seven nights in April. 120,000 Chase points under $1500")
            expect(page.locator("#reply")).to_contain_text("including year")
            expect(page.locator("#reply")).to_contain_text("total or per person")
            expect(page.locator("#recommendations")).to_be_empty()
            send("April 23, 2027")
            send("per person")
            send("Make it nonstop")
            send("Use cash only")
            expect(page.locator("#returnDate")).to_have_value("2027-04-30")
            expect(page.locator("#travelers")).to_have_value("2")
            self.assertEqual(calls, [])
            self.search(page)
            expect(page.locator("#explanation")).to_contain_text("TYO-F")
            expect(page.locator("#recommendations")).to_contain_text("Party budget $3000.00")
            expect(page.locator("#recommendations")).not_to_contain_text("award")
            for invalid in ("2.5 nights", "2027-01-01 to 2029-01-01"):
                send(invalid)
                expect(page.locator("#reply")).to_contain_text("nights")
                expect(page.locator("#returnDate")).to_have_value("2027-04-30")
                expect(page.locator("#explanation")).to_contain_text("TYO-F")
                self.assertEqual(len(calls), 1)
            send("$500 total")
            expect(page.locator("#explanation")).to_contain_text("exceed")
            send("Guarantee this price")
            expect(page.locator("#reply")).to_contain_text("read-only")
            send("Leave a day later")
            expect(page.locator("#returnDate")).to_have_value("2027-05-01")
            expect(page.locator("#cashOnly")).to_be_checked()
            expect(page.locator("#nonstop")).to_be_checked()
            expect(page.locator("#recommendations")).to_be_empty()
            self.assertEqual(len(calls), 1)
            self.search(page)
            expect(page.locator("#explanation")).to_contain_text("No matching")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_planner_live_preview_and_private_wallet(self):
        page = self.open_demo(False)
        page.locator("#planner summary").click()
        posts = []
        page.on("request", lambda req: posts.append(req.post_data_json) if req.method == "POST" else None)

        def provider(params, key, **kwargs):
            if params["engine"] == "google_hotels":
                return {"properties": [{"name": "Test", "total_rate": {"extracted_lowest": 100}}]}
            return {"best_flights": [{"price": 50, "flights": [{"airline": "United"}]}]}

        with patch.dict(os.environ, SERPAPI_KEY="fake"), patch(
                "travel.providers._request", side_effect=provider) as calls:
            page.locator("#mode").select_option("live")
            page.locator("#message").fill("Two travelers nonstop, 123456 Chase points and $600 total")
            page.locator("#plannerForm button[type=submit]").click()
            expect(page.locator("#scopePreview")).to_contain_text("DFW ↔ JFK")
            calls.assert_not_called()
            self.search(page)
            expect(page.locator("#explanation")).to_contain_text("LIVE-F1")
            expect(page.locator("#explanation")).to_contain_text("$300.00")
            expect(page.locator("#explanation")).to_contain_text("fees are unknown")
            self.assertEqual(page.evaluate("balances.get('chase_ur')"), 123456)
            self.assertTrue(posts[-1]["nonstop"])
            self.assertNotIn("123456", json.dumps(posts))
            self.assertNotIn("budget", json.dumps(posts))
            self.assertEqual(calls.call_count, 3)

    def test_form_works_without_planner_script(self):
        page = self.open_demo(False)
        page.route("**/planner.js", lambda route: route.fulfill(content_type="text/javascript", body=""))
        page.reload()
        expect(page.locator("#planner")).to_be_hidden()
        expect(page.locator("#recommendations")).to_contain_text("$1,003.00")
        page.locator("#checkedBag").check()
        self.search(page)
        expect(page.locator("#recommendations")).to_contain_text("$1,048.00")

    def test_planner_checks_evidence(self):
        page = self.open_demo(False)
        for mutation, expected in [
            ("", "Fictional demo"), ("d.query.currency='CAD'", "cannot verify"),
            ("d.summary.flight_offer_id='missing'", "cannot verify"),
            ("d.summary.known_trip_cash_usd=1", "cannot verify"),
            ("d.flights=[]", "No matching"), ("d.partial_results=true", "partial"),
            ("d.summary.price_complete=false", "fees are unknown"),
            ("d.query.mode='live'; for(const o of [...d.flights,...d.hotels]) {"
             "o.data_status='LIVE';o.observed_utc='2001-01-01T00:00:00Z'}", "stale"),
        ]:
            with self.subTest(expected=expected):
                result = page.evaluate("()=>{const d=structuredClone(evidence);" + mutation +
                                       ";return TripPlanner.explain(d,{budget:2000,scope:'total'})}")
                self.assertIn(expected, result)
                if expected in ("cannot verify", "stale", "No matching"):
                    self.assertNotIn("$", result)

    def test_keyboard_search_and_points_sort(self):
        page = self.open_demo(False)
        page.locator("#carryOn").focus()
        page.keyboard.press("Tab")
        expect(page.locator("#checkedBag")).to_be_focused()
        page.keyboard.press("Space")
        expect(page.locator("#checkedBag")).to_be_checked()
        page.keyboard.press("Tab")
        expect(page.locator("#nonstop")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator("#cashOnly")).to_be_focused()
        page.keyboard.press("Tab")
        rewards = page.locator(".rewards-head > summary")
        expect(rewards).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#cardName")).to_be_hidden()
        page.keyboard.press("Space")
        page.keyboard.press("Tab")
        expect(page.locator("#cardName")).to_be_focused()
        with page.expect_response(self.origin + "/api/search") as response:
            page.keyboard.press("Enter")
        self.assertEqual(response.value.status, 200)
        expect(page.locator("#recommendations")).to_contain_text("$1,048.00")
        page.locator('[data-list="flights"] [data-sort="cash"]').focus()
        page.keyboard.press("Tab")
        points = page.locator('[data-list="flights"] [data-sort="points"]')
        expect(points).to_be_focused()
        page.keyboard.press("Space")
        expect(points).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#flights article").first).to_have_attribute("data-offer-id", "NYC-F2")
        expect(points).to_be_focused()

    def test_edits_clear_completed_and_pending_results(self):
        page = self.open_demo(True)
        context = page.locator("#tripContext")
        for value in ("DALLAS → NYC", "2027-03-11 to 2027-03-15", "1 traveler", "carry-on"):
            expect(context).to_contain_text(value)
        page.locator("#pointValue").fill("2")
        expect(page.locator("#editNotice")).to_contain_text("Search again")
        expect(context).to_be_hidden()
        expect(page.locator("#results article")).to_have_count(0)
        expect(page.locator("#recommendations")).to_be_empty()

        held = []

        def delay(route):
            held.append(route)

        page.route("**/api/search", delay)
        with page.expect_request(self.origin + "/api/search"):
            page.locator('[data-case="tokyo"]').click()
        page.locator("#destination").fill("NYC")
        expect(page.locator("#searchButton")).to_be_enabled()
        expect(page.locator("#results")).to_have_attribute("aria-busy", "false")
        route, = held
        with page.expect_event("requestfinished", predicate=lambda req: req == route.request):
            route.fulfill(response=route.fetch())
        page.unroute("**/api/search", delay)
        expect(context).to_be_hidden()
        expect(page.locator("#results article")).to_have_count(0)
        expect(page.locator("#editNotice")).to_contain_text("Search again")
        page.locator('[data-case="tokyo"]').click()
        expect(context).to_contain_text("DALLAS → TOKYO")
        expect(context).to_contain_text("2 travelers · Bag costs: carry-on + checked bag")
        expect(page.locator("#editNotice")).to_be_empty()
        expect(page.locator("#recommendations")).to_contain_text("$2,770.00")

    def test_unknown_checked_bag_keeps_hotel_and_restores_flight(self):
        for mobile in (False, True):
            with self.subTest(mobile=mobile):
                page = self.open_demo(mobile)
                summary = page.locator("#recommendations")
                flight = page.locator('[data-offer-id="NYC-F2"]')
                # At 90,000 points the hotel ties cash and beats the flight.
                expect(summary).to_contain_text("Hotel award scenario · NYC-H2")
                expect(summary).to_contain_text("Cash and points have equal modeled value")
                expect(flight).to_contain_text("Selected bags: $0.00")
                bag = page.locator("#checkedBag")
                bag.focus()
                bag.press("Space")
                expect(bag).to_be_checked()
                self.search(page)
                expect(summary).to_contain_text("$1,048.00")
                expect(summary).to_contain_text("Hotel award scenario · NYC-H2")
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
                expect(summary).to_contain_text("Flight award scenario · NYC-F2")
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
        def provider(params, key, **kwargs):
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
                        first, TimeoutError("private"), TimeoutError("private"), {}, {"error": "private"},
                        {}, {}, {"properties": []},
                    ]
                ) as request:
                    self.search(page)
                    expect(page.locator("#status")).to_contain_text("Partial results")
                    expect(page.locator("#warnings")).to_contain_text("first page")
                    hotel = page.locator("#hotels article")
                    expect(hotel).to_contain_text("$230.00")
                    expect(hotel).to_contain_text("Retrieved")
                    expect(hotel).to_contain_text("Live listing")
                    expect(hotel).to_contain_text("Estimated transfer")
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
                    self.assertEqual(request.call_count, 10)

    def test_presets_restore_trip_inputs_and_preserve_rewards(self):
        path = Path(__file__).resolve().parents[2] / "evaluation" / "test_scenarios.json"
        cases = {case["id"]: case for case in json.loads(path.read_text(encoding="utf-8"))["cases"]}
        trips = {
            "NYC": ("New York", "NYC-F1", 1003),
            "TOKYO": ("Tokyo", "TYO-F3", 2770),
            "LAS_VEGAS": ("Las Vegas", "LAS-F1", 835),
        }
        rewards = {"card_name": "Test card", "card_multiplier": 4,
                   "point_value_cents": 1.25, "award_points_balance": 12345,
                   "demo_miles": 123, "demo_hotel": 234, "demo_stepped": True}
        for mobile in (False, True):
            with self.subTest(mobile=mobile), patch.object(Handler.searches, "search") as live:
                page = self.open_demo(mobile)
                expect(page.locator("[data-case]")).to_have_count(len(trips))
                page.locator("#cardName").fill("Test card")
                page.locator("#cardMultiplier").fill("4")
                page.locator("#pointValue").fill("1.25")
                page.locator("#pointsBalance").fill("12345")
                page.locator("#demoOptions summary").click()
                page.locator("#demoMiles").fill("123")
                page.locator("#demoHotel").fill("234")
                page.locator("#demoStepped").check()
                page.locator("#origin").fill("SFO")
                page.locator("#travelers").fill("5")
                page.locator("#mode").select_option("live")
                page.locator("#carryOn").uncheck()
                page.locator("#checkedBag").check()

                for key in ("NYC", "TOKYO", "LAS_VEGAS", "TOKYO"):
                    label, flight, total = trips[key]
                    case = cases[key]
                    with page.expect_response(self.origin + "/api/search") as response:
                        page.get_by_role("button", name=label, exact=True).click()
                    self.assertEqual(response.value.status, 200)
                    fields = ("origin", "destination", "depart_date", "return_date",
                              "travelers", "carry_on", "checked_bag")
                    expected = {field: case[field] for field in fields}
                    self.assertEqual(response.value.request.post_data_json,
                                     {**expected, **rewards, "mode": "demo"})
                    data = response.value.json()
                    self.assertEqual(data["summary"]["flight_offer_id"], flight)
                    self.assertEqual(data["summary"]["modeled_trip_cash_usd"], total)
                    self.assertTrue(data["hotels"])
                    for hotel in data["hotels"]:
                        self.assertGreaterEqual(hotel["max_occupancy"], case["travelers"])
                    expect(page.locator("#mode")).to_have_value("demo")
                    expect(page.locator("#modeBanner")).to_contain_text("Fictional demo")
                    expect(page.locator("#recommendations")).to_contain_text(f"${total:,.2f}")
                    expect(page.locator("#flights article").first).to_have_attribute("data-offer-id", flight)
                live.assert_not_called()

    def test_late_tokyo_response_cannot_replace_newer_vegas_results(self):
        page = self.open_demo(False)
        held = []

        def hold_tokyo(route):
            if route.request.post_data_json["destination"] == "TOKYO":
                held.append((route, route.fetch()))
            else:
                route.continue_()

        page.route("**/api/search", hold_tokyo)
        with page.expect_request(self.origin + "/api/search"):
            page.locator('[data-case="tokyo"]').click()
        page.locator('[data-case="vegas"]').click()
        summary = page.locator("#recommendations")
        expect(summary).to_contain_text("$835.00")
        expect(summary.get_by_role("link", name="Hotel LAS-H2 · cash and points")).to_have_count(1)
        self.assertEqual(len(held), 1)
        route, response = held[0]
        self.assertEqual(response.json()["summary"]["modeled_trip_cash_usd"], 2770)
        with page.expect_event("requestfinished", predicate=lambda req: req == route.request) as finished:
            route.fulfill(response=response)
        self.assertEqual(finished.value.post_data_json["destination"], "TOKYO")
        expect(page.locator("#flights article").first).to_have_attribute("data-offer-id", "LAS-F1")
        expect(summary).to_contain_text("$835.00")
        expect(page.locator("#searchButton")).to_be_enabled()

    def test_filters_preserve_benchmark_and_restore_only_target_list(self):
        page = self.open_demo(True)
        page.set_viewport_size({"width": 320, "height": 760})
        for kind in ("flights", "hotels"):
            page.locator(f"#{kind}Filters summary").click()
        page.locator("#flightsStops").select_option("1")
        page.locator("#hotelsRefund").select_option("no")
        expect(page.locator("#flightCount")).to_contain_text("1 of 3")
        expect(page.locator("#hotelCount")).to_contain_text("1 of 2")
        expect(page.locator("#flights article")).to_have_attribute("data-offer-id", "NYC-F3")
        summary = page.locator("#recommendations")
        expect(summary).to_contain_text("Unfiltered comparison")
        expect(summary).to_contain_text("$1,003.00")
        restore = summary.get_by_role("link", name="Flight NYC-F1", exact=False)
        expect(restore).to_contain_text("hidden")
        restore.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#flights article").first).to_be_focused()
        expect(page.locator("#flights article")).to_have_count(3)
        expect(page.locator("#hotels article")).to_have_count(1)
        page.locator("#flightsMax").fill("275")
        expect(page.locator("#flights article")).to_have_count(2)
        page.locator('[data-list="flights"] [data-sort="points"]').click()
        expect(page.locator("#flights article")).to_have_count(2)
        expect(page.locator("#hotels article")).to_have_count(1)
        page.locator("#flightsDuration").select_option("240")
        expect(page.locator("#flights article")).to_have_count(1)
        page.locator("#flightsProgram").select_option(label="Demo Miles")
        expect(page.locator("#flights")).to_contain_text("No flights match")
        page.locator("#flightsReset").click()
        page.locator("#flightsCarry").select_option("included")
        expect(page.locator("#flights article")).to_have_count(2)
        page.locator("#flightsBags").select_option("included")
        expect(page.locator("#flights article")).to_have_count(0)
        page.locator("#hotelsProgram").select_option(label="Demo Hotel Points")
        page.locator("#hotelsMax").fill("800")
        expect(page.locator("#hotels article")).to_have_count(0)
        summary.get_by_role("link", name="Hotel NYC-H2", exact=False).click()
        expect(page.locator('[data-offer-id="NYC-H2"]')).to_be_focused()
        expect(page.locator("#flights article")).to_have_count(0)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
        page.locator('[data-case="tokyo"]').click()
        expect(summary).to_contain_text("$2,770.00")
        expect(page.locator("#flightsBags")).to_have_value("")
        expect(page.locator("#flightsCarry")).to_have_value("")
        expect(page.locator("#flights article")).to_have_count(3)

    def test_unknown_filters_evidence_and_zoom(self):
        page = self.open_demo(False)
        page.set_viewport_size({"width": 640, "height": 900})
        page.add_style_tag(content="body { zoom: 200% }")

        def incomplete(query):
            flights, hotels = demo_offers(query)
            flight = flights[0]
            flight.update(carrier="LongCarrier" * 14, stops=None, duration_minutes=None,
                          checked_bag_included=None, fees_incomplete=True)
            hotels[0].update(refundable=None, fees_incomplete=True)
            return [flight], [hotels[0]]

        with patch("server.demo_offers", side_effect=incomplete):
            self.search(page)
        for kind in ("flights", "hotels"):
            page.locator(f"#{kind}Filters summary").click()
            for key in (["Stops", "Duration", "Bags"] if kind == "flights" else ["Refund"]):
                page.locator(f"#{kind}{key}").select_option("unknown")
            page.locator(f"#{kind}Fees").select_option("unknown")
            page.locator(f"#{kind}Program").select_option("unknown")
            offer = page.locator(f"#{kind} article")
            expect(offer).to_have_count(1)
            offer.locator("summary").click()
            expect(offer.locator("details")).to_contain_text("unconfirmed mandatory charges")
            expect(offer.locator("details")).to_contain_text("Taxes")
            expect(offer.locator("details")).to_contain_text("Example")
            expect(offer.locator("img")).to_have_count(0)
            page.locator(f"#{kind}Fees").select_option("known")
            expect(offer).to_have_count(0)
            page.locator(f"#{kind}Fees").select_option("unknown")
            offer.locator("summary").click()
        expect(page.locator("#recommendations")).to_contain_text("unconfirmed mandatory charges")
        if folder := os.environ.get("FAREFORGE_DEMO_SCREENSHOTS"):
            Path(folder).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=Path(folder) / "zoom.png", full_page=True, animations="disabled")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 640)

    def test_live_reprice_refresh_and_stale_evidence(self):
        service = LiveSearch(ttl=60)
        self.addCleanup(service.close)
        page = self.open_demo(True)
        expect(page.locator("#refreshPrices")).to_be_hidden()
        page.locator("#mode").select_option("live")
        expect(page.locator("#refreshPrices")).to_be_visible()

        def respond(params, key, **kwargs):
            metadata = {"processed_at": "2020-01-01 10:00:00 UTC"}
            if params["engine"] == "google_hotels":
                rate = 200 if "no_cache" in params else 100
                return {"properties": [{"name": "Example", "total_rate": {"extracted_lowest": rate}}],
                        "search_metadata": metadata}
            return {"best_flights": [{"price": 80}], "search_metadata": metadata}

        with patch.object(Handler, "searches", service), patch.dict(os.environ, SERPAPI_KEY="fake"), \
                patch("travel.providers._request", side_effect=respond) as calls:
            self.search(page)
            expect(page.locator("#providerInfo")).to_contain_text("SerpApi · 3 of 4")
            expect(page.locator("#hotels")).to_contain_text("Stale")
            expect(page.locator("#hotels details")).to_contain_text("$95.50 estimated cost")
            expect(page.locator("#recommendations")).to_contain_text("$260.00")
            page.locator("#pointValue").fill("2")
            self.search(page)
            expect(page.locator("#providerInfo")).to_contain_text("Local cache · SerpApi · 0 of 4")
            expect(page.locator("#hotels details")).to_contain_text("$94.00 estimated cost")
            self.assertEqual(calls.call_count, 3)
            with page.expect_response(self.origin + "/api/search") as response:
                page.locator("#refreshPrices").click()
            self.assertTrue(response.value.request.post_data_json["refresh"])
            expect(page.locator("#recommendations")).to_contain_text("$360.00")
            expect(page.locator("#providerInfo")).to_contain_text("Refresh requested")
            self.assertEqual(calls.call_count, 6)
            self.assertTrue(all(call.args[0].get("no_cache") == "true" for call in calls.call_args_list[3:]))
            page.locator("#hotels summary").click()
            expect(page.locator("#hotels details")).to_contain_text("2020")
            expect(page.locator("#hotels details")).to_contain_text("Quote time")
            page.locator('[data-case="nyc"]').click()
            expect(page.locator("#refreshPrices")).to_be_hidden()
            expect(page.locator("#providerInfo")).to_be_empty()
