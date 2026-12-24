# Connecting Real Flight and Hotel Data

## What the starter provides
`starter_app/travel/providers.py` is an **optional** SerpApi-based search adapter. The student's own authorized API key goes in local `starter_app/.env`:

```
SERPAPI_KEY=YOUR_PRIVATE_API_KEY_HERE
```

Then run `python server.py` and select **Live** in the browser. A normal search requests two one-way flight listings and one hotel page. It can request one additional hotel page. There are no automatic retries.

**Important:** Combining two one-way search prices is **not** the same as verifying an actual round-trip fare. This adapter does not retrieve carrier-specific checkout offers, bag fees, real hotel mandatory-fee details, or reward award inventory. The returned combination is a teaching scaffold, **not a production-quality bargain finder**.

## Per-search provider budget

A live search shares a four-attempt limit across both flight legs and hotel pages. FareForge counts each adapter request before sending it, including failed attempts. The limit is local to one search. It does not track account quota, billing or other simultaneous searches.

For live searches, `POST /api/search` returns a `provider_search` object on HTTP 200 and on a provider outage (502). It contains `provider`, `request_limit`, `request_count`, `flight_requests`, `hotel_requests`, `elapsed_ms` and `status`. Elapsed time covers the provider lookup and listing normalization, excluding the subsequent trip comparison. It does not measure the age of a quote. Demo and invalid requests omit this object.

### Offline baseline

Run `python -m unittest discover -s tests -k provider_search_baseline -v` from `starter_app`. Each mock response advances a fake clock by 125 ms. The times below are synthetic, with no network activity.

| Scenario | Flight calls | Hotel calls | Elapsed | Status |
| --- | ---: | ---: | ---: | --- |
| Ordinary search | 2 | 1 | 375 ms | complete |
| Second hotel page | 2 | 2 | 500 ms | complete |
| Second page timeout | 2 | 2 | 500 ms | partial |
| Successful empty responses | 2 | 1 | 375 ms | empty |
| First flight leg and first hotel page fail | 1 | 1 | 250 ms | failed |

One of five deliberately constructed cases returned partial results. This measures fixture coverage only. A successful lookup can still lack a flight or hotel. Check the individual lists and warnings for missing inventory and `summary.price_complete` for missing charges.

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

SerpApi is a third-party service, not Google's official public flight-booking API. Availability, usage plans, quota and costs can change. Ask organizers for pre-provisioned authorized credentials if real searches are a requirement.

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
- **Hotels:** the chain comes from brand words in the hotel name (Courtyard → Marriott, Hampton Inn → Hilton…). Marriott: both cards; Hyatt, IHG, Wyndham: Chase; Hilton, Choice: Amex. If page 1 has fewer than 10 qualifying priced listings before deduplication, one more SerpApi page is requested (one extra API credit).
- **Flights:** consider every priced leg in both response groups. Exclude explicit airport or departure-date conflicts. Where timestamps are supplied, a return must depart after arrival at the destination. Missing times remain unverified. Process arrivals from latest to earliest, retaining the six cheapest eligible returns at each step. Rank outbound options by their cheapest eligible total and keep six, giving at most 36 pairs without extra API calls. Each leg uses the first airline on it. A leg can be paid through the airline's own program **or an alliance partner** that can book it, e.g. American → British Airways / Iberia / Qatar Avios (both cards), United → Aeroplan, KrisFlyer, ANA, LifeMiles, Delta → Flying Blue, Virgin Atlantic. A card must reach a program on both legs. Spirit, Frontier and similar airlines have no option.
- **Points estimate:** cash (pre-tax for hotels when SerpApi gives it) ÷ The Points Guy's November 2026 value for the program, converted with each card's transfer ratio and rounded up to the transfer increment. Each card uses whichever reachable program needs the fewest of its points. Partner award charts are **not** modeled, and because the method is cash ÷ value, programs valued higher (e.g. LifeMiles 1.65¢) look cheaper. Treat every figure as a rough estimate.
- **Sort by points:** fewest card points first, whichever card needs fewer; offers with no points figure go last. Demo mode sorts on the fictional award prices.
- Shared estimator: `travel/loyalty.py`; data: `data/hotel_points.json`, `data/airline_points.json` (sources and dates included). Chase → Hyatt is stored as 1:1 (Sapphire Reserve); it is 4:3 on Sapphire Preferred and Ink Business Preferred.

## Debugging
- `Live mode requires SERPAPI_KEY`: create your untracked `.env`, enter authorized key.
- `Provider HTTP error`: check quota, plan, and current docs.
- Empty flight or hotel list: search did not return parsable priced offers; don't silently replace with demo offers.
- Live price does not match a browser: search result / currency / timing / missing-fee differences are common. Display uncertainty and verify checkout.

## Privacy and security
Never paste real credit card numbers, passwords, airline login cookies or API keys into a prompt or commit. Don't scrape authenticated pages without authorization. The demo card wallet contains illustrative rate inputs, **not financial credentials**.
