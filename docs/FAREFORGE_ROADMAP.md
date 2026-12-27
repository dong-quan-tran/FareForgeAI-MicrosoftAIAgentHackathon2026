# FareForge AI improvement plan

**Last reviewed** 2026-12-27 · **Stage** v2.0 complete, v2.1 in progress · **Next task** FF-14 in progress

[Repository](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026) · [Audited source](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/tree/a09ce572efbcd7ae8fbee5b2fdf067838f5b315d) · [Test scenarios](../evaluation/test_scenarios.json) · [QA plan](QA_TEST_PLAN.md)

## 1. What we are building

**Primary objective** — let travelers see real-time flight and hotel prices and current points conversion rates side by side. Show the source, effective date when available, and last retrieval or verification time for each. Let users refresh a search and see which inputs changed. Clearly flag cached, stale, unavailable or estimated values.

**Current coverage** — live listing searches are on demand and providers may cache prices. Chase and Amex transfer ratios use a configured export or dated fallback catalogs. A published cents-per-point valuation is an estimate of value, separate from an issuer transfer ratio or an actual award quote. FF-08 added refresh and retrieval evidence. FF-10 tracks transfer verification.

Help travelers answer three questions. What will this trip cost for my entire party? Would using my points improve that outcome? What still needs verification before I act?

The first release should earn trust on a small set of searches. A traveler should be able to reproduce the arithmetic, see which listings were considered, and distinguish an award quote from an estimate derived from a cash price. Wider coverage and conversational search come after those guarantees hold.

**Next deliverable** — let travelers explicitly save and delete a trip on this device. Keep prices separate and refresh them before showing current results. Keep the existing offline demo working. The remaining releases are proposals, sequenced by dependency. Version numbers describe milestones and do not imply published releases or deadlines.

### Resume here at the beginning of each session

1. Read [the current roadmap on main](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/blob/main/docs/FAREFORGE_ROADMAP.md) and check the latest session handoff. Use main as the source of truth. Check active branches for pending changes before editing.
2. Check the current commit, changed files, open PRs and relevant CI runs. Preserve existing work. If the code has changed, reproduce the problem again before editing.
3. Read the last [handoff](#12-session-handoff) and select the first unblocked unchecked item in the tracker. A task marked in review should be checked for feedback before starting overlapping work.
4. Record the task ID, branch, starting SHA, and one observable acceptance test. Limit the change to that outcome. Add the test, observe the failure, implement, then run focused and full checks.
5. Update the tracker, decision log and handoff with evidence. Link commits or PRs when they exist. Distinguish local success, CI success, merged work and deployment. Keep incomplete tasks unchecked.
6. Use this document as project context. A planned task does not authorize publication, paid services, real bookings, point transfers or a production deployment.

### Work tracker

| Done | ID | Deliverable | Depends on | Completion evidence |
|---|---|---|---|---|
| [x] | FF-00 | Baseline and reproducible audit | — | Section 2, 59 tests passed |
| [x] | FF-01 | Award baggage and complete costs | FF-00 | [PR #1](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/1) merged, four fee cases passed |
| [x] | FF-02 | Preserve cheapest retrieved cash options | FF-00 | [PR #2](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/2) merged, [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51240551387) |
| [x] | FF-03 | Preserve partial provider results | FF-00 | [PR #3](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/3) merged, [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51438884517) |
| [x] | FF-04 | Consistent trip presets | FF-00 | [PR #4](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/4) merged, [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51440155816) |
| [x] | FF-05 | Continuous integration and browser checks | FF-00 | [PR #5](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/5) merged, [all checks passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51457957763) |
| [x] | FF-06 | Standalone product identity and docs | FF-01–05 | [PR #6](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/6) merged, Linux and Windows launch verified, three layouts reviewed |
| [x] | FF-07 | Accessible comparisons and filters | FF-06 | [PR #7](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/7) merged, [main checks passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51486750370) |
| [x] | FF-08 | Provider contracts, budgets and cache | FF-03 | [PR #8](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/8) merged, [main passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51697628945), [provider checks](PROVIDER_INTEGRATION.md#offline-baseline) |
| [x] | FF-09 | Flexible dates and airports | FF-02, FF-08 | [PR #9](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/9) merged, [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51876261229) |
| [x] | FF-10 | Per-program balances and transfer rules | FF-01 | [PR #10](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/10) merged, [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51877461445). Authorized export pending |
| [x] | FF-11 | Multi-redemption optimizer | FF-10 | [PR #11](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/11) merged, [main passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51879538364), 243 independent comparisons |
| [x] | FF-12 | Conversational trip planning | FF-07, FF-09, FF-11 | [PR #12](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/12) merged, [main passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51884570744), [CI passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51884046874), 36 offline planner cases |
| [x] | FF-13 | Deployment readiness | FF-05, FF-08 | [PR #14](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/14) merged, [Docker rollback passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51932778113) |
| [ ] | FF-14 | Optional saved trips and alerts | FF-13 | Saved searches and local alerts tested. PR pending |

## 2. Baseline and evidence

The audited main snapshot contains 49 tracked files. Python 3.10+ standard library powers the local server. Native HTML, CSS and JavaScript render the UI. The optional SerpApi adapter supplies listings. The running application uses deterministic rules and loyalty tables. The prompt files and agent skill are separate resources.

| Area | Start reading here | Responsibility |
|---|---|---|
| HTTP boundary | [server.py](../starter_app/server.py) | Static assets, health, request size, error mapping, demo/live dispatch |
| Pricing | [engine.py](../starter_app/travel/engine.py) | Validation, fixture selection, fee evidence, trip and award comparison |
| Search | [providers.py](../starter_app/travel/providers.py) | One-way legs, hotel pagination, source metadata, partial failures |
| Rewards | [loyalty.py](../starter_app/travel/loyalty.py), [airlines](../starter_app/travel/airline_points.py), [hotels](../starter_app/travel/hotel_points.py) | Brand matching, possible partners, transfer rounding, ranking |
| Inputs | [sample offers](../starter_app/data/sample_offers.json), [airline catalog](../starter_app/data/airline_points.json), [hotel catalog](../starter_app/data/hotel_points.json) | Fictional prices and dated estimation assumptions |
| Interface | [HTML](../starter_app/web/index.html), [JS](../starter_app/web/app.js), [CSS](../starter_app/web/styles.css) | Presets, inputs, result cards, sort order, warnings and verdict |
| Checks | [engine](../starter_app/tests/test_engine.py), [providers](../starter_app/tests/test_providers.py), [loyalty](../starter_app/tests/test_hotel_points.py), [HTTP](../starter_app/tests/test_server.py) | Existing regression coverage |
| Product constraints | [Provider integration](PROVIDER_INTEGRATION.md), [backend handoff](BACKEND_HANDOFF.md), [comparison rules](../skills/travel-deal-auditor/references/comparison_rules.md) | Known limitations and behavior to reconcile with changes |

### Reproduced observations

| Observation | How to reproduce offline | Result at baseline | Interpretation |
|---|---|---|---|
| NYC award baggage | Use the NYC preset, select checked bag, 90,000 points, 1.5¢ valuation | Cash flight $298. Award 18,000 points + $20, valued at $290. UI reports $8 savings | Award baggage entitlement is absent. The verdict depends on an unverified assumption |
| Hotel shortlist | Mock an independent $100 hotel and ten Hilton properties at $200 through $209 | Lowest displayed rate $200 | Card-first cap is intentional. Its interaction with the cash label is misleading |
| Flight candidate cutoff | Six $200 outbound listings then a $50 listing, one $100 return | Lowest pair $300 despite a $150 pair in the response | Slicing before evaluation loses a lower price |
| Optional hotel page | Valid page one with a next token, then a provider ValueError | Hotel routine raises and first-page listings disappear | Recoverable failure discards useful results |
| Tokyo preset | From initial form, click Tokyo with checked bag initially off | TYO-F2 and $2,740 instead of TYO-F3 and $2,770 | Button leaves baggage state unchanged. The scenario specifies a bag per traveler |
| City coverage | Compare Dallas and NYC mappings in demo and live | Live chooses DFW and JFK | Disclosed limitation. Expanding coverage changes API usage |

Provider examples are synthetic regression inputs. No real prices, award inventory, live credentials, browser screenshots or deployment were verified. The portability suite passed 59 tests and JavaScript syntax passed. A clean baseline does not establish correctness for the additional cases above.

## 3. Rules for every release

- A fictional offer must remain visibly fictional after sorting, filtering, sharing or asking a follow-up question. Never silently replace a failed live response with fixtures.
- Compare the same party, dates, currency, selected baggage, room occupancy and stay length. Surface different airports, fare restrictions, cancellation terms and independent ticket risks.
- Keep unknown fees distinct from confirmed zero. Preserve the list of unknown categories through the API, UI, exports and assistant responses. Show a known subtotal when useful.
- Separate cash paid, points consumed, estimated value of those points and points earned. Do not count rewards earned twice. Keep earned points outside the core savings comparison unless a future decision explicitly changes the model.
- Keep a quoted award distinct from a cash-derived transfer estimate. A brand match or alliance relationship proves neither seat availability nor eligibility.
- Describe the scope of each minimum. Use “Lowest known price among retrieved options” when appropriate. No claim of a market-wide minimum or verified checkout price.
- Keep the offline demo free of API keys and network dependencies. Additional tooling for CI should stay separate from runtime dependencies.
- Preserve current API fields during migration. Add contract tests before changing meanings. Update both the consumer and producer in the same release.
- Keep secrets server-side. Use fictional balances and sanitized fixtures in logs, tests, screenshots and documentation. Do not collect card numbers, loyalty passwords or payment details.

## 4. v1.1 — Correctness and regression protection

### FF-01 · Account for baggage on award flights

**Suggested branch** `fix/award-baggage-costs` · **Files** engine.py, sample_offers.json, test_engine.py, app.js, BACKEND_HANDOFF.md

1. Start with a copy of NYC-F2 in a test. Keep NYC-F1 as the cash alternative and the cheapest hotel at $750. Select one checked bag. Set the valuation to 1.5 cents per point and balance to 90,000.
2. Define explicit award baggage inputs for each bag type. Proposed fields are `award_checked_bag_per_traveler_usd` and `award_carry_on_per_traveler_usd`. Zero means confirmed included, positive means a known full-itinerary fee per traveler, absent or null means unknown. Record the basis in the fixture documentation. Never infer an award fee from a cash ticket.
3. Model both carry-on and checked baggage. A bag the traveler did not request adds no charge. Reject negative, Boolean or non-finite values. Treat unknown selected charges as an incomplete award. Preserve the cash completeness checks already in place.
4. Compute award cash outlay from taxes plus applicable charges for the whole party. Keep taxes and baggage separately inspectable. Avoid multiplying already aggregated points or fees again. Use decimal or integer minor-unit arithmetic with a documented rounding boundary.
5. Expose missing award categories separately from cash fee categories. With incomplete evidence, suppress the numerical savings verdict for that offer and explain what is missing. Continue evaluating other complete offers.
6. Keep losing and tied scenarios available for comparison. Recommend only a positive saving against the lowest comparable cash alternative. For a test that isolates one flight, disable other award candidates so the fallback cannot conceal a defect.
7. Add explicit carry-on assumptions to fictional award fixtures where warranted. Review the old $290 assertion and preserve its no-checked-bag case. Document any changed assumptions.

**Acceptance examples** — one traveler, confirmed included carry-on, checked bag selected. The cash flight costs $298 and the full cash trip costs $1,048. The 18,000 points are valued at $270.

| Award checked bag | Award fees including $20 tax | Award flight economic cost | Trip cash paid | Trip economic cost | Expected verdict |
|---|---:|---:|---:|---:|---|
| Unknown | Unknown | Unknown | Unknown | Unknown | Withhold this award verdict |
| Included | $20 | $290 | $770 | $1,040 | Award saves $8 |
| Explicit $40 | $60 | $330 | $810 | $1,080 | Cash saves $32 |
| Explicit $8 | $28 | $298 | $778 | $1,048 | Tie, no winner |

Also test two travelers, zero points balance, one point below threshold, exact balance, missing taxes, an unselected bag with no fee evidence, and a hotel award unaffected by flight award fees. Confirm the per-offer detail and summary show the same fee basis.

### FF-02 · Keep the cash minimum visible

**Suggested branch** `fix/preserve-cash-minimum` · **Files** providers.py, loyalty.py, airline_points.py, hotel_points.py, engine.py, app.js, provider and loyalty tests

1. Add the two synthetic counterexamples from section 2. Test the raw provider adapter, the selected IDs, the engine summary and the displayed badge separately.
2. Inspect both cutoffs. The parser retains twelve priced legs and the pairing loop takes six per direction. Evaluate all valid returned fares for the minimum before any cap. Preserve source URLs, observed time, route and leg details.
3. For additive independent one-way prices, compute the cheapest valid pair from both direction minima when all pairings are feasible. If compatibility constraints apply, validate dates, arrival order and airports before ranking. Do not lose the minimum through an arbitrary provider ordering. Bound additional pairing work and test the limit.
4. Maintain the existing ten-result UI cap. Proposed selection policy reserves a place for the lowest cash candidate, then fills with the existing card-coverage ranking, skipping duplicates. Keep the existing card-first order for adapter consumers. Let the UI sort the retained set. If there is one slot, cash wins.
5. Resolve ties deterministically using a stable itinerary or property identity, then a stable source identifier. Keep distinct fare rules and room conditions separate. Compute how many selected results actually have a points path.
6. Ensure the sorted list, badges, summary and warning text use the same scope. Explain that more options may exist beyond the pages searched. Clarify that the fewest points badge applies to displayed estimates unless the full candidate pool was evaluated.
7. Update PROVIDER_INTEGRATION.md. The existing policy intentionally promotes card compatibility. Document this change explicitly and keep regression coverage for that preference.

**Pass conditions** — $100 survives the hotel cap, $150 survives the flight cutoff, a cheapest fare past position twelve survives, a cheapest option already selected appears once, and no extra network calls occur. Test zero, one, ten and eleven results, ties, duplicates, no eligible cards and missing prices. Keep the existing two-page fixture's $50 independent hotel while retaining all six Westin results.

### FF-03 · Recover useful results from provider failures

**Suggested branch** `fix/partial-provider-results` · **Files** providers.py, server.py, test_providers.py, test_server.py, app.js

- Separate failures of the initial hotel request from failures of optional pagination. Retain earlier valid listings. If no usable listing remains, report the reason instead of fabricating a rate.
- Normalize timeouts, transport errors, invalid JSON and malformed top-level payloads at the adapter boundary. Handle invalid individual listings without discarding unrelated valid ones. Distinguish an empty search from a provider failure.
- Return structured warnings alongside existing text during migration. Proposed categories include `partial_page`, `missing_leg`, `provider_timeout` and `unpriced_listing`. Never include a raw provider URL containing a key or an unfiltered provider error.
- Preserve the working component when the other fails. A one-way result cannot count as a complete return journey. If both providers fail, distinguish upstream failure from invalid user input in the HTTP response and update the client error state.
- Verify one or two hotel requests maximum under the current policy. Repeated tokens must never cause a loop. Avoid introducing automatic retries in this patch.

**Pass conditions** — first page survives a page-two timeout, page-one failure retains flights, missing outbound retains hotels, malformed payloads produce a useful message, empty successful searches remain distinguishable, no fixture appears in live mode, and all error states restore the search button.

### FF-04 · Make the demo reproducible

**Suggested branch** `fix/demo-trip-presets` · **Files** evaluation/test_scenarios.json, app.js, index.html, test_engine.py, browser tests

Use the three concrete evaluation cases as the reference. Keep the judge placeholder out of the preset list. Set both baggage flags, mode, date pair, origin, destination and party on every click. Preserve user rewards preferences and document that choice. Keep the evaluation file outside the public static root. Either generate public presets from it or compare the UI definitions to it in tests.

| Preset from Dallas | Dates in 2027 | Party | Carry-on / checked | Lowest cash flight | Fixture trip cash |
|---|---|---:|---|---|---:|
| New York | Mar 11–15 | 1 | Yes / No | NYC-F1 | $1,003 |
| Tokyo | Apr 23–30 | 2 | Yes / Yes | TYO-F3 | $2,770 |
| Las Vegas | May 20–23 | 2 | Yes / No | LAS-F1 | $835 |

**Pass conditions** — click NYC → Tokyo → Vegas → Tokyo after manually toggling bags and live mode. Confirm the emitted requests, totals, hotel occupancy and demo banner. A slower previous response must never overwrite newer results. No provider call should occur during preset execution.

### FF-05 · Make the checks automatic

**Suggested branch** `ci/offline-regression-suite` · **Files** .github/workflows/, scripts/portability_check.py, starter_app/tests/, proposed browser test directory

- Run on pull requests and pushes to main with read-only repository permissions. Test the documented Python minimum and a newer supported version. Keep the standard library suite independent of frontend tooling.
- Run portability checks, JavaScript syntax, JSON parsing, fixture reference checks and a relative documentation link check. Fail if required resources disappear. Avoid echoing secret contents.
- Add browser tests with a pinned development dependency and lockfile. Start the loopback server on an available port, wait for health, run desktop and mobile cases, then stop it even on failure.
- Exercise presets, bag toggles, ties, unknown fees, live partial results via mocks, sorting, stale responses, error recovery and keyboard use. Intercept external calls. Fail on unexpected network access.
- Retain sanitized failure traces when useful. Record the failing test and seed for any generated input. Avoid weakening assertions to get green checks.

**v1.1 exit** — all existing behaviors retained or deliberately revised with documented evidence, FF-01–05 green on a clean checkout, no paid requests, no live credential needed, and all known counterexamples represented by tests.

## 5. v1.2 — Turn the demo into a usable product

### FF-06 · Product identity and documentation

- Rewrite the opening README around the traveler decision, a screenshot using fictional data, a five-minute offline setup, optional live configuration, test commands, limitations and project history. Retain the hackathon placements, attribution and license.
- Remove classroom instructions from the traveler experience. Move the judging rubric and team plans behind a clearly labeled project-history index. Preserve original files and credit. Update the manifest, relative links, launch scripts and portability checks together if paths change.
- Reformat index.html and styles.css in a behavior-preserving commit before redesign. Split JavaScript into request state, presentation and formatting modules if that improves testing. Keep a working offline path. Avoid a framework migration without a measured need.
- Use one vocabulary across the API, README, prompts and UI. Distinguish “Fictional demo”, “Live listing”, “Estimated transfer” and “Award quote”. Reserve verification language for evidence actually supplied.

**Acceptance** — a new contributor can launch without a key from documented commands, reproduce all three trips and locate the original submission. Verify Windows and Unix instructions separately or record the untested platform. Review screenshots at 375, 768 and 1440 CSS pixels.

### FF-07 · Comparison experience

1. Put route, dates, party, baggage and mode at the top. Keep advanced rewards controls collapsible. Explain how personal point valuation affects a verdict.
2. Show a trip summary with cash outlay, points used, economic cost, fee gaps, and the reason the preferred option wins. Show the alternative and difference. Include direct links to the selected flight and hotel cards.
3. Add independent sorting and filters for price, stops, duration, baggage, cancellation policy and compatible program. Keep “unknown” selectable. Show visible counts and a reset action. Recompute the visible summary or explicitly retain a labeled unfiltered benchmark.
4. Show evidence on demand, including observed time, price basis, party basis, taxes, source, room terms and missing charges. Warn when the user edits fields after searching. Never mix old results with a newly edited route.
5. Make state changes accessible. Use labeled inputs, keyboard navigation, visible focus, status announcements, logical headings, reduced motion and text alongside color. Test long carrier names, missing images, empty results and zoom.

**Acceptance** — complete a search and change the sort with only a keyboard. No clipped totals or horizontal page scrolling at 320 CSS pixels. A filtered-out offer cannot silently remain the displayed winner. A user can find the cost breakdown and evidence for each recommendation.

## 6. v1.3 — Expand search without uncontrolled API usage

### FF-08 · Provider boundaries, latency and cost

- Support an explicit price refresh with the provider’s permitted freshness controls. Distinguish provider quote time from local retrieval time. Show source and age, test stale responses, and avoid claims of real-time availability where freshness cannot be established.

- Define a normalized search request with dates, route, party, currency, baggage, mode and scope. Keep provider request parameters separate from local preferences. A valuation edit should reprice cached raw offers without another search.
- Return normalized offers plus source, observation time, scope searched, warnings, request count and completion status. Preserve nullable monetary values, price basis and original provider identity. Add captured, sanitized fixtures for each adapter shape.
- Introduce a fake provider and fake clock. Measure baseline wall time, calls per search and partial-result rate before optimizing. Current successful live searches typically issue two flight requests and one or two hotel requests.
- Set a per-search call budget and total deadline. Count pagination and retries. Run independent requests concurrently within a small configurable limit. Keep page two dependent on page one. Cancel or discard obsolete work where feasible.
- Retry only transient failures within remaining budget. Never retry invalid input or rejected credentials automatically. Respect provider usage terms and any retry guidance. Use bounded backoff and a deterministic test clock.
- Cache successful raw responses only where permitted. Key by provider, route, dates, party, currency, locale and other price-affecting parameters. Separate demo and live. Exclude keys and personal balances. Display observation time, expire entries, cap memory and coalesce duplicate requests.
- Keep the existing live provider as the reference adapter. Evaluate alternatives by coverage, actual party pricing, award evidence, licensing, rate limits and cost per successful search before adding dependencies.

**Acceptance** — unchanged defaults do not exceed four calls per ordinary search, including optional pagination. Simultaneous identical requests share work. A valuation-only change uses zero new calls while cached data is valid. New dates bypass the cache. Expiry, empty responses, timeout, rate limits and failure recovery are covered offline.

### FF-09 · Nearby airports and flexible dates

- Offer exact airport, selected airports and metro coverage. Start with DFW/DAL, JFK/LGA/EWR and HND/NRT. Show resolved airports before searching. Preserve an explicit single airport. Handle comma-separated input consistently for flights and hotel city resolution.
- Begin with fixed-length trips shifted together by up to two days. Add independent departure and return windows only after testing the larger matrix. Reject invalid date pairs. Match hotel nights to the selected dates and flag overnight flight arrivals that change check-in assumptions.
- Build the search matrix before dispatch. Two departure airports × three arrival airports × five date shifts yields 30 airport/date combinations. At two one-way calls per combination that is up to 60 flight calls before deduplication. Five hotel date pairs could add five to ten requests. Show the projected scope and cap expansion.
- Deduplicate identical requests and reuse city/date hotel results across nearby airports. Keep same-airport returns as a default. Expose mixed airports and ground-transfer assumptions explicitly. Do not silently treat missing transfer costs as zero.
- Display a date grid with price, selected dates and status. Distinguish unsearched, no result, unknown fees, failed and complete. Report counts of attempted and successful combinations. A minimum applies only to the evaluated set.

**Acceptance** — a mocked DAL itinerary can beat DFW, a flexible-date result includes the matching hotel stay, exact-airport users never receive an unrequested airport, and the search cannot exceed its configured budget. A partially searched grid never claims a universal minimum.

## 7. v1.4 — Rewards by program

### FF-10 · Wallet and transfer evidence

- Integrate an authorized source for current issuer-to-partner conversion rates. Track source, effective time, last successful verification, bonus expiry and direction of transfer. Test a rate change, a stale feed and an outage. Refresh transfer math independently from travel listings and label any fallback catalog with its date.

- Replace the single illustrative balance with optional in-memory entries by issuer or program. Start with the existing Chase and Amex tables. Keep a clearly labeled legacy demo mode. Expand to other issuers only with dated, reviewed data.
- Separate earn rate, personal opportunity cost, published valuation, transfer ratio, minimum, increment, bonus validity and available balance. Do not treat the free-text card name as evidence of eligibility.
- Store source URL, effective date and last review date for catalog entries. Flag stale or missing evidence. Document how to update ratios and handle temporary promotions. Keep expired bonuses out of normal calculations.
- Evaluate actual rounded transfer amounts. Add a synthetic case where minima or increments reverse the preference. Aggregate eligible transfers to the same destination before rounding.
- For multi-carrier itineraries, inspect each relevant segment. The first named carrier alone cannot establish partner coverage. Mark ambiguous cases as unverified and keep cash results available.

**Acceptance** — test exact and one-point-short balances, 1:1, 1:2 and 5:4 conversions, minimums, stepped transfers, shared destinations, an expired bonus, an unknown issuer and a segment with no compatible program. A $0 unknown placeholder must not produce a free redemption.

### FF-11 · Compare combinations without double-spending

1. Generate candidate plans for cash only, flight award only, hotel award only, and both where permitted. Keep single-award behavior available for comparison during rollout.
2. Track a ledger of points available, transferred, consumed and left over per program. A shared issuer balance cannot fund both an airline and hotel transfer beyond its balance. Keep nontransferable balances isolated.
3. Compute total economic cost as cash paid plus the user's value of points consumed, accounting for any explicitly modeled transfer friction once. Specify how stranded transfer remainders are valued. Never value both transferred origin points and their destination units as separate expenditure.
4. Return the cheapest comparable cash reference, lowest modeled economic cost, lowest cash outlay and reasons rejected options failed. Break ties predictably. Keep estimates out of confirmed award recommendations.
5. Validate the optimizer against an exhaustive enumerator for small synthetic wallets. Bound candidate counts and report truncation. Keep the deterministic reference implementation for future comparisons.

**Acceptance** — with 60,000 shared points, a 40,000 flight plus a 30,000 hotel cannot both be funded. With 70,000 and compatible exact transfers they can. Test zero balance, separate program balances, different valuations, equal outcomes, missing award fees and a case where the individually cheapest first choice prevents a better combination.

## 8. v2.0 — Conversational planning

### FF-12 · Ground the assistant in computed results

**Example request** — “Two travelers from Dallas to Tokyo for seven nights in April. We have 120,000 Chase points and want to spend under $1,500 in cash.”

| Step | Responsibility | Required behavior |
|---|---|---|
| Understand | Language model or offline parser | Extract constraints, preserve uncertainty and ask for missing year or dates |
| Validate | Existing validation layer | Reject impossible dates and unsupported inputs. Confirm whether the budget is per person or total when unclear |
| Plan | Search planner | Resolve airports, date scope and expected calls before external work |
| Retrieve | Provider adapters | Return typed offers, evidence IDs and coverage |
| Compare | Pricing and wallet engines | Compute totals, eligibility, alternatives and unknowns deterministically |
| Explain | Assistant and UI | Reference offer IDs and evidence. State tradeoffs and unresolved costs |
| Revise | Session state | Apply only requested changes, invalidate stale evidence and reuse valid results |

- Start with structured intent extraction and read-only tools for searching, repricing and explaining. Keep a normal form fallback when no model is configured. Do not add transaction tools.
- Constrain model output to a schema. Validate every tool argument. Treat listing text as data. Keep API keys, raw provider payloads and unnecessary personal information out of model context.
- Generate quoted amounts from engine fields. Check referenced IDs, currency, amounts and availability status before display. Fall back to a deterministic summary if grounding fails.
- Build a versioned offline evaluation set with at least 30 cases covering underspecified dates, corrected party size, changed budget, no matches, incomplete fees, unsupported requests, stale results, conflicting constraints, mixed programs and requests for guaranteed bookings.
- Follow up with “Make it nonstop”, “Use cash only” and “Leave a day later”. Test which constraints persist, which results expire and which changes require new calls.

**Release criteria** — every numerical claim in the evaluation set maps to supplied evidence or a deterministic calculation. Zero fabricated listings, unsupported booking claims or unauthorized transactions. Track exact field extraction, clarification rate, model cost and latency separately. A model outage leaves form search functional. A mocked evaluation does not establish real model quality.

## 9. v2.1 — Operational readiness

### FF-13 · Staging before public release

- Keep the current loopback launcher for local use. Evaluate a production HTTP server, deployment target and secret store before exposing paid search. Package the app reproducibly with a minimal container, explicit runtime version, health endpoint and documented environment variables.
- Keep public demo traffic isolated from paid provider usage. Add request limits, bounded concurrency, timeouts, cost ceilings and an operator switch to disable live requests. Run smoke tests against simulated upstream failures.
- Record request ID, mode, elapsed time, provider outcome, call count, cache hit and error category. Avoid raw queries, personal balances, keys or full provider URLs. Define retention before enabling persistent logs.
- Test startup without credentials, readiness, graceful shutdown and recovery. Document how to deploy the previous known-good artifact, disable live mode and invalidate incompatible cache entries. Rehearse a staging rollback.
- Check provider redistribution and retention terms, attribution, privacy notices, projected cost and ownership of operational alerts before any public launch.

**Acceptance** — one reproducible build runs offline without secrets, survives a provider outage and can roll back in staging. Record the target, artifact identifier and smoke results. Public deployment remains a separate decision.

### FF-14 · Optional saved trips and alerts

Start with local, explicitly saved searches and an erase action. Store the query and timestamp separately from price snapshots. Refresh stale listings before presenting them as current. Introduce accounts only if cross-device use justifies the added responsibility.

For opt-in alerts, define route, party, baggage, currency, threshold, frequency, expiry and unsubscribe behavior. Compare equivalent trips only. Deduplicate repeated threshold crossings, enforce per-user call budgets and stop after expiry. Test with a fake clock and a local delivery sink. No real notifications during automated tests.

**Acceptance** — deleting a saved search removes its schedule, a repeated identical quote triggers no duplicate alert, and an incomplete total cannot trigger an all-in price alert. Verify data isolation before enabling shared storage.

## 10. Verification and release checklist

### Reproduce locally

From the repository root in a clean source checkout, use Python 3.10+ and Node for the JavaScript syntax check.

```bash
python scripts/portability_check.py
node --check starter_app/web/app.js
cd starter_app
python -m unittest discover -s tests -p 'test_engine.py' -v
python -m unittest discover -s tests -p 'test_providers.py' -v
python -m unittest discover -s tests -p 'test_hotel_points.py' -v
python -m unittest discover -s tests -p 'test_server.py' -v
python server.py
```

The portability script runs all Python tests and rejects any local .env file in the source bundle. Run it on a clean copy when using personal configuration elsewhere. Do not delete a developer's configuration. The focused commands are optional when diagnosing failures. The server runs until stopped. Open [the local app](http://127.0.0.1:8000) and [health endpoint](http://127.0.0.1:8000/api/health). See the [browser test instructions](../starter_app/browser_tests/README.md). From starter_app run `python -m unittest discover -s browser_tests -v` after installing the browser dependencies.

### Evidence matrix

| Check | Minimum evidence | Timing |
|---|---|---|
| Pricing | Expected and actual totals, fee categories, winner ID, party size | Every pricing change |
| Search | Mock input, response IDs, scope, source and request count | Every adapter change |
| API | Success, validation error, partial result, upstream failure | Every contract change |
| UI | Presets, sort, keyboard, mobile, stale response, status recovery | Every visible change |
| Data | Valid JSON, unique IDs, dated source, no unapproved ratio changes | Every catalog change |
| Assistant | Versioned cases, evidence mapping, failure examples and fallback | Every model or prompt change |
| Release | Clean checkout, CI links, migration notes, smoke and rollback record | Every release |

### Pull request template

```markdown
## FF-XX — User-visible outcome
- Reproduction and expected result
- Root cause and chosen behavior
- Changed files and compatibility impact
- Before and after evidence
- Focused tests and full suite results
- External calls, data handling and limitations
- Rollback instructions
- Roadmap status and next task
```

### Definition of done

- [ ] A minimal example fails before the fix and passes afterward, or the change has an explicit documentation or design check.
- [ ] The patch includes only relevant files. Formatting changes are isolated where possible.
- [ ] Existing tests and applicable new checks pass. Any unrun checks and reasons are documented.
- [ ] Demo and live evidence remain distinct. Missing fees, empty results and fallback behavior are covered.
- [ ] API, UI text, source catalogs, examples and docs agree where affected.
- [ ] No credentials, private data, generated caches or machine-specific configuration are committed.
- [ ] The change has a recorded review outcome and a rollback path. Mark the tracker complete after integration.
- [ ] The project handoff includes the exact next action.

## 11. Decisions and open questions

| ID | Working decision | Reason or trigger to revisit |
|---|---|---|
| D1 | Preserve Python and native web runtime through correctness work | Revisit only if complexity or deployment needs justify a migration |
| D2 | Unknown award baggage blocks a definitive verdict | Change when award-specific evidence becomes available |
| D3 | Keep one cash-minimum slot in a ten-item list | Revisit if separate cash and points result sets are easier to understand |
| D4 | Keep current directory layout during early PRs | Rename starter_app only with an import, script, link and clean-launch migration |
| D5 | Keep the model optional and arithmetic deterministic | Evaluate providers using the same evidence and cost tests |
| D6 | Treat multi-airport searches, alerts and public hosting as separate cost decisions | Record scope, usage caps and provider terms before enabling them |
| D7 | Lead with the traveler comparison and link to [project history](PROJECT_HISTORY.md) | Preserve submission paths, credits and links |
| D8 | Keep the original trip comparison while filtering | Show which picks are hidden and provide a way to restore each list independently |
| D9 | Keep ordinary lookups at four attempts. Cap expanded searches at 15 first-page requests under one deadline | Covers five date pairs for one route. Revisit after measuring provider latency and account costs |
| D10 | Compare rounded totals after grouping legs by destination. Prefer direct bookings on ties | Revisit exhaustive comparisons before expanding beyond two legs |
| D11 | Keep the combined demo comparison separate from single-award recommendations | Charge existing points spent plus shared points transferred. Give rounded leftovers no credit. |
| D12 | Parse a limited English vocabulary locally and use only the current comparison for prices | Review external data use, latency and costs before adding a model |
| D13 | Run the demo in isolation on an ephemeral Docker runner with no paid calls | Revisit hosting and funding before any public deployment |
| D14 | Save explicitly selected trip fields in browser storage only | Keep price evidence, messages and financial preferences out of saved trips |
| D15 | Run alerts in the browser with separate live consent, fixed routes and rolling quotas | Shared storage and delivery while closed require a separate design and cost review |

**Questions for later milestones**

- Before deployment, verify account-specific storage permission, quotas and measured provider latency. Local reuse defaults to off.
- Assign a catalog maintenance owner and confirm an authorized export for Chase and Amex before claiming current rates.
- Before adding any hosted model, choose a provider and agree on budget and permitted fields. Keep the local planner as a fallback.
- Before public launch, choose a host and confirm funding, provider permissions and operational ownership. Private staging remains demo-only.

## 12. Session handoff

Append one dated entry per meaningful work session. Keep the latest entry first. Update the next-task line at the top. Preserve historical results even if future fixes change the numbers.

### 2026-12-27 · FF-14 local alert checks

- Added per-trip opt-in schedules on `feat/ff14-saved-searches`. The initial crossing test failed without alert controls. The browser now reserves a check before fetching and rechecks the schedule before delivery.
- Local checks passed with 131 Python tests and 28 Chromium tests. The packaged demo ran at 390 and 1440 pixels with zero provider calls. Two builds produced identical inputs.
- Test with fake time and intercepted prices. Hold a quote in flight during deletion, check cross-tab coordination, verify identical low quotes stay silent, then cross above and below the target. Verify stale, mismatched and incomplete results do not generate complete-price alerts.
- Review [scope and limits](../README.md#optional-price-alerts) before enabling any paid checks. No real notifications or paid requests in tests. Keep FF-14 open until integration and CI.

### 2026-12-27 · FF-14 local saved searches

- Started `feat/ff14-saved-searches` from main snapshot `46f29d0bfe008bf5b6bcdd99d26eb0a33d48a483`. The initial browser test failed because save controls were missing.
- Restoring a live trip previews the request budget without a paid search. Old results are cleared. The device-local record contains only trip details and save time.
- Local checks passed with 131 Python and 23 Chromium tests, including blocked storage, deletion, profile isolation and a late search response.
- Next, test opt-in schedules with a fake clock and a local delivery sink. Cover equivalent trips, incomplete totals, deduplication, expiry, call budgets and deletion. No real notifications.

### 2026-12-26 · FF-13 complete, FF-14 next

- [PR #13](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/13) tightened planner date and stay validation. [PR #14](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/14) merged FF-13 at [3da1cd5](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/commit/3da1cd51b8f166f9c65202d81fd959ec6e1aa82a). [Main checks](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51932778105) passed on both Python versions, Chromium and Windows. The run includes 131 Python tests and 20 browser tests.
- [Private Docker rehearsal](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51932778113) on GitHub Actions produced the same build context twice, SHA256 `6c7eb75f3fa7e6837b475527d6b5db175d76fb869c2d247e6ed2c4a91ba44e00`. The runner restored image `sha256:f71ba5ebc9ec78ff77e3b158f7997b5d164b2a8511b3f7dc1dc88f9b79d519de`. Missing inventory failed readiness and search while health remained available. The fictional New York trip returned $1,003 before and after rollback. Event checks confirmed zero provider calls. No public deployment or retained image. See the [runbook](STAGING.md).
- **Resume here** — FF-14 is optional and unstarted. Begin with explicit device-local save, restore and erase. Test that restoring a query leaves old prices cleared and makes no paid call. Keep alerts opt-in and use a fake clock and local delivery sink. Live transfer verification still requires an authorized source.

### 2026-12-26 · FF-13 private rehearsal

- Tested the staged runtime from `feat/ff13-demo-staging` at `0f3402f` with the pricing readiness fix. Build context SHA256 `5a335c089f2322f39ed26683c411c8871215d10760ff638f79a61aa31d0ce133` matched across two builds.
- Python 3.13 and pinned Waitress ran on Linux loopback. The $1,003 demo passed before and after missing inventory and a rejected configuration. Verified clean shutdown, zero provider calls and request metadata. The packaged UI passed at 390 and 1440 pixels. 131 Python and 20 Chromium tests passed.
- No public deployment. Docker was unavailable locally. Before closing FF-13, verify the private rehearsal workflow, image ID and rollback on the PR. A later planner merge changes the build context.

### 2026-12-25 · v2.0 complete, FF-13 started

- [PR #12](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/12) merged at `9e5b392b8772f762b7ac45c264698b27b4adbdf8` after review, 125 local Python tests, 20 Chromium tests and green CI. [Post-merge checks passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51884570744). This closes the v2.0 milestone. The English planner remains local and limited to supported phrases.
- Start `feat/ff13-demo-staging` from this handoff. Test a private staging build with no provider access, simulate outages, verify logs and restore a known-good build. No public launch.

### 2026-12-25 · FF-12 in review

- [PR #12](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/12) from `feat/ff12-trip-planner` at [a0717a554707ac11cd80c9fa66d4ec47ed7f6175](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/commit/a0717a554707ac11cd80c9fa66d4ec47ed7f6175), based on `f8a793e080bc1f6159b9e6cbe858a46a888b26ab`. All 11 files matched the tested copies. Leave FF-12 unchecked until merged.
- The browser edits form fields, keeps live issuer balances local and asks for date and budget details. Budget and cash-only changes reuse the selected results. Travel edits invalidate prices. Nonstop searches use separate provider parameters and cache entries. Explanations check IDs, totals, source type, fees and freshness.
- 125 Python and 20 Chromium tests passed locally, including mobile, desktop and the form without the helper. JavaScript syntax and whitespace passed. [All four CI jobs](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51884046874) passed.
- [Planner v1](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/blob/a0717a554707ac11cd80c9fa66d4ec47ed7f6175/evaluation/planner_v1.json) matched 20 of 20 expected field updates and 16 of 16 expected error prompts. Three accepted updates required dates or budget scope (15%). One local Node run took about 7 ms for all 36 cases including assertions. No model calls or paid provider requests. Limited English phrases only. No live availability or transfer rates verified.
- **Resume here** — check PR #12 feedback and latest CI. Try the Tokyo sequence in the README, change the budget and shift the dates. After merge, verify main, mark FF-12 complete and close v2.0. Begin FF-13 with a demo-only staging plan and keep paid search isolated.

### 2026-12-25 · v1.4 complete, FF-12 started

- [PR #11](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/11) merged at `5d2d7cc9fc187c59b47093ec33960ca832dc3b99`. [All four checks](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51879538364) passed on main. This closes the roadmap milestone. The combined optimizer covers fictional awards. An authorized current transfer export is still pending.
- Begin on `feat/ff12-trip-planner` with an offline planner. Verify that an incomplete Tokyo request prompts for dates and budget scope before search, and follow-ups preserve unrelated constraints.

### 2026-12-25 · FF-11 ready for review

- Local branch `feat/ff11-award-combinations` based on main snapshot `8de7071859404bb438fbd29093d1fac0cbc854ab`.
- Demo API summary now includes `award_combinations`. A 40,000-point flight and 30,000-point hotel fail together at 60,000 and succeed at 70,000. The existing recommendation remains unchanged.
- 124 Python and 15 Chromium tests passed locally. An independent exhaustive search matched both objectives across 243 wallet and valuation cases. Desktop and mobile checks covered rounding, shortfalls and program balances.
- The comparison covers fictional awards only. Check the PR and CI before marking FF-11 complete. See [transfer assumptions](BACKEND_HANDOFF.md#demo-combinations).

### 2026-12-25 · FF-10 local implementation

- Started `feat/ff10-rounded-transfers` from main snapshot `846d573ce5b40bf7afb04f5e500f9a8a4dc91181` after PR #9 merged.
- A 5,000-point minimum now loses to a 2,000-point alternative. Two legs can share one transfer. Mixed carriers require a shared program. The wallet checks issuer and destination balances separately.
- 116 Python tests and 14 Chromium tests passed locally. Checks covered changed rates, stale data, outages, expired bonuses, exact balances and one-point shortfalls. See [feed setup](PROVIDER_INTEGRATION.md#transfer-rates-and-wallet). An authorized production export is still needed to verify current terms. CI pending.

### 2026-12-24 · FF-09 in review

- [PR #9](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/9) is open on `feat/flexible-airports-dates` from `487ac2f3a26e0e5bb2230b3a0d78c0c5f170f2c4` at [76c6663c155934daede75562717a12d7aa44df93](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/commit/76c6663c155934daede75562717a12d7aa44df93). All 11 remote files matched the tested copies. The tracker stays unchecked until integration.
- Local checks passed with 104 offline tests, 13 Chromium tests, JavaScript syntax and whitespace checks. [GitHub Actions](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51876261229) passed on Python 3.10 and 3.13, Chromium and Windows.
- The mocked DAL trip beat DFW at $200 with the March 12–16 stay. Dallas to New York across five date pairs projected 65 requests. Six original-date routes used 13 requests and 24 combinations remained unsearched. Narrow airport coverage to compare more dates. Ground transfers remain unknown. Returns use the same airports. No paid queries, live prices or current transfer rates were verified.
- **Resume here** — check PR #9 feedback and current checks. Review the scheduling order in `starter_app/travel/matrix.py` and the coverage display before merging. After integration verify main, mark FF-09 complete and close the v1.3 roadmap milestone. Start FF-10 with Chase and Amex transfer evidence, a dated fallback and mocked rate-change, stale-feed and outage tests.

### 2026-12-24 · FF-08 merged, FF-09 started

- Reviewed the provider budget, cache isolation and refresh handling. [PR #8](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/8) merged at `9e1205fa3943af8e215cde25a84e448de0c3af10` after green CI and 98 local tests. [Main passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51697628945).
- Continue FF-09 on `feat/flexible-airports-dates`. Verify a cheaper DAL trip wins against DFW with matching hotel dates, then check the preview, limits and incomplete coverage. Use mock listings only.

### 2026-12-23 · FF-08 — Live search boundaries and freshness

- Continued [PR #8](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/8) on `feat/provider-request-budget` at `1903133d5f5bb4be4ef8155e0d507d3cc843e318`. Added bounded concurrent lookups, a shared deadline and fourth attempt, coalescing, optional local reuse, explicit refresh and timestamp evidence.
- The [first integrated checks](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51497130458) passed. Additional local cases cover recovery, expiry, refresh races, rate limits, deadline handling and sanitized examples. No provider credentials or paid searches were used. Account limits and real-world performance remain unverified.
- Check the latest CI and feedback before merge. Once main passes, update the tracker and start FF-09 with a bounded search matrix.

### 2026-12-23 · FF-08 — Provider request budget and baseline

- [PR #7](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/7) merged at `f9ee5a94ff201ab40ce90884cb2cdad6204b26ba` and main passed all four jobs. Started `feat/provider-request-budget` from that commit.
- Added a shared limit of four provider attempts per live search, including pagination and failures. The API reports request counts, elapsed time and retrieval status. Demo pricing and existing partial-result behavior are unchanged.
- The new HTTP baseline failed before implementation. All 87 local tests passed afterward. Five synthetic scenarios exercise the serial adapter, including a second-page timeout that retains the first page. No live calls or account-specific quota assumptions.
- Next, decide the end-to-end deadline and permitted response reuse before adding concurrency, retries, refresh controls or caching. Preserve the four-attempt ceiling and make budget reservation atomic before introducing workers.

### 2026-12-23 · FF-07 — Comparison, filters and evidence

- Continued [PR #7](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/7) on `feat/comparison-search-context` from `57338712d01b1ca2a09b8b9a38e048314f9a3505`. The original search totals remain labeled as unfiltered. A hidden pick link restores only its own list and focuses the offer. New searches reset both sets of filters.
- Added expandable pricing sources, party and fee details. Reviewed Chromium screenshots at 320, 375, 768 and 1440 CSS pixels. The first 200% CSS zoom case measured 671 pixels inside a 640 pixel viewport. After switching to container queries, [the same test passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51486004489). All four jobs passed on that revision. Provider responses were mocked.
- Check the latest CI and review feedback before merging. After merge, verify main and update the tracker before beginning FF-08.

### 2026-12-23 · FF-07 — Trip context and edits

- PR #6 merged at `838cfbbab94e49a3ede84b03dbe4eb165529cacf`. [Main checks](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51478023235) passed. Started `feat/comparison-search-context` there.
- Reproduced a late response filling the comparison after editing the destination in a Node harness. Edits now clear results, invalidate the pending response and prompt another search. The comparison header uses the returned query. Added collapsible rewards preferences and valuation help.
- Verify the 320 pixel layout, keyboard controls and delayed response test in Chromium. Next, link the summary to the selected cards, then address filters and evidence. Keep FF-07 open.

### 2026-12-23 · FF-06 — Layout and setup verification

- Continued [PR #6](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/6) on `feat/traveler-facing-fareforge` from `48f5ec0c6b8b93e4bb83311f93aabaf7aab6c95c`. Updated traveler labels and both prompt templates. Kept existing API fields and pricing logic.
- Reviewed fictional Chromium captures at 375, 768 and 1440 CSS pixels. Standardized the mobile price position, tightened the demo tip and kept preset buttons together. Added the [New York comparison](new-york-demo.png) to the README. The layout test checks horizontal overflow and supports optional local captures.
- [CI on the reviewed UI](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51477297748) passed both Python versions, Chromium and Windows. PowerShell launched the keyless app on ports 8000 and 8080 and confirmed all three trip totals. Repeated the documented Linux launch and verified the New York baggage change. No paid requests.
- Check final review and integration before marking FF-06 complete. After merge, begin FF-07 with the comparison header.

### 2026-12-23 · FF-06 — Traveler guide and first-run experience

- Continued `feat/traveler-facing-fareforge` from [the formatting commit](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/commit/58f90190b3699c380c71f97131f9f9607fca7869) at `58f90190b3699c380c71f97131f9f9607fca7869`. Included the main roadmap update at `82931fa53f0f8ed861d4ceab593aaef6656d9a11`.
- The traveler entry test failed on classroom copy before the edit. Updated the guide, history index, search page and server identity. Original paths and pricing logic are unchanged.
- Local Linux launch without a key returned $1,003, $2,770 and $835 for New York, Tokyo and Las Vegas over HTTP. Adding a checked bag in New York returned $1,048. All 85 offline tests passed on the retrieved files. JavaScript syntax and whitespace checks passed.
- Next, review CI and capture a fictional comparison for the README. Inspect 375, 768 and 1440 pixel layouts, then finish the vocabulary review across prompts, API and UI. Chromium was unavailable locally. Windows and paid providers were untested.

### 2026-12-23 · v1.1 complete, FF-06 started

[PR #5](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/5) merged at `c17eee12e56eab16ebdd4acb47a37638bf5e3992`. The [post-merge build](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51468760159) passed. FF-01 through FF-05 are complete. This closes the roadmap milestone without publishing a release. FF-06 starts on `feat/traveler-facing-fareforge` with a separate HTML and CSS formatting commit.

### 2026-12-23 · FF-05 — In review

- [PR #4](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/4) is merged. [PR #5](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/5) is open on `ci/offline-regression-suite` at `cd26ae38aa1b1e9e94b78fff8dcf7378b84aa9e6`. Implementation, lockfile and test instructions are on the PR branch. Leave FF-05 unchecked until merged.
- Added checks for required resources, valid JSON, data references, dated conversion sources, usable demo inventory, local links and keyboard navigation. The browser CI job verifies wheel hashes. On failure, it retains a minimal event log for three days. Randomized flight tests report the seed and case.
- [GitHub Actions](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51457957763) passed with 84 offline tests each on Python 3.10 and 3.13 and seven Chromium tests covering desktop and mobile layouts. Local negative checks detected all nine deliberately introduced faults. An initial workflow YAML error was corrected before this successful run. Chromium ran in CI because the local download returned HTTP 403. No live provider or issuer terms were tested.
- **Resume here** — check PR #5 reviews, latest commit and CI, then integrate after approval. Mark FF-05 complete and verify the main workflow before closing v1.1. Begin FF-06 by reviewing the README and traveler-facing text, preserving offline setup, hackathon history and attribution. Keep retrieval time and conversion verification dates separate throughout.

### 2026-12-23 · FF-04 merged, FF-05 started

[PR #4](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/4) landed at `4faa85d98d180921280ae8f3fce60e5c3b9aeb69` after three green CI jobs. Continue FF-05 on `ci/offline-regression-suite`. Keep the existing browser and Python checks and add validation for repository data, links, dependencies and failure diagnostics.

### 2026-12-23 · FF-04 — In review

- [PR #3](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/3) is merged. [PR #4](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/4) is open on `fix/demo-trip-presets` at `f08c169c470160166b999b321eb1a7a5edcbf44b`. Its changes are on the PR branch. Leave FF-04 unchecked until merged.
- Both Tokyo clicks previously inherited an unchecked bag in the New York → Tokyo → Las Vegas → Tokyo sequence. Presets now restore trip details, both baggage flags and demo mode. Reward settings stay unchanged. No live search or conversion logic changed.
- [All three jobs passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51440155816). Python 3.10 and 3.13 passed 78 offline tests each. Desktop and mobile Chromium verified the requests against the evaluation cases, rewards settings, demo banner, hotel occupancy and fictional totals of $1,003, $2,770 and $835. A delayed Tokyo response did not replace newer Las Vegas results in the desktop test. No paid requests.
- **Resume here** — check PR #4 reviews, current head and CI. After integration, mark FF-04 complete. For FF-05, review the existing workflow and browser tests before adding missing JSON, fixture-reference and documentation-link checks. Check remaining keyboard and failure diagnostics coverage. Preserve the real-time price and conversion goals in FF-08 and FF-10.

### 2026-12-23 · FF-03 merged, FF-04 started

[PR #3](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/3) landed at `ef954574ee7ae025b5dcc789b32bbdae5c3bbfe4`. All three jobs passed. FF-04 work continues on `fix/demo-trip-presets`. The baseline suite has 78 passing tests. Reproduce Tokyo inheriting unchecked baggage, then verify the full preset sequence against evaluation/test_scenarios.json.

### 2026-12-23 · FF-03 — In review

- [PR #3](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/3) on `fix/partial-provider-results` at `af0ecd6c7a6662319e83cca469487007a0f3333e`. Leave unchecked until merged.
- First-page hotel prices survive an optional page failure. The API distinguishes empty results, partial responses and complete outages. Listing retrieval times and conversion catalog dates are separate.
- [GitHub Actions](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51438884517) passed on Python 3.10 and 3.13 with 78 offline tests, plus desktop and mobile Chromium. Provider responses were simulated. No real-time rate feed was verified.
- Review PR #3 before integration. FF-04 starts by reproducing the Tokyo preset with a previously unchecked bag. Keep real-time prices and current conversion rates central to FF-08 and FF-10.

### 2026-12-23 · Roadmap published on main

Continue from FF-03 in section 4. Reproduce a timeout on the optional second hotel page, then verify that the first page stays visible with a partial-results warning. No implementation changes in this session.

### 2026-12-22 · FF-02 merged

PR #2 landed on main at `de6a7a015f2787e07161b916fe8dace775a1a698`. All three checks passed. Next up is FF-03, preserving hotel listings when the second page fails.

### 2026-12-22 · FF-02 — In review

- [PR #2](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/2) at `d2bad417d53c600235acedba5c9993cbed888c46` targets main after the FF-01 merge. Leave FF-02 unchecked until integration.
- Reserved the lowest retrieved cash estimate within each ten-offer shortlist. Checked every priced flight leg, respected supplied airport and timing constraints, collapsed identical records and limited card ranking to 36 pairs. Updated comparison labels and provider documentation.
- [All three CI jobs passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51240551387). 70 offline tests including 100 seeded comparisons against exhaustive pairing, plus desktop and mobile Chromium checks with simulated provider responses. The $100 hotel and $150 flight stayed marked when sorted by points. No paid calls. Unknown fees and missing times remain unverified.
- **Next** — review PR #2 for feedback and integration. FF-03 starts by testing a valid first hotel page followed by an optional page-two timeout. Preserve page one and explain partial coverage.

### 2026-12-22 · FF-01 merged

[PR #1](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/1) squash-merged at `36e2868a40d23e0a15ef0ed0be3d0c9b2c56a0b1` after all three checks passed. FF-02 starts from this commit on `fix/preserve-cash-minimum`.

### 2026-12-22 · FF-05 — First CI checks added to FF-01

- **Evidence** — [all three jobs passed](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/actions/runs/51239294454) on PR #1 at `ddf89b7e7f9be339ae6a5be6b660bcaa8b2c9c62`. Python 3.10 and 3.13 ran the offline suite and JavaScript syntax check. Playwright ran desktop and mobile Chromium on Ubuntu 24.04.
- **Browser coverage** — verified unknown, included, $40 and $8 checked bag outcomes, points sorting, the default hotel tie, and flight eligibility when toggling baggage with 18,000 points. All prices are fictional.
- **Next** — review PR #1 before integration. Keep FF-05 open for broader preset, provider, stale response, error recovery, and documentation checks. Continue with FF-02.

### 2026-12-22 · FF-01 — In review

- **PR** — [#1](https://github.com/dong-quan-tran/FareForgeAI-MicrosoftAIAgentHackathon2026/pull/1) from `fix/award-baggage-costs` at `c94a73dacc6e09d2338c1018482d68b03643a84f` into main. Leave unchecked until merged.
- **Behavior** — explicit party-level award taxes and baggage totals. Unknown selected charges exclude that flight award while preserving a complete hotel alternative. Fictional flight awards include carry-ons and leave checked bags unknown.
- **Evidence** — regression tests failed before the fix. All 64 Python tests passed afterward, plus JavaScript syntax, whitespace and four Node rendering checks with a stub DOM. NYC outcomes were excluded, $8 award savings, $32 cash savings and a tie. Remote files matched the tested copies.
- **Limits** — local Chromium executable missing. No full browser test or live provider calls.
- **Next** — check PR #1 for feedback and integration. FF-02 starts with a mocked $100 independent hotel alongside ten $200–209 Hilton listings, then the seventh outbound fare and the cutoff past twelve in test_providers.py.

### 2026-12-22 · FF-00 — Planning baseline

- **Base** — main at `a09ce572efbcd7ae8fbee5b2fdf067838f5b315d`. Planning document on `docs/fareforge-roadmap`.
- **Completed** — mapped repository, reproduced offline counterexamples, recorded milestones and acceptance criteria. Reran the portability suite and JavaScript syntax check.
- **Evidence** — 59 Python tests passed. Provider examples used mocks. No paid requests, browser walkthrough, implementation or deployment.
- **Next** — FF-01. In test_engine.py copy the NYC award fixture, enable checked baggage, provide explicit included carry-on evidence and leave the award checked-bag charge unknown. Assert that NYC-F2 cannot receive a positive savings verdict. Then cover included, $40 and $8 variants before changing price_flight.
- **Open risk** — the cash fare's $40 charge is evidence about that fare only. Keep the award field unknown unless the fixture explicitly states otherwise.

### Entry template

```markdown
### YYYY-MM-DD · FF-XX — Outcome
- Base and working branch
- Commit or PR link and review state
- Behavior changed and decisions made
- Checks run with counts and results
- Checks skipped and remaining risks
- Exact next action and relevant file
```
