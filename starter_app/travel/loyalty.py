"""Shared loyalty-points estimator for hotel and airline catalogs.

ESTIMATES ONLY. Live listings carry no award prices, so points are derived from cash:
cash ÷ a published average value per point, then converted to each card's points with
its transfer ratio. Real award prices are dynamic and can differ substantially.

Catalog JSON shape (data/hotel_points.json, data/airline_points.json):
  programs: {id: {name, short, cents_per_point, brands: [regex, ...]}}
  cards:    {id: {name, short, source_url, source_updated, increment,
                  partners: [{program, points, program_points, minimum?, increment?, note?}]}}
A ratio of points:program_points = 5:4 means 1,000 card points -> 800 program points.
"""
from __future__ import annotations

import json
import math
import re
from decimal import Decimal
from itertools import product
from functools import cached_property
from pathlib import Path
from typing import Any, Callable, Iterable

from . import rates

# (own_program or None, partner_programs, cash_usd, label)
Part = tuple[str | None, list[str], float, str]

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def ratio_label(partner: dict[str, Any]) -> str:
    points, units = partner["points"], partner["program_points"]
    scale = 1000 // points if 1000 % points == 0 else 1
    return f"{points * scale:,}:{units * scale:,}"


class Catalog:
    def __init__(self, filename: str):
        self.path = DATA_DIR / filename

    @cached_property
    def data(self) -> dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    @cached_property
    def _patterns(self) -> list[tuple[str, re.Pattern]]:
        return [(pid, re.compile(r"\b(?:" + "|".join(p["brands"]) + r")\b", re.IGNORECASE))
                for pid, p in self.data["programs"].items() if p.get("brands")]

    def detect(self, name: Any) -> str | None:
        """Program whose brand words appear in `name`; None if unrecognised."""
        if not isinstance(name, str):
            return None
        return next((pid for pid, pattern in self._patterns if pattern.search(name)), None)

    def _partner(self, card: dict[str, Any], program_id: str) -> dict[str, Any] | None:
        return next((p for p in card["partners"] if p["program"] == program_id), None)

    def _options(self, card: dict[str, Any], part: Part) -> list[str]:
        own, partners, _, _ = part
        return [pid for pid in dict.fromkeys([own, *partners]) if pid and self._partner(card, pid)]

    def _plan(self, card, parts, destinations):
        grouped = {}
        indirect = 0
        for (own, _, cash, label), pid in zip(parts, destinations):
            entry = grouped.setdefault(pid, {"cash": Decimal(0), "labels": [], "partner": False})
            entry["cash"] += Decimal(str(cash))
            entry["labels"].append(label)
            entry["partner"] |= pid != own
            indirect += pid != own

        total = 0
        for pid, entry in grouped.items():
            cents = self.data["programs"][pid]["cents_per_point"]
            points = math.ceil(entry["cash"] / Decimal(str(cents))) * 100
            route = self._partner(card, pid)
            increment = int(route.get("increment", card["increment"]))
            minimum = int(route.get("minimum", increment))
            # One step transfers increment * units / points into the destination.
            numerator = points * route["points"]
            denominator = increment * route["program_points"]
            steps = (numerator + denominator - 1) // denominator
            amount = max((minimum + increment - 1) // increment, steps) * increment
            total += amount
            entry["points"] = points
            entry["transfer"] = {
                "card_points": amount, "minimum": minimum, "increment": increment,
                "ratio_card_points": route["points"], "ratio_program_points": route["program_points"],
                **route["evidence"],
            }
        return (total, indirect), grouped

    def cards_covering(self, parts: Iterable[Part]) -> list[str]:
        """Cards that can reach a program for EVERY part (empty if any part has no program)."""
        parts = list(parts)
        if not parts:
            return []
        return [cid for cid, card in self.data["cards"].items()
                if all(self._options(card, part) for part in parts)]

    def estimate(self, parts: list[Part]) -> dict[str, Any] | None:
        """Estimate for one offer made of parts (own_program, partner_programs, cash_usd, label),
        e.g. one part per flight leg. Compare rounded totals across reachable destinations."""
        if not parts or any(type(cash) not in (int, float) or not 0 < cash < math.inf
                            for _, _, cash, _ in parts):
            return None
        cards = []
        feed, now = rates.current()
        for cid, card in self.data["cards"].items():
            # Offers have one stay or up to two flight legs. Compare joint assignments
            # because a shared destination can avoid a second transfer minimum.
            options = [self._options(card, part) for part in parts]
            if not all(options):
                continue
            card = rates.priced_card(cid, card, self.data.get("checked_on"), feed, now)
            plans = (self._plan(card, parts, choice) for choice in product(*options))
            (total, _), grouped = min(plans, key=lambda plan: plan[0])
            programs, ratios, notes = [], [], []
            for pid, entry in grouped.items():
                program = self.data["programs"][pid]
                partner = self._partner(card, pid)
                programs.append({"program": pid, "name": program["name"], "short": program["short"],
                                 "cents_per_point": program["cents_per_point"],
                                 "cash_basis_usd": float(round(entry["cash"], 2)), "program_points": entry["points"],
                                 "transfer": entry["transfer"],
                                 "covers": entry["labels"], "via_partner": entry["partner"]})
                ratios.append(f"{program['short']} {ratio_label(partner)}")
                if partner.get("note"):
                    notes.append(f"{program['short']}: {partner['note']}")
            cards.append({"card": cid, "card_name": card["name"], "card_short": card["short"],
                          "card_points": total, "ratios": ratios, "notes": notes, "programs": programs})
        if not cards:
            return None
        cards.sort(key=lambda c: (c["card_points"], c["card_name"]))
        lowest = cards[0]["card_points"]
        source = self.data["valuation_source"]
        return {"estimate": True, "rates_checked_on": self.data.get("checked_on"),
                "programs": cards[0]["programs"], "cards": cards, "card_count": len(cards),
                "lowest_card_points": lowest,
                "lowest_cards": [c["card_short"] for c in cards if c["card_points"] == lowest],
                "valuation_source": source["name"], "valuation_url": source["url"]}

    def public_sources(self) -> dict[str, Any]:
        return {"checked_on": self.data["checked_on"], "notice": self.data["notice"],
                "valuation_source": self.data["valuation_source"],
                "cards": [{"name": c["name"], "source_url": c["source_url"], "source_updated": c["source_updated"]}
                          for c in self.data["cards"].values()]}


def top_compatible(items: list[dict[str, Any]], card_count: Callable[[dict[str, Any]], int],
                   cash: Callable[[dict[str, Any]], float], limit: int = 10) -> tuple[list[dict[str, Any]], int]:
    """Reserve a cash minimum, retaining card-first order among selected offers."""
    if limit <= 0 or not items:
        return [], 0

    def cash_key(item):
        return (cash(item), item.get("name") or "", item.get("source_url") or "",
                item.get("room_type") or "", item.get("id") or "")

    ranked = sorted(((card_count(item), item) for item in items),
                    key=lambda pair: (-pair[0], cash_key(pair[1])))
    chosen = ranked[:limit]
    # Prefer the better-covered option when the minimum price is tied.
    cheapest = min(ranked, key=lambda pair: cash(pair[1]))
    if cheapest not in chosen:
        chosen[-1] = cheapest
    return [item for _, item in chosen], sum(count > 0 for count, _ in chosen)
