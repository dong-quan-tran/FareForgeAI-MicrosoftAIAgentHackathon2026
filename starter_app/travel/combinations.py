"""Reference comparison for fictional awards with a shared pool and separate program balances."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from itertools import product

MAX_AWARDS = 10  # per component, at most 121 pairs including cash
PROGRAMS = ("Demo Miles", "Demo Hotel Points")


def _choices(offers, program, rejected):
    # Cash has no wallet effect, so only the cheapest complete cash offer matters.
    cash = min((o for o in offers if o["price_complete"]),
               key=lambda o: (o["total_cash_usd"], o["id"]), default=None)
    awards = []
    for offer in offers:
        if offer["points_required"] <= 0:
            continue
        if offer.get("award_program") != program:
            rejected["unsupported_program"] += 1
        elif not offer["award_price_complete"]:
            rejected["unknown_award_fees"] += 1
        else:
            awards.append(offer)
    awards.sort(key=lambda o: (o["points_required"], o["award_fees_usd"], o["id"]))
    return [(cash, False), *((offer, True) for offer in awards[:MAX_AWARDS])], len(awards) > MAX_AWARDS


def _fund(program, required, available, stepped):
    """Transfer only the shortfall. Both fictional routes use whole issuer steps."""
    direct = min(required, available)
    shortage = required - direct
    if stepped:
        # Each 1,000 issuer points yields 800 flight or 2,000 hotel points.
        output, minimum_steps = (800, 2) if program == "Demo Miles" else (2000, 1)
        steps = max(minimum_steps, (shortage + output - 1) // output) if shortage else 0
        sent, received = steps * 1000, steps * output
    else:
        sent = received = shortage
    return dict(available=available, direct=direct, issuer_points=sent, transferred_in=received,
                consumed=required, remaining=available + received - required, excess=received - shortage)


def compare_demo(flights, hotels, balances, cents, *, stepped=False):
    """Charge original balances spent once. Give excess transferred units no resale credit."""
    rejected = Counter()
    air, air_cut = _choices(flights, PROGRAMS[0], rejected)
    stays, stay_cut = _choices(hotels, PROGRAMS[1], rejected)
    if air[0][0] is None or stays[0][0] is None:
        return None

    plans = []
    for (flight, fly_award), (hotel, stay_award) in product(air, stays):
        ledger = {}
        cash = Decimal(0)
        used = transferred = 0
        for offer, award, program in zip((flight, hotel), (fly_award, stay_award), PROGRAMS):
            cash += Decimal(str(offer["award_fees_usd" if award else "total_cash_usd"]))
            points = offer["points_required"] if award else 0
            row = _fund(program, points, balances.get(program, 0), stepped)
            ledger[program] = row
            used += points
            transferred += row["issuer_points"]
        pool = balances.get("demo_pool", 0)
        if transferred > pool:
            rejected["insufficient_points"] += 1
            continue
        ledger["demo_pool"] = dict(available=pool, transferred_out=transferred, remaining=pool - transferred)
        debit = transferred + sum(ledger[p]["direct"] for p in PROGRAMS)
        cost = (cash + debit * Decimal(str(cents)) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        kind = ("cash", "flight", "hotel", "both")[fly_award + 2 * stay_award]
        plans.append(dict(kind=kind, flight_id=flight["id"], hotel_id=hotel["id"], ledger=ledger,
                          points_consumed=used, points_debited=debit, cash_outlay_usd=float(cash), economic_cost_usd=float(cost)))

    def ties(plan):
        return plan["points_debited"], plan["flight_id"], plan["hotel_id"], plan["kind"]

    def cost_order(plan):
        return plan["economic_cost_usd"], ties(plan)

    best_by_kind = {}
    for plan in sorted(plans, key=cost_order):
        best_by_kind.setdefault(plan["kind"], plan)
    return dict(scenario_only=True, stepped=stepped, best_by_kind=best_by_kind,
                cash_reference=plans[0], rejected=dict(rejected),
                lowest_cost=min(plans, key=cost_order),
                lowest_outlay=min(plans, key=lambda p: (p["cash_outlay_usd"], p["economic_cost_usd"], ties(p))),
                pairs_checked=len(air) * len(stays), truncated=air_cut or stay_cut)
