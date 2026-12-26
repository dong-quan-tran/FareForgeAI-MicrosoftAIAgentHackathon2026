# Backend handoff for Nguyen

Implemented in Johnny's backend branch. Existing request fields and response sections stay in place.

## Price fields

- Each offer now has `price_complete` and `unknown_fee_categories`.
- `fees_incomplete` is set when required amounts are missing or the provider flags incomplete coverage.
- `total_cash_usd` remains the known modeled amount. It is not a confirmed all-in amount when `price_complete` is false.
- Summary `known_trip_cash_usd` contains the known flight + hotel estimate, or null if either component is missing.
- Summary `modeled_trip_cash_usd` is null when either selected component has unknown fees or is missing.
- Summary `price_complete` describes modeled price coverage, never booking availability.

Frontend now distinguishes unknown fees from missing results. When the known total exists but the complete total is null, it shows the known estimate and lists unknown fees. Cards show dates and bag inclusion status. A cash-versus-points panel displays the single-award trip comparison. Search clears old results and ignores stale responses.

## Awards

The UI always shows both payment boxes. `comparison_illustrative_award` returns the best eligible scenario even when it loses to cash or ties. `best_illustrative_award` remains null unless points win. If there is no eligible scenario, the points box explains why comparison is unavailable. Both fields respect balance and complete-fee checks.

`best_illustrative_award` is null unless one affordable, fully modeled award beats the lowest known cash combination with complete fees. Savings compare against the cheapest cash option in that category, rather than the award offer's own cash price.

The candidate retains existing fields and adds `cash_alternative_offer_id`, `cash_alternative_usd`, `award_economic_cost_usd`, `trip_cash_outlay_usd`, `trip_economic_cost_usd`, and `scenario_only`.

### Flight award charges (FF-01)

For each traveler, supply full-itinerary award taxes in `award_taxes_per_traveler_usd` and fees for selected bags in `award_carry_on_per_traveler_usd` and `award_checked_bag_per_traveler_usd`. Zero confirms inclusion. Missing, null, Boolean, negative or non-finite charges are unknown. Cash ticket baggage rules do not establish award entitlements. The fictional flight awards assume included carry-ons and leave checked bags unknown.

Multiply each selected charge by party size and round half up to cents before summing. The offer and selected flight comparison expose party totals in `award_taxes_usd` and `award_baggage_usd`. Their sum is `award_fees_usd` on the offer and `fees_usd` on the comparison. If any required award charge is unknown, the offer lists `award_unknown_fee_categories`, returns null for total award fees and economic cost, and stays out of the comparison. Known cash prices and independently eligible hotel awards remain available.

The original comparison models one redemption and pays cash for the other component. Missing award taxes exclude a candidate. Earned points remain separate and are excluded from the award savings comparison.

### Demo combinations

For complete fictional trips, `summary.award_combinations` independently compares cash, either award and both. Other results return null. Optional `demo_miles` and `demo_hotel` are whole points from 0 to 100 million. They stay in their own programs. The shared pool is `award_points_balance`. No live wallet data or cash-derived estimates enter this comparison.

Transfers are exact 1 to 1 unless `demo_stepped` is true. Each 1,000-point step yields 800 miles (two steps minimum) or 2,000 hotel points (one step minimum). Debit existing program points spent plus shared points sent. Round final economic cost to cents, half up. Give excess transferred units no credit. No extra transfer fee is modeled.

The cheapest complete cash choice and up to ten awards per category give at most 121 pairs. Awards sort by points, fees and ID. Check `truncated` and `pairs_checked` before interpreting results. Rejections count excluded offers for fee and program issues, and excluded pairs for insufficient funds. `best_by_kind` and `lowest_cost` rank by economic cost, then total points debited, offer IDs and payment type. `lowest_outlay` ranks cash paid first, then uses that same order.

Fare/room conditions can differ between alternatives; the explanation flags that limitation. These are scenario comparisons, not verified equivalent booking quotes.

## Provider expectations

Keep `fees_incomplete=true` when the provider has unknown fees, even if legacy numeric fields contain zero. Prefer null for genuinely missing prices. Keep real zero only for a confirmed zero charge. Set bag inclusion flags to true only when confirmed.

Johnny has also updated `starter_app/web/app.js` and `styles.css` while Nguyen handles the API. Provider files are unchanged. Pull these frontend changes before editing those files.

## Verification

Run `python scripts/portability_check.py` from the repo root. Regression cases cover missing fees, selected baggage, missing trip components, award baseline errors, missing award taxes, and insufficient points.
