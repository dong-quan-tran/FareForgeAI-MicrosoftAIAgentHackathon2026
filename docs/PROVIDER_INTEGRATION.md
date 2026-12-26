# Connecting flight and hotel listings

## Set up the optional provider

The demo makes no network calls. To use live listings, copy [the example configuration](../starter_app/.env.example) to `starter_app/.env`, set an authorized `SERPAPI_KEY` and restart the local server. Run one account per server process and restart after changing credentials. Keep the file private.

| Setting | Default | Effect |
| --- | --- | --- |
| `FAREFORGE_WORKERS` | 3 | One to four provider workers shared by the server |
| `FAREFORGE_DEADLINE` | 20 | Seconds to wait for the whole lookup, above zero and at most 60 |
| `FAREFORGE_CACHE_SECONDS` | 0 | Local reuse off. Set 1–300 seconds only if your provider agreement permits it |

These are application limits. Check your plan for account throughput, remaining searches and costs. The app cannot measure your billing balance. Use **Search and compare** for an ordinary search. **Refresh prices** sends `refresh: true` and requests `no_cache=true` for every leg and hotel page. This can consume quota even for unchanged inputs. See the provider's [flight](https://serpapi.com/google-flights-api) and [hotel](https://serpapi.com/google-hotels-api) cache controls and [terms](https://serpapi.com/legal).

## Flexible trips

Use `POST /api/plan` with the live search body to preview without a key or provider calls. The server recomputes the plan on `POST /api/search`. Supply up to three comma-separated airport codes per side. A single code stays exact. City aliases default to their primary airport. Set `origin_metro` and/or `destination_metro` to true to include nearby airports in Dallas, New York or Tokyo. Returns reverse the same airports. Mixed-airport returns are unsupported and ground transfer costs remain unknown.

Set `flex_days` to 0, 1 or 2. Both dates move together. Original dates come first, then −1, +1, −2, +2 within the window. Within each shift the planner follows origin then destination order. It schedules whole combinations within 15 distinct requests and the shared deadline. Two Dallas airports × three New York airports × five date pairs would take 65 first-page requests. The plan admits six original-date routes for 13 calls. Narrow the airports to compare more dates.

Expanded searches use the shared worker pool with no retries, pagination, cross-search sharing or local retention. Identical hotel requests within the search reuse one response, including failures. The grid reports attempted and priced combinations, missing fees, failures, empty and unsearched rows. The selected row minimizes known flight and stay costs among priced rows. If none qualify, show available components without assigning a trip price. Hotel check-in follows the shifted departure day, with a warning for a different arrival day.

## Ordinary search budget

Two independent one-way flights and the first hotel page can run concurrently. A single spare request is available for either a dependent hotel page or one retry. HTTP 502, 503 and 504 are eligible after a 250 ms delay if time and budget remain. With a Retry-After header the adapter leaves the retry to a later search. It does not automatically replay timeouts, malformed input, credential errors or [rate limits](https://serpapi.com/api-status-and-error-codes). The four-attempt limit is per lookup, including failures.

The deadline includes waiting for a worker. The server cancels queued jobs, discards late listings and keeps timely results from the other component. A running socket operation can finish later. Editing the form invalidates the browser response but cannot reverse charges already incurred.

### Reuse and repricing

Concurrent identical lookups share work even when local retention is off. Refresh bypasses an ordinary lookup and can join another refresh. An older response cannot overwrite a refreshed entry. The key covers provider, live mode and all listing parameters including airport pair, hotel destination, dates, party, currency and locale. Bags and rewards are local pricing inputs. API keys, balances, valuations and card names stay outside cached data and keys.

Local reuse stores up to 32 sets of normalized, unpriced listings in process memory. Each serialized entry is at most 256 KiB. Entries expire from the start of the original search and are evicted on access or by least recent use. Empty, incomplete and warning-bearing retrievals are skipped. Missing mandatory charges still appear as unknown when the provider supplied listings successfully. Each response recalculates costs using the current preferences. After expiry an ordinary search can use quota again.

### API and timing

`POST /api/search` supports USD. Expanded results add a `matrix` with a zero-based selected row index. Live responses include `provider_search` with the provider, actual scope, request counts by type, limit, elapsed milliseconds, status, cache state and age in seconds. A hit or shared caller reports zero additional calls. The age measures time since the reused lookup started. Flight availability for a group is unconfirmed because the adapter requests one adult and multiplies the fare.

`observed_utc` is local retrieval time. The flight pair uses the later retrieval and retains both leg timestamps. `provider_processed_utc` comes from provider search metadata if available. `quote_utc` remains null because an airline or hotel quote time is unavailable. The browser flags the oldest known listing timestamp as stale after five minutes, an application display threshold independent of local expiry. Missing processing time does not establish freshness. Issuer rates have their own catalog dates.

### Offline baseline

Run `python -m unittest discover -s tests -k provider_search_baseline -v` from `starter_app`. The original serial adapter stopped after the first failed flight leg, so its outage case used two attempts (250 ms). The current test uses a single worker with both flight legs scheduled. Each mock response advances a fake clock by 125 ms. The times below are synthetic, with no network activity.

| Scenario | Flight calls | Hotel calls | Elapsed | Status |
| --- | ---: | ---: | ---: | --- |
| Ordinary search | 2 | 1 | 375 ms | complete |
| Second hotel page | 2 | 2 | 500 ms | complete |
| Second page timeout | 2 | 2 | 500 ms | partial |
| Successful empty responses | 2 | 1 | 375 ms | empty |
| First flight leg and first hotel page fail | 2 | 1 | 375 ms | failed |

One of five deliberately constructed cases returned partial results. This measures fixture coverage only. A successful lookup can still lack a flight or hotel. Check the individual lists and warnings for missing inventory and `summary.price_complete` for missing charges.

The [sanitized adapter fixtures](../starter_app/tests/fixtures/serpapi.json) retain selected fields from public documentation examples. The tests use simulated listings for failures and pagination. They make no paid requests. To test expiry, refresh races and the worker limit, run `python -m unittest discover -s tests -p test_search.py -v`.

## Partial results and freshness

The search endpoint retains the existing text warnings. Each entry in `warning_details` includes `component`, `code` and a safe display `message`. A `partial_page` entry also includes the underlying `cause`, such as `provider_timeout`.

| Outcome | HTTP status | Behavior |
|---|---|---|
| Empty successful search or missing leg | 200 | Explain the missing inventory. Never construct a round trip from a single leg. |
| Second hotel page fails | 200 | Keep first-page prices, links and retrieval times. Mark partial coverage even if that page had no priced listings. |
| One provider fails | 200 | Keep the other provider's listings and set `partial_results` to true. |
| Both providers fail | 502 | Return `upstream_failure` with sanitized reasons. Clear previous results. |
| Invalid search input | 400 | Correct the inputs before searching again. |

`partial_results` describes retrieval issues. The separate `summary.price_complete` describes fee evidence. A successful empty response can have both flags false. Provider messages, request URLs and credentials must stay out of errors.

`observed_utc` records when FareForge retrieved a hotel page or completed the flight pair lookup. Upstream prices may have been cached. The `rates_checked_on` field on points estimates is the catalog review date, independent of listing retrieval time. Issuer transfer ratios, published point valuations and user preferences have different sources. A fresh flight search does not refresh issuer terms or verify award availability.

## Service references (verify terms and current docs yourself)
- [SerpApi Google Flights API](https://serpapi.com/google-flights-api): engine `google_flights`, parameters include `departure_id`, `arrival_id`, `outbound_date`, `return_date`, `type`, `adults`.
- [SerpApi Google Hotels API](https://serpapi.com/google-hotels-api): engine `google_hotels`, fields include `q`, `check_in_date`, `check_out_date`, `adults`, `properties` and `total_rate`.
- [Agent Skills open specification](https://agentskills.io/specification).

SerpApi is a third-party service, not Google's official public flight-booking API. Availability, usage plans, quota and costs can change. Check coverage, whole-party pricing, award evidence, permitted reuse, throughput and cost per successful trip before adding another adapter.

## Build a stronger integration
1. Create a separate provider adapter for each permitted data source. Follow API terms.
2. Map results to a consistent data schema. Record currency, collection time UTC, all-in vs partial price, and precise inventory identity.
3. Confirm whether `price` is **per person** or for the whole party. Never multiply a party-total by travelers.
4. For round trips, use an actual round-trip offer/selected-leg pricing flow if your provider supports it; otherwise explicitly show separate-ticket status and risks.
5. Do not assume bags are free if fee fields are missing. Represent `unknown`, request user input, or exclude from verified comparison.
6. Hotels: confirm same room type, check-in/out, taxes, mandatory resort fees, occupancy and cancellation terms.
7. Verify the actual booking link and same-session checkout price before claiming savings.
8. Keep evidence: provider, search URL or booking URL, observed price, UTC timestamp, screenshots if allowed.

## Credit card logic
The default UI lets users manually enter points per dollar and their own cents-per-point valuation. It does **not** know live terms for Chase, Amex, Bilt, Citi, Capital One, or hotel/airline partners. For issuer-specific recommendations, students need sourced, date-stamped product terms and a separately validated rewards-eligibility engine. Do not recommend churning or a new card as if approval or bonus eligibility were guaranteed.

### Flight and hotel shortlist + points sort (live mode)
- **Shortlist.** Keep up to ten offers per category. Reserve a place for the lowest known cash estimate from the retrieved listings. Fill remaining places by estimated card coverage, then price. If the minimum is already selected, it uses no extra slot. The adapter retains card-first order and the engine sorts by cash. A single slot always goes to a cash minimum.
- **Scope.** Collapse identical provider records and keep distinct fare or room conditions. The cash comparison covers only retrieved options for this search. Fees can be unknown. Points badges cover the displayed estimates only. More pages, routes or bookable combinations could change the result.
- **Hotels:** the chain comes from brand words in the hotel name (Courtyard → Marriott, Hampton Inn → Hilton…). Marriott: both cards; Hyatt, IHG, Wyndham: Chase; Hilton, Choice: Amex. When page one has fewer than ten qualifying priced listings, a continuation token, time and budget must all be available for page two.
- **Flights:** consider every priced leg in both response groups. Exclude explicit airport or departure-date conflicts. Where timestamps are supplied, a return must depart after arrival at the destination. Missing times remain unverified. Process arrivals from latest to earliest, retaining the six cheapest eligible returns at each step. Rank outbound options by their cheapest eligible total and keep six, giving at most 36 pairs without extra API calls. A leg requires a common program across every segment. A missing or unsupported carrier leaves coverage unverified and preserves cash results. A leg can be paid through the airline's own program **or an alliance partner** that can book it, e.g. American → British Airways / Iberia / Qatar Avios (both cards), United → Aeroplan, KrisFlyer, ANA, LifeMiles, Delta → Flying Blue, Virgin Atlantic. A card must reach a program on both legs. Spirit, Frontier and similar airlines have no option.
- **Points estimate:** cash (pre-tax for hotels when SerpApi gives it) ÷ The Points Guy's November 2026 value for the program, converted with each card's transfer ratio and rounded up to the transfer increment. Each card minimizes the total after grouping legs by destination, applying minimums and rounding up to whole increments. Partner award charts are **not** modeled, and because the method is cash ÷ value, programs valued higher (e.g. LifeMiles 1.65¢) look cheaper. Treat every figure as a rough estimate.
- **Sort by points:** fewest card points first, whichever card needs fewer; offers with no points figure go last. Demo mode sorts on the fictional award prices.
- Shared estimator: `travel/loyalty.py`; data: `data/hotel_points.json`, `data/airline_points.json` (sources and dates included). Chase → Hyatt is stored as 1:1 (Sapphire Reserve); it is 4:3 on Sapphire Preferred and Ink Business Preferred.

### Transfer rates and wallet

Live results offer optional issuer and destination balances for displayed estimates. Entries stay in page memory until cleared or reloaded. Each offer compares the full issuer transfer and full destination requirement separately. The wallet does not combine balances or reserve points across offers. The legacy balance only applies to fictional demo awards. A typed card name cannot establish eligibility.

**Refresh transfer rates** sends displayed leg carriers and prices, stay names and price bases, and traveler count to `POST /api/transfers`. It skips travel providers. Each search or refresh reads one snapshot. Without a feed the dated catalogs remain estimates. A catalog older than 30 days is marked stale. Unknown effective dates remain unknown.

To use an authorized export, set `FAREFORGE_RATE_FILE` to an absolute JSON file path outside the web root and repository. The operator must confirm permission, check issuer and product restrictions, and publish the file atomically. FareForge does not obtain permission, poll an issuer or verify the export independently. Never include secrets or personal data. This synthetic format example is for testing only.

```json
[{
  "issuer": "amex_mr", "program": "hilton",
  "points": 1, "program_points": 2, "minimum": 1000, "increment": 1000,
  "source_url": "https://example.org/terms",
  "effective_at": "2026-11-01T00:00:00Z", "verified_at": "2026-11-02T12:00:00Z",
  "bonus": {
    "starts_at": "2026-11-02T00:00:00Z", "expires_at": "2026-11-03T00:00:00Z",
    "program_points": 3
  }
}]
```

Use one record per existing issuer and destination ID. Only configured routes are eligible. Record the normal issuer input in `points`, destination output in `program_points`, and minimum and step in issuer points. The optional bonus replaces the output for the same input during the half-open interval from start through just before expiry. Use timezone-aware timestamps and an HTTPS evidence link. Update verification time only after a successful check. A missing, invalid, future or more than 24-hour-old verification falls back to the catalog. Review dated catalog sources separately, update partner terms and review dates together, and keep temporary bonuses out of base ratios. Run the transfer tests after each change.

## Debugging
- `Live mode requires SERPAPI_KEY`: create your untracked `.env`, enter authorized key.
- `Provider HTTP error`: check quota, plan, and current docs.
- Empty flight or hotel list: search did not return parsable priced offers; don't silently replace with demo offers.
- Live price does not match a browser: search result / currency / timing / missing-fee differences are common. Display uncertainty and verify checkout.

## Privacy and security
Never paste real credit card numbers, passwords, airline login cookies or API keys into a prompt or commit. Don't scrape authenticated pages without authorization. The demo card wallet contains illustrative rate inputs, **not financial credentials**.
