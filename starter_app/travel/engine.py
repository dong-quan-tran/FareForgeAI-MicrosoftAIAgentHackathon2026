"""Deterministic quote normalization, card points, and recommendations.

CRITICAL: Demo offers are fictional. Live offers from adapters are search-result
estimates, not checkout-verified booking inventory. Never label as guaranteed.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from .combinations import compare_demo
from .airline_points import estimate as estimate_flight_points
from .hotel_points import estimate as estimate_hotel_points

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "sample_offers.json"
CITY_AIRPORTS = {
    "DALLAS": {"DFW", "DAL"}, "NYC": {"JFK", "LGA", "EWR"},
    "NEW YORK": {"JFK", "LGA", "EWR"}, "TYO": {"HND", "NRT"},
    "TOKYO": {"HND", "NRT"}, "LAS VEGAS": {"LAS"}, "LAS": {"LAS"},
}
HOTEL_CITIES = {"DAL": "DALLAS", "DFW": "DALLAS", "JFK": "NYC", "LGA": "NYC", "EWR": "NYC", "NYC": "NYC", "NEW YORK": "NYC",
                "HND": "TYO", "NRT": "TYO", "TYO": "TYO", "TOKYO": "TYO", "LAS": "LAS", "LAS VEGAS": "LAS"}


def airports(value: str) -> set[str]:
    value = value.strip().upper()
    if "," in value:
        return {part.strip() for part in value.split(",") if part.strip()}
    return CITY_AIRPORTS.get(value, {value})


def hotel_city(value: str) -> str:
    if "," in value:
        cities = {hotel_city(code) for code in airports(value)}
        if len(cities) == 1:
            return cities.pop()
    return HOTEL_CITIES.get(value.strip().upper(), value.strip().upper())


def number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        if result != result or result in (float("inf"), float("-inf")):
            return default
        return result
    except (TypeError, ValueError):
        return default


def validate(request: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ValueError("Provide a JSON object.")
    origin = str(request.get("origin", "")).strip().upper()
    destination = str(request.get("destination", "")).strip().upper()
    depart = str(request.get("depart_date", ""))
    returning = str(request.get("return_date", ""))
    if not origin or not destination or len(origin) > 30 or len(destination) > 40:
        raise ValueError("Enter valid origin and destination airports or city names.")
    try:
        outbound = date.fromisoformat(depart)
        inbound = date.fromisoformat(returning)
    except ValueError as exc:
        raise ValueError("Use YYYY-MM-DD travel dates.") from exc
    if inbound <= outbound:
        raise ValueError("Return date must be after departure date.")
    def input_number(key: str, default: float) -> float:
        value = request.get(key, default)
        if isinstance(value, bool):
            raise ValueError(f"{key} must be a finite number.")
        parsed = number(value, float("nan"))
        if parsed != parsed:
            raise ValueError(f"{key} must be a finite number.")
        return parsed

    traveler_count = input_number("travelers", 1)
    if not traveler_count.is_integer():
        raise ValueError("Travelers must be a whole number.")
    travelers = int(traveler_count)
    if not (1 <= travelers <= 6):
        raise ValueError("Travelers must be between 1 and 6.")
    mode = str(request.get("mode", "demo")).lower()
    if mode not in {"demo", "live"}:
        raise ValueError("Mode must be demo or live.")
    if request.get("currency", "USD") != "USD" or request.get("scope", "primary") != "primary":
        raise ValueError("Only USD and primary airport searches are supported.")
    card_name = str(request.get("card_name", "Illustrative travel card"))[:64]
    multiplier = input_number("card_multiplier", 2)
    cpp = input_number("point_value_cents", 1.25)
    balance = input_number("award_points_balance", 0)
    if not balance.is_integer():
        raise ValueError("Points balance must be a whole number.")
    points = int(balance)
    if not (0 <= multiplier <= 20 and 0.1 <= cpp <= 10 and 0 <= points <= 100000000):
        raise ValueError("Review your rewards input values.")
    demo = {}
    if mode == "demo":
        for key in ("demo_miles", "demo_hotel"):
            amount = input_number(key, 0)
            if not amount.is_integer() or not 0 <= amount <= 100000000:
                raise ValueError("Demo balances must be whole numbers from 0 to 100,000,000.")
            demo[key] = int(amount)
        demo["demo_stepped"] = request.get("demo_stepped", False)
        if not isinstance(demo["demo_stepped"], bool):
            raise ValueError("Demo transfer selection must be true or false.")
    for key in ("checked_bag", "carry_on", "nonstop"):
        if key in request and not isinstance(request[key], bool):
            raise ValueError(f"{key} must be true or false.")
    return {**demo, "nonstop": request.get("nonstop", False), "origin": origin, "destination": destination, "depart_date": depart, "return_date": returning,
            "travelers": travelers, "mode": mode, "currency": "USD", "scope": "primary", "card_name": card_name,
            "card_multiplier": multiplier, "point_value_cents": cpp, "award_points_balance": points,
            "checked_bag": bool(request.get("checked_bag", False)),
            "carry_on": bool(request.get("carry_on", True))}


def demo_offers(query: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    origin_codes, destination_codes = airports(query["origin"]), airports(query["destination"])
    flights = [f for f in data["flights"]
               if f["origin"] in origin_codes and f["destination"] in destination_codes
               and f["depart_date"] == query["depart_date"] and f["return_date"] == query["return_date"]]
    hotels = [h for h in data["hotels"] if h["city"] == hotel_city(query["destination"])
              and h["checkin"] == query["depart_date"] and h["checkout"] == query["return_date"]
              and query["travelers"] <= h["max_occupancy"]]
    for offer in flights + hotels:
        offer["data_status"] = "FICTIONAL DEMO DATA"
        offer["checkout_verified"] = False
        offer["booking_url"] = None
    return flights, hotels


def price_evidence(offer: dict, query: dict, hotel: bool = False) -> dict:
    """Keep missing charges distinct from a confirmed zero-dollar charge."""
    unknown = list(offer.get("unknown_fee_categories") or [])
    fields = [("stay_rate_usd", "stay rate"), ("mandatory_fees_usd", "hotel mandatory fees")] if hotel else [
        ("base_per_traveler_usd", "base fare"), ("mandatory_per_traveler_usd", "flight mandatory fees")]
    if not hotel:
        for flag, included, amount, label in (
            ("carry_on", "carry_on_included", "carry_on_per_traveler_usd", "carry-on fees"),
            ("checked_bag", "checked_bag_included", "checked_bag_per_traveler_usd", "checked bag fees"),
        ):
            if query[flag] and offer.get(included) is not True:
                fields.append((amount, label))
                if offer.get("fees_incomplete") and offer.get(included) is None:
                    unknown.append(label)
    for field, label in fields:
        if isinstance(offer.get(field), bool) or number(offer.get(field), -1) < 0:
            unknown.append(label)
    if offer.get("fees_incomplete") or offer.get("price_complete") is False:
        unknown.append("unconfirmed mandatory charges")
    unknown = list(dict.fromkeys(unknown))
    return {"price_complete": not unknown, "unknown_fee_categories": unknown,
            "fees_incomplete": bool(unknown)}


def flight_award_costs(offer: dict, query: dict, points: int, cash_complete: bool) -> dict:
    """Award fees are independent of the cash fare, even on the same flight."""
    if not points:
        return {"award_price_complete": False, "award_fees_usd": 0,
                "award_economic_cost_usd": None, "award_unknown_fee_categories": []}

    unknown = []

    def party_charge(field: str, label: str) -> Decimal | None:
        raw = offer.get(field)
        value = number(raw, -1)
        if isinstance(raw, bool) or value < 0:
            unknown.append(label)
            return None
        # Round each party charge once, before summing the displayed amounts.
        return (Decimal(str(value)) * query["travelers"]).quantize(Decimal("0.01"), ROUND_HALF_UP)

    taxes = party_charge("award_taxes_per_traveler_usd", "award taxes")
    bags = [party_charge(f"award_{key}_per_traveler_usd", label)
            for key, label in (("carry_on", "carry-on fees"), ("checked_bag", "checked bag fees"))
            if query[key]]
    baggage = None if None in bags else sum(bags, Decimal(0))
    fees = taxes + baggage if taxes is not None and baggage is not None else None
    complete = cash_complete and fees is not None
    economic_cost = None
    if complete:
        points_value = points * Decimal(str(query["point_value_cents"])) / 100
        economic_cost = float((fees + points_value).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return {"award_taxes_usd": float(taxes) if taxes is not None else None,
            "award_baggage_usd": float(baggage) if baggage is not None else None,
            "award_fees_usd": float(fees) if fees is not None else None,
            "award_price_complete": complete, "award_unknown_fee_categories": unknown,
            "award_economic_cost_usd": economic_cost}


def price_flight(offer: dict[str, Any], query: dict[str, Any]) -> dict[str, Any]:
    travelers = query["travelers"]
    per_person = number(offer.get("base_per_traveler_usd")) + number(offer.get("mandatory_per_traveler_usd"))
    if query["checked_bag"] and not offer.get("checked_bag_included", False):
        per_person += number(offer.get("checked_bag_per_traveler_usd"))
    if query["carry_on"] and not offer.get("carry_on_included", False):
        per_person += number(offer.get("carry_on_per_traveler_usd"))
    total = round(per_person * travelers, 2)
    points = int(number(offer.get("award_points_per_traveler", 0)) * travelers)
    enriched = dict(offer, total_cash_usd=total, points_required=points)
    enriched.update(price_evidence(offer, query))
    enriched.update(flight_award_costs(offer, query, points, enriched["price_complete"]))
    enriched["reward_points_earned"] = int(total * query["card_multiplier"])
    enriched["cash_after_rewards_estimate_usd"] = round(total - enriched["reward_points_earned"] * query["point_value_cents"] / 100, 2)
    enriched["award_affordable"] = bool(points and query["award_points_balance"] >= points)
    enriched["points_estimate"] = estimate_flight_points(offer, travelers)
    # Sort key for "Sort by points": fewest card points regardless of card; listed award price as fallback.
    enriched["points_sort_value"] = (enriched["points_estimate"]["lowest_card_points"] if enriched["points_estimate"]
                                     else points or None)
    return enriched


def price_hotel(offer: dict[str, Any], query: dict[str, Any]) -> dict[str, Any]:
    total = round(number(offer.get("stay_rate_usd")) + number(offer.get("mandatory_fees_usd")), 2)
    points = int(number(offer.get("award_points_total", 0)))
    fees = round(number(offer.get("award_taxes_usd")), 2)
    enriched = dict(offer, total_cash_usd=total, points_required=points, award_fees_usd=fees)
    enriched.update(price_evidence(offer, query, hotel=True))
    enriched["award_price_complete"] = bool(points and enriched["price_complete"] and
        number(offer.get("award_taxes_usd"), -1) >= 0)
    enriched["reward_points_earned"] = int(total * query["card_multiplier"])
    enriched["cash_after_rewards_estimate_usd"] = round(total - enriched["reward_points_earned"] * query["point_value_cents"] / 100, 2)
    enriched["award_economic_cost_usd"] = round(fees + points * query["point_value_cents"] / 100, 2) if points else None
    enriched["award_affordable"] = bool(points and query["award_points_balance"] >= points)
    basis = offer.get("stay_rate_before_taxes_usd") or total
    enriched["points_estimate"] = estimate_hotel_points(offer.get("name"), basis)
    # Sort key for "Sort by points": fewest card points regardless of card; listed award price as fallback.
    enriched["points_sort_value"] = (enriched["points_estimate"]["lowest_card_points"] if enriched["points_estimate"]
                                     else points or None)
    return enriched


def compare(query: dict[str, Any], flight_raw: list[dict], hotel_raw: list[dict], warnings: list[str] | None = None) -> dict[str, Any]:
    if query.get("nonstop"):
        flight_raw = [f for f in flight_raw if f.get("stops") == 0]
    flights = sorted([price_flight(f, query) for f in flight_raw], key=lambda f: f["total_cash_usd"])
    hotels = sorted([price_hotel(h, query) for h in hotel_raw], key=lambda h: h["total_cash_usd"])
    lowest_flight, lowest_hotel = (flights[0] if flights else None), (hotels[0] if hotels else None)
    total = round((lowest_flight["total_cash_usd"] if lowest_flight else 0) +
                  (lowest_hotel["total_cash_usd"] if lowest_hotel else 0), 2)
    best_award = None
    comparison_award = None
    complete = bool(lowest_flight and lowest_hotel and lowest_flight["price_complete"] and lowest_hotel["price_complete"])
    for kind, entries in (("flight", flights), ("hotel", hotels)):
        baseline = entries[0] if entries else None
        other = lowest_hotel if kind == "flight" else lowest_flight
        for offer in entries:
            if complete and offer["award_affordable"] and offer["award_price_complete"]:
                savings = round(baseline["total_cash_usd"] - offer["award_economic_cost_usd"], 2)
                candidate = {"kind": kind, "offer_id": offer["id"], "points": offer["points_required"],
                             "fees_usd": offer["award_fees_usd"], "economic_savings_usd": savings,
                             "cash_alternative_offer_id": baseline["id"],
                             "cash_alternative_usd": baseline["total_cash_usd"],
                             "award_economic_cost_usd": offer["award_economic_cost_usd"],
                             "trip_cash_outlay_usd": round(other["total_cash_usd"] + offer["award_fees_usd"], 2),
                             "trip_economic_cost_usd": round(other["total_cash_usd"] + offer["award_economic_cost_usd"], 2),
                             "scenario_only": True,
                             "award_program": offer.get("award_program")}
                if kind == "flight":
                    candidate.update(award_taxes_usd=offer["award_taxes_usd"],
                                     award_baggage_usd=offer["award_baggage_usd"])
                if comparison_award is None or savings > comparison_award["economic_savings_usd"]:
                    comparison_award = candidate
    if comparison_award and comparison_award["economic_savings_usd"] > 0:
        best_award = comparison_award
    recommendations = []
    if lowest_flight:
        label = "Lowest modeled flight cost" if lowest_flight["price_complete"] else "Lowest known flight estimate"
        detail = "including selected baggage" if lowest_flight["price_complete"] else "required fees remain unknown"
        party = "1 traveler" if query["travelers"] == 1 else f"{query['travelers']} travelers"
        recommendations.append(f"{label}: ${lowest_flight['total_cash_usd']:,.2f} for {party}, {detail}.")
    if lowest_hotel:
        label = "Lowest modeled hotel cost" if lowest_hotel["price_complete"] else "Lowest known hotel estimate"
        detail = "including mandatory fees" if lowest_hotel["price_complete"] else "required fees remain unknown"
        recommendations.append(f"{label}: ${lowest_hotel['total_cash_usd']:,.2f} for the full stay, {detail}.")
    for flight in flights:
        missing = flight["award_unknown_fee_categories"]
        if missing and flight["award_affordable"]:
            recommendations.append(
                f"Excluded flight award {flight['id']} because these charges are unknown: {', '.join(missing)}."
            )
    if best_award and best_award["economic_savings_usd"] > 0:
        recommendations.append(f"Scenario only: {best_award['kind']} award {best_award['offer_id']} uses {best_award['points']:,} points + ${best_award['fees_usd']:,.2f} cash fees. Its economic cost is ${best_award['award_economic_cost_usd']:,.2f}, versus ${best_award['cash_alternative_usd']:,.2f} for cash option {best_award['cash_alternative_offer_id']}. Estimated economic savings: ${best_award['economic_savings_usd']:,.2f}. With the other trip component paid in cash, trip cash outlay is ${best_award['trip_cash_outlay_usd']:,.2f} and economic cost is ${best_award['trip_economic_cost_usd']:,.2f}. Compare fare/room conditions; verify inventory and program eligibility. Earned points are excluded from this comparison.")
    elif complete:
        recommendations.append("No single award with complete fees funded by the shared balance beats the lowest modeled cash combination at your point valuation.")
    if not flights or not hotels:
        recommendations.append("Incomplete trip results: no flight or hotel match for part of this search. Do not describe the total as a complete trip quote.")
    all_warnings = list(warnings or [])
    if flights and hotels and not complete:
        all_warnings.append("Required fees are unknown. The known trip estimate is not a complete all-in price; award recommendations are withheld.")
    if best_award:
        all_warnings.append("The single-award comparison uses only the shared balance. The entered balance is a scenario, not a verified program balance or proof of transfer eligibility. Fare and room conditions may differ.")
    if query["mode"] == "demo":
        all_warnings.insert(0, "Fictional demo. These prices and points examples cannot be booked.")
    else:
        all_warnings.insert(0, "Live listing prices are preliminary. An estimated transfer is not an award quote. Taxes, bag fees, room inclusions, fare rules, booking links, and checkout availability require independent verification.")
    return {"query": query, "flights": flights, "hotels": hotels,
            "summary": {"flight_offer_id": lowest_flight["id"] if lowest_flight else None,
                        "hotel_offer_id": lowest_hotel["id"] if lowest_hotel else None,
                        "price_complete": complete,
                        "known_trip_cash_usd": total if flights and hotels else None,
                        "modeled_trip_cash_usd": total if complete else None,
                        "award_combinations": compare_demo(
                            flights, hotels, {"demo_pool": query["award_points_balance"],
                                              "Demo Miles": query.get("demo_miles", 0),
                                              "Demo Hotel Points": query.get("demo_hotel", 0)},
                            query["point_value_cents"], stepped=query.get("demo_stepped", False)
                        ) if complete and query["mode"] == "demo" else None,
                        "best_illustrative_award": best_award,
                        "comparison_illustrative_award": comparison_award,
                        "modeled_points_earned_if_cash": (lowest_flight["reward_points_earned"] if lowest_flight else 0) + (lowest_hotel["reward_points_earned"] if lowest_hotel else 0),
                        "recommendations": recommendations},
            "warnings": all_warnings}
