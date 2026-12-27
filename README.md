# FareForge AI

Should you pay cash or use points for your next trip? FareForge compares flights and hotel stays for your whole party, including selected bags and known fees. It shows how much cash you would still pay with an award and what the points you spend are worth to you.

![Fictional New York demo showing $1,003 cash or $328 plus 45,000 points](docs/new-york-demo.png)

In this fictional New York example, using points saves $675 in cash. At 1.5 cents each, the 45,000 points you would spend are also worth $675. The two options tie.

## Try a trip offline in five minutes

Start in the repository root with Python 3.10 or newer. The demo uses the standard library and fictional offers. You can run it without an account, network connection or API key.

**macOS or Linux**

```sh
cd starter_app
python3 server.py
```

**Windows PowerShell**

```powershell
cd starter_app
py -3 server.py
```

Open [FareForge](http://127.0.0.1:8000). If port 8000 is busy, run `PORT=8080 python3 server.py` on macOS or Linux. In PowerShell, set `$env:PORT = "8080"` before starting the server. Then open [port 8080](http://127.0.0.1:8080). Press Ctrl+C in the terminal to stop.

Choose **New York** below the search form. Scroll to **Your cash-versus-points comparison** and find **Pay cash**. Select a checked bag and click **Search and compare**. The total rises by $45, from $1,003 to $1,048. Choose New York again to reset the bags.

Each trip button runs a fictional demo from Dallas and keeps your rewards settings. These are the expected cash totals in USD for the entire party.

| Trip | Travelers | Checked bags | Flight and hotel |
| --- | ---: | --- | ---: |
| New York | 1 | None | $1,003 |
| Tokyo | 2 | One each | $2,770 |
| Las Vegas | 2 | None | $835 |

## Plan a trip in your own words

Open **Plan a trip in your own words**, enter a message and select **Update trip**. Try these messages in order.

1. “Two travelers from Dallas to Tokyo for seven nights in April under $1500.”
2. “April 23, 2027”
3. “Per person”
4. “Make it nonstop”

Review the form, then choose **Search and compare**. Ask “Explain these results” to see the selected offer IDs and costs. “Use cash only” changes the comparison. “$2000 total” checks the same cash estimate against a new budget. “Leave a day later” shifts both dates and clears old results. The fictional demo has limited dates.

The helper recognizes a limited set of English phrases locally. It can miss details, so check the form. Use three-letter codes or the supported city names and enter date pairs as `2027-03-11 to 2027-03-15`. The regular form works independently. No model key, bookings or transfers are involved.

Messages, cash budgets and live wallet entries stay in the page. For example, “50000 Chase points and 30000 Amex points” sets two separate live wallet balances. The demo still uses fictional balances. Live listing searches can incur provider charges. Budget checks cover the selected cash estimate only. Unknown fees can change the final cost.

## Save a search on this device

Choose **Save this search** below the form. FareForge stores the route, dates, party size, bags, nonstop preference, search mode, flexible search options and save time in this browser profile. Anyone using the same profile can see them. Saving identical details updates the timestamp. Listed prices, planner budgets, messages, card details and balances are excluded.

Select a trip and choose **Restore** to refill the form. This clears earlier results and planner preferences while keeping current rewards settings. Restoring a live trip previews the request limit without calling a travel provider. Review the form and choose **Search and compare** for results. **Erase** deletes the selected entry. Clearing site data also removes saved trips. Saving alone never starts an alert.

### Optional price alerts

Select a saved trip with one route and exact dates. Open **Price alerts**, enter a USD target for the whole party, choose a frequency and expiry, then select **Enable price alert**. Test with the fictional New York demo and a target of $1,003. Demo prices are synthetic.

- Checks start immediately and then run every 6, 12 or 24 hours while FareForge is open. A suspended tab may delay a check. Reopening runs at most one overdue check per trip. Notices appear in the checking tab only. There is no email, push service or account.
- Alerts stop after 1, 7 or 30 days or at midnight UTC on departure day, whichever comes first. **Cancel alert** keeps the trip. **Erase** removes the trip and schedule. To change a target, cancel and enable a new alert. Requests already sent may still cost money.
- Live checks require separate paid consent. Each asks for fresh prices after a single-route preview. The rolling 24-hour allowance per site and browser profile is four live checks (up to 16 provider requests) and 24 demo checks. Failed checks use a slot. The limit coordinates tabs using Web Locks. It is not an account-wide spending cap. Clearing site data resets it. Manual searches are separate.
- The first matching price at or below the target triggers a notice. Another requires a comparable price above the target first. Failed, partial, stale or mismatched results never rearm an alert. Complete totals require confirmed fee data. Live listings often lack that data. Choose the separate **known subtotal** option to watch only known costs. Extra charges may apply.
- The browser stores the schedule, target, check status and threshold state with the trip. The quota uses separate timestamps without trip identifiers. Actual quotes and the latest ten notices remain in page memory. Alerts require browser storage and Web Locks on localhost or HTTPS.

## Explore the offers

Choose **Filter flights** and set **Total stops** to **One stop** in the New York demo. Only one flight remains. The **Unfiltered comparison** keeps the original total so you can compare other offers against it. Follow the hidden NYC-F1 link to reset the flight filters and jump to that fare. Your hotel filters stay in place.

Open **Price breakdown and source** on an offer to see what the price covers. The maximum price filter uses known costs. Choose **Complete** under **Required costs** to exclude listings with missing charges. Selecting a rewards program narrows the list to offers with a matching scenario or estimate. Verify transfer eligibility with the program.

Editing trip or rewards inputs clears the comparison. Run the search again to use the new details.

## Read the comparison

The single-award example uses the shared balance for one part of the trip. Add the remaining cash to the value of the points spent to compare it with paying cash. At 1.5 cents per point, spending 20,000 points adds $300 to the economic cost. Change **Personal point valuation** and run the search again to see how your decision changes.

Open **Demo award combinations** under Rewards preferences to add fictional flight and hotel balances. Each program spends its own points first. Both draw from the same shared balance for shortfalls. Transfers default to 1 to 1. Select **Use 1,000-point transfer steps** to explore rounding. The comparison charges the full value of shared points sent, with no credit for leftovers.

In the New York demo, try 46,000 shared points, zero program balances, transfer steps and a valuation of 1.5¢. The hotel award alone costs $673 including the value of points. Both awards require just $95 in cash but cost $785 including points. Open **Point balances** to check each transfer.

- **Fictional demo** offers illustrate the math. You cannot book them.
- A **live listing** may omit required fees. An unknown fee could change which option costs less.
- An **estimated transfer** uses published ratios and estimated point values. Check current terms before moving points. Live results include a tab-only wallet and a separate [rate refresh](docs/PROVIDER_INTEGRATION.md#transfer-rates-and-wallet). Without an authorized export, rates use dated catalogs.
- An **award quote** requires the program to confirm inventory, points and fees for your dates. FareForge does not fetch those quotes, transfer points or take payments.

## Optional live search

Read the [provider guide](docs/PROVIDER_INTEGRATION.md) first. SerpApi requests can use quota and incur charges. Copy [the example](starter_app/.env.example) to `starter_app/.env`, set your authorized `SERPAPI_KEY` and restart the server. Keep that file private. Select **Live listing**, enter your trip and click **Search and compare**.

For a flexible trip, enter a list such as `DFW, DAL` or include nearby airports for Dallas, New York or Tokyo. Move both dates together by up to two days. Review the resolved airports, planned departures and request limit before searching. The grid compares known costs only for trips with both flights and a stay. Check overnight arrivals and budget separately for ground transfers.

**Refresh prices** bypasses saved results. Ordinary searches allow up to four provider requests. Expanded searches allow up to 15 and use only the first hotel page. The listing age reflects retrieval and provider processing times. The underlying quote time is unknown.

Local reuse for ordinary searches is off by default. If your provider agreement allows it, set `FAREFORGE_CACHE_SECONDS=120` in `starter_app/.env` and restart. Change your point valuation and choose **Search and compare** again. An eligible cache hit shows zero requests. Open **Price breakdown and source** to see the updated estimate after rewards. Changing dates or using an expired entry requires a new lookup.

FareForge combines two one-way flight searches and retrieves hotel listings. Verify the itinerary, room conditions, cancellation rules and total at checkout.

## Run the checks

From a clean repository root without a local `.env`, run `python3 scripts/portability_check.py` or `py -3 scripts/portability_check.py` on Windows. With local configuration present, run `python3 -m unittest discover -s tests -v` from `starter_app`. See [Chromium tests](starter_app/browser_tests/README.md) for browser setup.

## Private staging

See the [demo build and rollback guide](docs/STAGING.md). The staging image cannot make paid searches. The local launcher still supports live listings. Set `FAREFORGE_DISABLE_LIVE=1` and restart to disable them.

## Project history

FareForge won **1st place in the Travel Agent track** and **3rd place overall** at the Microsoft AI Agent Hackathon 2026. See the [original submission materials and team credits](docs/PROJECT_HISTORY.md), [roadmap](docs/FAREFORGE_ROADMAP.md) and [MIT license](LICENSE).
