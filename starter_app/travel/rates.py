"""Read an operator-provided transfer feed independently of listing caches."""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit


_snapshot = ContextVar("transfer_snapshot", default=None)


@contextmanager
def snapshot():
    """Use one feed and one evaluation time for the entire request."""
    token = _snapshot.set((read_feed(), datetime.now(timezone.utc)))
    try:
        yield
    finally:
        _snapshot.reset(token)


def current():
    return _snapshot.get() or (read_feed(), datetime.now(timezone.utc))


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError
    return parsed


def read_feed():
    path = os.getenv("FAREFORGE_RATE_FILE")
    if not path:
        return {}, "no feed configured"
    try:
        records = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError
        rates = {}
        for record in records:
            key = record["issuer"], record["program"]
            if key in rates:
                raise ValueError
            rates[key] = record
        return rates, "missing route"
    except (OSError, ValueError, KeyError, TypeError):
        return {}, "feed unavailable"


def resolve(card_id, card, partner, checked, feed, now):
    records, reason = feed
    row = records.get((card_id, partner["program"]))
    if row is not None:
        try:
            source = urlsplit(row["source_url"])
            if source.scheme != "https" or not source.hostname:
                raise ValueError
            verified = timestamp(row["verified_at"])
            effective = timestamp(row["effective_at"])
            if verified > now or effective > now:
                raise ValueError
            if now - verified > timedelta(hours=24):
                reason = "stale feed"
            else:
                fields = {k: row[k] for k in ("points", "program_points", "minimum", "increment")}
                if any(type(v) is not int or not 0 < v <= 1000000 for v in fields.values()):
                    raise ValueError
                expiry = None
                if "bonus" in row:
                    bonus = row["bonus"]
                    end = timestamp(bonus["expires_at"])
                    start = timestamp(bonus["starts_at"])
                    if start <= now < end:
                        units = bonus["program_points"]
                        if type(units) is not int or not fields["program_points"] < units <= 1000000:
                            raise ValueError
                        fields["program_points"] = units
                        expiry = bonus["expires_at"]
                return dict(program=partner["program"], **fields, evidence={
                    "status": "Reviewed feed", "source_url": row["source_url"],
                    "effective_at": row["effective_at"], "verified_at": row["verified_at"],
                    "bonus_expires_at": expiry,
                })
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            reason = "invalid evidence"
    try:
        age = (now.date() - datetime.strptime(checked, "%Y-%m-%d").date()).days
        if age > 30:
            reason += ", stale catalog"
        if age < 0 or not card.get("source_url"):
            raise ValueError
    except (ValueError, TypeError):
        reason += ", missing or invalid evidence"
    return dict(partner, evidence={
        "status": "Catalog fallback · " + reason, "source_url": card.get("source_url"),
        "source_updated": card.get("source_updated"), "catalog_checked_on": checked,
        "effective_at": partner.get("effective_at"), "verified_at": checked, "bonus_expires_at": None,
    })


def priced_card(cid, card, checked, feed, now):
    return dict(card, partners=[resolve(cid, card, p, checked, feed, now) for p in card["partners"]])


def refresh(payload):
    """Reprice only the transfer estimates for the displayed listings."""
    from . import airline_points, hotel_points

    if not isinstance(payload, dict):
        raise ValueError("Invalid transfer request")
    flights, hotels = payload.get("flights"), payload.get("hotels")
    travelers = payload.get("travelers")
    if (type(travelers) is not int or not 1 <= travelers <= 6 or
            any(not isinstance(items, list) or len(items) > 10 for items in (flights, hotels))):
        raise ValueError("Invalid transfer request")
    results = {"flights": [], "hotels": []}
    for legs in flights:
        if not isinstance(legs, list) or len(legs) > 2 or any(
                not isinstance(leg, dict) or not isinstance(leg.get("segment_carriers"), list)
                for leg in legs):
            raise ValueError("Invalid flight")
        results["flights"].append(airline_points.estimate({"legs": legs}, travelers))
    for hotel in hotels:
        if not isinstance(hotel, dict):
            raise ValueError("Invalid hotel")
        results["hotels"].append(hotel_points.estimate(hotel.get("name"), hotel.get("basis")))
    return results
