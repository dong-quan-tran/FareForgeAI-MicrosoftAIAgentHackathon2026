import os
from urllib.error import URLError
import random
import unittest
from unittest.mock import patch
from travel import providers
from travel.providers import _flight_leg_fares, _hotel_data, _primary_airport, _safe_url, live_offers
from travel.engine import compare, validate

# Synthetic payloads shaped like SerpApi responses. Names, prices and flight
# numbers are fictional; no test here makes a network call or needs a key.
FLIGHT_OUT = {
    "search_metadata": {"google_flights_url": "https://www.google.com/travel/flights?test=out"},
    "best_flights": [{"price": 200, "total_duration": 300, "flights": [
        {"airline": "United", "flight_number": "TA 100",
         "departure_airport": {"id": "DFW", "time": "2027-03-11 06:00"},
         "arrival_airport": {"id": "ORD", "time": "2027-03-11 08:30"}},
        {"airline": "Air Canada", "flight_number": "OA 200",
         "departure_airport": {"id": "ORD", "time": "2027-03-11 09:30"},
         "arrival_airport": {"id": "JFK", "time": "2027-03-11 12:00"}}]}],
}
FLIGHT_BACK = {
    "search_metadata": {"google_flights_url": "javascript:alert(1)"},
    "other_flights": [{"price": 150, "total_duration": 240, "flights": [
        {"airline": "United", "flight_number": "TA 300",
         "departure_airport": {"id": "JFK", "time": "2027-03-15 10:00"},
         "arrival_airport": {"id": "DFW", "time": "2027-03-15 13:00"}}]}],
}
HOTELS = {"properties": [
    {"name": "Courtyard Fictional Midtown", "type": "hotel", "link": "https://example.com/hotel",
     "total_rate": {"extracted_lowest": 800, "extracted_before_taxes_fees": 690},
     "rate_per_night": {"extracted_lowest": 200}},
    {"name": "Hampton Inn Fictional Lodge", "link": "ftp://example.com/x", "rate_per_night": {"extracted_lowest": 100}},
    {"name": "Fictional No Price Hotel"},
    {"name": "Fictional Independent Hotel", "total_rate": {"extracted_lowest": 300}},
]}


def live_query(travelers=1):
    return validate({"origin": "DFW", "destination": "JFK", "depart_date": "2027-03-11",
                     "return_date": "2027-03-15", "travelers": travelers, "mode": "live"})


def fake_provider(flights=None, hotels=None, flight_error=None, hotel_error=None):
    def respond(params, key, **kwargs):
        if params["engine"] == "google_flights":
            if flight_error:
                raise ValueError(flight_error)
            return (flights or {})[params["departure_id"]]
        if hotel_error:
            raise ValueError(hotel_error)
        return hotels
    return respond


class ProvidersTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict(os.environ, {"SERPAPI_KEY": "test-not-a-real-key"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_live(self, travelers=1, **kwargs):
        defaults = {"flights": {"DFW": FLIGHT_OUT, "JFK": FLIGHT_BACK}, "hotels": HOTELS}
        defaults.update(kwargs)
        with patch("travel.providers._request", side_effect=fake_provider(**defaults)):
            return live_offers(live_query(travelers))

    def test_budget_refuses_a_fifth_attempt_before_transport(self):
        budget = providers.SearchBudget()
        with patch("travel.providers._request", side_effect=[TimeoutError(), {}, {}, {}]) as request:
            with self.assertRaises(providers.ProviderError):
                budget.fetch({"engine": "google_flights"}, "fake")
            for _ in range(3):
                budget.fetch({"engine": "google_hotels"}, "fake")
            with self.assertRaises(providers.ProviderError) as error:
                budget.fetch({"engine": "google_hotels"}, "fake")
            self.assertEqual(error.exception.code, "request_limit")
            self.assertEqual(request.call_count, 4)
            self.assertEqual(budget.request_count, 4)

    def test_parse_flight_result(self):
        result = _flight_leg_fares({"best_flights": [{"price": 200, "flights": []}, {"price": 0}],
                                    "other_flights": [{"price": 250} ,{"price": "N/A"}]})
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["price"], 200)

    def test_parse_hotel_total_rate(self):
        q = {"destination": "NYC", "depart_date": "2027-03-11", "return_date": "2027-03-15", "travelers": 1}
        result = _hotel_data({"name": "Illustrative", "total_rate": {"extracted_lowest": 500}}, q, 1)
        self.assertEqual(result["stay_rate_usd"], 500)
        self.assertTrue(result["fees_incomplete"])
        self.assertFalse(result["checkout_verified"])
        self.assertIsNone(result["max_occupancy"], "occupancy must not be invented")

    def test_hotel_nightly_fallback_is_labeled_estimate(self):
        q = {"destination": "NYC", "depart_date": "2027-03-11", "return_date": "2027-03-15", "travelers": 1}
        result = _hotel_data({"name": "Nightly", "rate_per_night": {"extracted_lowest": 100}}, q, 1)
        self.assertEqual(result["stay_rate_usd"], 400)
        self.assertTrue(result["rate_basis"].startswith("Estimate"))

    def test_hotel_without_any_price_is_skipped(self):
        q = {"destination": "NYC", "depart_date": "2027-03-11", "return_date": "2027-03-15", "travelers": 1}
        self.assertIsNone(_hotel_data({"name": "No price", "total_rate": {"extracted_lowest": "N/A"}}, q, 1))

    def test_safe_url_only_allows_http_and_https(self):
        self.assertEqual(_safe_url("https://example.com/a"), "https://example.com/a")
        self.assertIsNone(_safe_url("javascript:alert(1)"))
        self.assertIsNone(_safe_url("ftp://example.com"))
        self.assertIsNone(_safe_url(None))

    def test_city_mapping_primary_not_nearby_search(self):
        self.assertEqual(_primary_airport("DALLAS"), "DFW")

    def test_live_requires_credential_and_no_demo_fallback(self):
        with patch.dict(os.environ, {"SERPAPI_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "SERPAPI_KEY"):
                live_offers(live_query())

    def test_flight_legs_carriers_and_party_basis(self):
        flights, _, _ = self.run_live(travelers=2)
        self.assertEqual(len(flights), 1)
        offer = flights[0]
        self.assertEqual(offer["carrier"], "United / Air Canada")
        self.assertEqual([leg["direction"] for leg in offer["legs"]], ["outbound", "return"])
        self.assertEqual(offer["legs"][0]["flight_numbers"], ["TA 100", "OA 200"])
        self.assertEqual(offer["legs"][0]["depart_time"], "2027-03-11 06:00")
        self.assertEqual(offer["stops"], 1)
        self.assertEqual(offer["base_per_traveler_usd"], 350)
        self.assertIn("1 adult", offer["price_basis"])
        self.assertEqual(offer["source_url"], "https://www.google.com/travel/flights?test=out")
        self.assertIsNone(offer["legs"][1]["search_url"], "unsafe provider URL must be dropped")
        self.assertIsNone(offer["carry_on_included"])
        self.assertTrue(offer["fees_incomplete"])

    def test_live_hotels_report_skipped_listings(self):
        _, hotels, warnings = self.run_live()
        # Marriott (Chase + Amex) ranks above Hilton (Amex only) even though it costs more;
        # the independent hotel fills the list after them instead of being dropped.
        self.assertEqual([h["name"] for h in hotels],
                         ["Courtyard Fictional Midtown", "Hampton Inn Fictional Lodge", "Fictional Independent Hotel"])
        self.assertEqual(hotels[0]["stay_rate_before_taxes_usd"], 690)
        self.assertIsNone(hotels[1]["stay_rate_before_taxes_usd"])
        self.assertTrue(any("Showing 3 of 3 priced hotels" in w and "Only 2 qualified" in w for w in warnings))
        self.assertEqual(hotels[0]["source_url"], "https://example.com/hotel")
        self.assertIsNone(hotels[1]["source_url"])
        self.assertTrue(any("1 hotel listing(s) had no price" in w for w in warnings))
        self.assertTrue(len({h["observed_utc"] for h in hotels}) == 1)

    def test_empty_hotel_results_explain_why(self):
        _, hotels, warnings = self.run_live(hotels={"properties": []})
        self.assertEqual(hotels, [])
        self.assertTrue(any("returned no listings" in w for w in warnings))
        _, hotels, warnings = self.run_live(hotels={"properties": [{"name": "Unpriced"}]})
        self.assertEqual(hotels, [])
        self.assertTrue(any("none included a price" in w for w in warnings))
        _, hotels, warnings = self.run_live(hotels={"properties": [{"name": "Indie Inn", "total_rate": {"extracted_lowest": 90}}]})
        self.assertEqual([h["name"] for h in hotels], ["Indie Inn"], "never filtered to nothing")
        self.assertTrue(any("Only 0 qualified" in w for w in warnings))

    def test_flights_filtered_to_card_compatible_pairings(self):
        def leg(airline, price, origin, dest):
            return {"price": price, "flights": [{"airline": airline, "departure_airport": {"id": origin},
                                                 "arrival_airport": {"id": dest}}]}
        out = {"best_flights": [leg("Spirit", 90, "DFW", "JFK"), leg("Southwest", 200, "DFW", "JFK"),
                                leg("American", 250, "DFW", "JFK")]}
        back = {"best_flights": [leg("Spirit", 95, "JFK", "DFW"), leg("Emirates", 600, "JFK", "DFW"),
                                 leg("American", 260, "JFK", "DFW")]}
        flights, _, warnings = self.run_live(flights={"DFW": out, "JFK": back})
        carriers = [f["carrier"] for f in flights]
        self.assertEqual(len(flights), 9, "all 9 pairings shown: fewer than 10, so nothing is dropped")
        self.assertEqual(carriers[0], "American", "American both ways: Chase AND Amex via Avios partners")
        # Southwest/American: Chase only. American/Emirates: Amex only. Then the uncovered ones by price.
        self.assertEqual(set(carriers[1:3]), {"Southwest / American", "American / Emirates"})
        self.assertEqual(carriers[3:5], ["Spirit", "Southwest / Spirit"])
        self.assertTrue(any("Only 3 qualified" in w for w in warnings))

    def test_hotels_capped_at_ten_and_second_page_fetched_when_short(self):
        page1 = {"properties": [{"name": f"Holiday Inn Test {i}", "total_rate": {"extracted_lowest": 100 + i}} for i in range(6)]
                 + [{"name": "Indie", "total_rate": {"extracted_lowest": 50}}],
                 "serpapi_pagination": {"next_page_token": "tok"}}
        page2 = {"properties": [{"name": f"Westin Test {i}", "total_rate": {"extracted_lowest": 900 + i}} for i in range(6)],
                 "serpapi_pagination": {"next_page_token": "tok2"}}
        calls = []
        def respond(params, key, **kwargs):
            if params["engine"] == "google_flights":
                return {"DFW": FLIGHT_OUT, "JFK": FLIGHT_BACK}[params["departure_id"]]
            calls.append(params.get("next_page_token"))
            return page2 if params.get("next_page_token") else page1
        with patch("travel.providers._request", side_effect=respond):
            _, hotels, _ = live_offers(live_query())
        self.assertEqual(calls, [None, "tok"], "fetches exactly one extra page")
        self.assertIn("Indie", [h["name"] for h in hotels])
        self.assertEqual(len(hotels), 10)
        self.assertTrue(all(h["name"].startswith("Westin") for h in hotels[:6]), "two-card hotels first")
        self.assertEqual(len({h["id"] for h in hotels}), 10)

    def test_independent_cash_minimum_survives_ten_compatible_hotels(self):
        cheap = {"name": "Independent", "total_rate": {"extracted_lowest": 100}}
        chain = [{"name": f"Hilton {i}", "total_rate": {"extracted_lowest": 200 + i}}
                 for i in range(10)]
        payload = {"properties": chain + [cheap, dict(cheap)],
                   "serpapi_pagination": {"next_page_token": "unused"}}
        respond = fake_provider({"DFW": FLIGHT_OUT, "JFK": FLIGHT_BACK}, payload)
        with patch("travel.providers._request", side_effect=respond) as request:
            flights, hotels, warnings = live_offers(live_query())
        self.assertEqual(request.call_count, 3)
        self.assertEqual(len(hotels), 10)
        self.assertEqual([h["name"] for h in hotels].count("Independent"), 1)
        self.assertTrue(any("Only 9 qualified" in w for w in warnings))
        result = compare(live_query(), flights, hotels, warnings)
        self.assertEqual(result["summary"]["hotel_offer_id"], "LIVE-H11")
        self.assertEqual(result["hotels"][0]["total_cash_usd"], 100)
        self.assertEqual(result["summary"]["known_trip_cash_usd"], 450)
        self.assertFalse(result["summary"]["price_complete"])

    def test_cash_minimum_beyond_both_leg_cutoffs(self):
        for preceding in (6, 12, 100):
            with self.subTest(preceding=preceding):
                fares = [{"price": 200 + i} for i in range(preceding)]
                out = {"best_flights": fares, "other_flights": [{"price": 50}]}
                back = {"best_flights": fares, "other_flights": [{"price": 100}]}
                respond = fake_provider({"DFW": out, "JFK": back}, HOTELS)
                with patch("travel.providers._request", side_effect=respond) as request, \
                     patch("travel.providers._flight_combo_data", wraps=providers._flight_combo_data) as build:
                    flights, hotels, warnings = live_offers(live_query())
                self.assertEqual(request.call_count, 3)
                self.assertLessEqual(build.call_count, 36)
                self.assertEqual(len(flights), 10)
                self.assertEqual(min(f["base_per_traveler_usd"] for f in flights), 150)
                result = compare(live_query(), flights, hotels, warnings)
                self.assertEqual(result["summary"]["flight_offer_id"], result["flights"][0]["id"])
                self.assertEqual(result["summary"]["known_trip_cash_usd"], 450)

    def test_exclude_wrong_route_date_and_impossible_return(self):
        def leg(price, arrival, origin="DFW", date="2027-03-11"):
            return {"price": price, "flights": [{
                "departure_airport": {"id": origin, "time": date + " 10:00"},
                "arrival_airport": {"id": "JFK", "time": arrival}}]}

        out = {"best_flights": [leg(1, "2027-03-11 14:00", origin="DAL"),
                                leg(2, "2027-03-12 14:00", date="2027-03-12"),
                                leg(3, "2027-03-15 11:00"), leg(50, "2027-03-11 14:00")]}
        flights, _, _ = self.run_live(flights={"DFW": out, "JFK": FLIGHT_BACK})
        self.assertEqual([f["base_per_traveler_usd"] for f in flights], [200])

    def test_duplicate_legs_do_not_fill_slots_or_merge_distinct_fares(self):
        leg = {"price": 50, "ticket_type": "basic"}
        out = {"best_flights": [leg, dict(leg), dict(leg, ticket_type="flex")]}
        flights, _, _ = self.run_live(flights={"DFW": out, "JFK": FLIGHT_BACK})
        self.assertEqual(len(flights), 2)

    def test_bounded_pairing_matches_exhaustive_minimum(self):
        seed = 20261222
        rng = random.Random(seed)

        def fares(field):
            return [{"price": rng.randint(1, 1000), "flights": [{
                field: {"time": f"2027-03-15 {rng.randrange(24):02d}:00"}}]}
                for _ in range(rng.randint(1, 20))]

        for case in range(100):
            with self.subTest(seed=seed, case=case):
                out = fares("arrival_airport")
                back = fares("departure_airport")
                expected = [o["price"] + b["price"] for o in out for b in back
                            if o["flights"][0]["arrival_airport"]["time"] <
                            b["flights"][0]["departure_airport"]["time"]]
                payload = {"DFW": {"best_flights": out}, "JFK": {"other_flights": back}}
                flights, _, _ = self.run_live(flights=payload)
                actual = [f["base_per_traveler_usd"] for f in flights]
                self.assertEqual(min(actual, default=None), min(expected, default=None))

    def test_empty_flight_leg_is_reported(self):
        flights, _, warnings = self.run_live(flights={"DFW": FLIGHT_OUT, "JFK": {"best_flights": []}})
        self.assertEqual(flights, [])
        self.assertTrue(any("no priced return listings" in w for w in warnings))

    def test_hotel_provider_error_keeps_flights_without_demo_fallback(self):
        flights, hotels, warnings = self.run_live(hotel_error="Live provider HTTP error (500).")
        self.assertEqual(len(flights), 1)
        self.assertEqual(hotels, [])
        self.assertTrue(any("Live hotel search failed" in w and "NOT substituted" in w for w in warnings))
        self.assertTrue(all(f["data_status"].startswith("LIVE") for f in flights))

    def test_flight_provider_error_keeps_hotels(self):
        flights, hotels, warnings = self.run_live(flight_error="Cannot reach live provider")
        self.assertEqual(flights, [])
        self.assertEqual(len(hotels), 3)
        self.assertTrue(any("Live flight search failed" in w for w in warnings))

    def test_both_provider_errors_raise(self):
        with self.assertRaisesRegex(ValueError, "flights .* and hotels"):
            self.run_live(flight_error="down", hotel_error="down")

    def test_page_two_failure_keeps_first_page_and_never_retries(self):
        first = {**HOTELS, "serpapi_pagination": {"next_page_token": "next"}}
        for failure in (TimeoutError("private"), URLError("private"), ValueError("private"),
                        {"properties": 5}, ["not an object"], {"error": "private"}):
            with self.subTest(failure=failure):
                with patch("travel.providers._request", side_effect=[FLIGHT_OUT, FLIGHT_BACK, first, failure]) as req:
                    flights, hotels, warnings = live_offers(live_query())
                self.assertEqual(req.call_count, 4)
                self.assertEqual(len(hotels), 3)
                self.assertEqual(len(flights), 1)
                self.assertTrue(any("first page" in w for w in warnings))
                self.assertNotIn("private", str(warnings))
                self.assertEqual(hotels[0]["source_url"], "https://example.com/hotel")
                self.assertTrue(all(h["observed_utc"] and h["data_status"].startswith("LIVE") for h in hotels))

    def test_malformed_listings_do_not_hide_valid_siblings(self):
        invalid = [{"price": True}, {"price": 5, "flights": 1},
                   {"price": 5, "flights": [{"departure_airport": "bad"}]}]
        out = {**FLIGHT_OUT, "other_flights": invalid, "search_metadata": 1}
        props = [None, {"total_rate": "bad"}, {"total_rate": {"extracted_lowest": True}}]
        flights, hotels, warnings = self.run_live(
            flights={"DFW": out, "JFK": FLIGHT_BACK},
            hotels={"properties": props + HOTELS["properties"], "serpapi_pagination": 1})
        self.assertEqual([f["base_per_traveler_usd"] for f in flights], [350])
        self.assertEqual(len(hotels), 3)
        self.assertTrue(any("skipped" in w.lower() for w in warnings))

    def test_malformed_flights_preserve_hotels_without_echoing_errors(self):
        for payload in (None, {"best_flights": "bad"}, {"error": "private"}, TimeoutError("private")):
            with self.subTest(payload=payload):
                with patch("travel.providers._request", side_effect=[payload, HOTELS]):
                    flights, hotels, warnings = live_offers(live_query())
                self.assertFalse(flights)
                self.assertEqual(len(hotels), 3)
                self.assertNotIn("private", str(warnings))
                self.assertTrue(any("flight search failed" in w for w in warnings))

    def test_source_links_drop_credentials(self):
        self.assertIsNone(_safe_url("https://example.com/search?API_KEY=private"))
        self.assertIsNone(_safe_url("https://user:private@example.com/test"))

    def test_repeated_page_token_and_separate_retrieval_times(self):
        token = {"next_page_token": "same"}
        pages = [{"properties": [prop], "serpapi_pagination": token} for prop in HOTELS["properties"][:2]]
        with patch("travel.providers._request", side_effect=[FLIGHT_OUT, FLIGHT_BACK, *pages]) as req, \
                patch("travel.providers._now_utc", side_effect=["early", "flight", "first", "second"]):
            flights, hotels, _ = live_offers(live_query())
        self.assertEqual(req.call_count, 4)
        self.assertEqual(flights[0]["observed_utc"], "flight")
        self.assertEqual([h["observed_utc"] for h in hotels], ["first", "second"])

    def test_invalid_json_is_a_sanitized_provider_failure(self):
        from io import BytesIO
        with patch("travel.providers.urlopen", return_value=BytesIO(b"private invalid JSON")):
            with self.assertRaises(providers.ProviderError) as error:
                providers._fetch({"engine": "google_hotels"}, "fake")
        self.assertEqual(error.exception.code, "invalid_response")
        self.assertNotIn("private", str(error.exception))

    def test_live_offers_pass_through_engine(self):
        query = live_query(travelers=2)
        flights, hotels, warnings = self.run_live(travelers=2)
        result = compare(query, flights, hotels, warnings)
        self.assertEqual(result["flights"][0]["total_cash_usd"], 700)
        self.assertEqual(result["hotels"][0]["id"], "LIVE-H4", "cheapest hotel overall, even without a points option")
        self.assertTrue(all(o["fees_incomplete"] for o in result["flights"] + result["hotels"]))


if __name__ == "__main__":
    unittest.main()
