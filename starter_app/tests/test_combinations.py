import unittest

from travel.engine import compare, demo_offers, validate


class CombinationTests(unittest.TestCase):
    def scenario(self, balance, value=1, missing=False):
        query = validate(dict(origin="DALLAS", destination="NYC", depart_date="2027-03-11",
                              return_date="2027-03-15", mode="demo", travelers=1,
                              award_points_balance=balance, point_value_cents=value))
        flights, hotels = demo_offers(query)
        flight = next(f for f in flights if f["id"] == "NYC-F2")
        flight.update(award_points_per_traveler=40000, award_taxes_per_traveler_usd=10,
                      base_per_traveler_usd=500)
        hotel = next(h for h in hotels if h["id"] == "NYC-H2")
        hotel.update(award_points_total=30000, award_taxes_usd=None if missing else 20)
        return compare(query, [flight], [hotel])["summary"]

    def test_no_combined_plan_for_live_or_incomplete_results(self):
        q = validate(dict(origin="DFW", destination="NYC", mode="demo",
                          depart_date="2027-03-11", return_date="2027-03-15",
                          award_points_balance=90000))
        flights, hotels = demo_offers(q)
        self.assertTrue(compare(q, flights, hotels)["summary"]["award_combinations"])
        for query, stays in ((dict(q, mode="live"), hotels), (q, []),
                             (q, [dict(h, fees_incomplete=True) for h in hotels])):
            self.assertIsNone(compare(query, flights, stays)["summary"]["award_combinations"])

    def test_shared_balance(self):
        short = self.scenario(60000)["award_combinations"]
        self.assertEqual(short["lowest_outlay"]["kind"], "hotel")
        self.assertEqual(short["rejected"]["insufficient_points"], 1)
        summary = self.scenario(70000)
        best = summary["award_combinations"]["lowest_cost"]
        self.assertEqual(best["kind"], "both")
        self.assertEqual(best["economic_cost_usd"], 730)
        self.assertEqual(best["ledger"]["demo_pool"]["remaining"], 0)
        self.assertEqual(summary["best_illustrative_award"]["kind"], "hotel")

    def test_zero_high_value_and_unknown_fees(self):
        self.assertEqual(self.scenario(0)["award_combinations"]["lowest_outlay"]["kind"], "cash")
        plans = self.scenario(70000, 4)["award_combinations"]
        self.assertEqual(plans["lowest_cost"], plans["cash_reference"])
        self.assertEqual(plans["lowest_outlay"]["kind"], "both")
        plans = self.scenario(70000, missing=True)["award_combinations"]
        self.assertEqual(plans["lowest_outlay"]["kind"], "flight")
        self.assertIn("unknown_award_fees", plans["rejected"])


class LedgerTests(unittest.TestCase):
    def plans(self, balances, flights=None):
        from travel.combinations import compare_demo

        def offer(name, program, points, fees):
            return dict(id=name, price_complete=True, total_cash_usd=500, points_required=points,
                        award_price_complete=True, award_fees_usd=fees, award_program=program)

        return compare_demo([offer(name, "Demo Miles", points, fee)
                             for name, points, fee in (flights or [("F", 40000, 10)])],
                            [offer("H", "Demo Hotel Points", 30000, 20)], balances, 1)

    def test_isolated_and_partial_balances(self):
        plans = self.plans({"Demo Miles": 70000})
        self.assertEqual(plans["lowest_cost"]["kind"], "flight")
        best = self.plans({"Demo Miles": 35000, "Demo Hotel Points": 30000,
                           "demo_pool": 5000})["lowest_cost"]
        self.assertEqual(best["kind"], "both")
        self.assertEqual(best["ledger"]["Demo Miles"]["transferred_in"], 5000)
        self.assertEqual(best["economic_cost_usd"], 730)

    def test_global_choice_and_stable_ties(self):
        # A costs $400 alone. B costs $410 but leaves enough points for the hotel.
        options = [("A", 40000, 0), ("C", 30000, 110), ("B", 30000, 110)]
        for order in (options, options[::-1]):
            best = self.plans({"demo_pool": 60000}, order)["lowest_cost"]
            self.assertEqual((best["flight_id"], best["kind"], best["economic_cost_usd"]), ("B", "both", 730))
        tie = self.plans({"Demo Miles": 40000}, [("A", 40000, 100)])
        self.assertEqual(tie["lowest_cost"]["kind"], "cash")

    def test_reports_truncation(self):
        plans = self.plans({"demo_pool": 60000}, [(str(i), 100, i) for i in range(11)])
        self.assertTrue(plans["truncated"])
        self.assertEqual(plans["pairs_checked"], 22)


class RoundedTransferTests(unittest.TestCase):
    def test_against_independent_enumeration(self):
        """Try all cash/award pairs and all legal transfers, including excess steps."""
        from itertools import product
        from travel.combinations import compare_demo

        def offer(name, program, price, points, fees):
            return dict(id=name, award_program=program, total_cash_usd=price, points_required=points,
                        award_fees_usd=fees, price_complete=True, award_price_complete=True)

        flights = [offer("A", "Demo Miles", 48, 801, 3), offer("B", "Demo Miles", 50, 1601, 1)]
        hotels = [offer("C", "Demo Hotel Points", 49, 2001, 4), offer("D", "Demo Hotel Points", 55, 4000, 0)]
        for pool, miles, hotel, cpp in product((0, 999, 1000, 1999, 2000, 3000, 3999, 4000, 5000),
                                                (0, 1, 801), (0, 1, 2001), (1, 2, 4)):
            wallets = {"demo_pool": pool, "Demo Miles": miles, "Demo Hotel Points": hotel}
            result = compare_demo(flights, hotels, wallets, cpp, stepped=True)
            expected = []
            for f, h, fa, ha in product(flights, hotels, (False, True), (False, True)):
                fp = f["points_required"] if fa else 0
                hp = h["points_required"] if ha else 0
                cash = (f["award_fees_usd"] if fa else f["total_cash_usd"]) + (
                    h["award_fees_usd"] if ha else h["total_cash_usd"])
                for x in (0, 2000, 3000, 4000, 5000):
                    for y in range(0, pool + 1, 1000):
                        if x + y > pool or miles + x * 4 // 5 < fp or hotel + 2 * y < hp:
                            continue
                        debit = min(fp, miles) + min(hp, hotel) + x + y
                        expected.append((cash * 100 + debit * cpp, cash, debit, f["id"], h["id"]))
            for key, order in (("lowest_cost", (0, 2, 3, 4)), ("lowest_outlay", (1, 0, 2, 3, 4))):
                plan = result[key]
                actual = (round(plan["economic_cost_usd"] * 100), plan["cash_outlay_usd"],
                          plan["points_debited"], plan["flight_id"], plan["hotel_id"])
                self.assertEqual(actual, min(expected, key=lambda row: tuple(row[i] for i in order)),
                                 (wallets, cpp, key))

    def test_bad_demo_inputs(self):
        for field, bad in (("demo_miles", -1), ("demo_hotel", 0.1), ("demo_miles", True),
                           ("demo_miles", 100000001), ("demo_stepped", "true")):
            with self.assertRaises(ValueError):
                validate(dict(origin="DFW", destination="NYC", depart_date="2027-03-11",
                              return_date="2027-03-15", mode="demo", **{field: bad}))
