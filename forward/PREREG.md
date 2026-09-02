# EDGAR distress forward ledger (lane B) - pre-registration

Registered 2026-09-02, BEFORE the first daily run. Everything below is fixed.
The commit hash of the commit that adds this file is stamped on every ledger
row the daily job writes; a row whose stamp does not match this file's
registering commit is not part of the study.

## What this is, and what it is not

- This is a RESEARCH DIRECTORY plus a DETERMINISTIC CRON. It is not a
  strategy sleeve. Nothing here touches strategy.md, portfolio.json,
  watchlist.md, or memory/*, and nothing here ever will.
- NO REAL ORDERS, EVER. Every position below is simulated bookkeeping on
  public delayed quotes. The paper bot does not short and does not trade
  options; this lane does not change that. The lane lives only under
  research/2026-09-03-edgar-distress-forward/ plus exactly one GitHub
  workflow file that runs the daily job.
- Marks are at BID/ASK, never mid. Simulated puts are bought at the ask
  and marked and exited at the bid. Simulated stock is marked at close.
- Nothing this lane produces is advice or a recommendation. A passing
  result produces a NEW PREREG proposal to the owner. It never produces a
  trade.

## Why a forward ledger

v1 (research/2026-09-01-edgar-distress) and v2
(research/2026-09-02-edgar-distress-v2) both failed the drift gate on
backfilled data. v2's post-mortem identified the estimand as the problem:
the historical sample is dominated by names that could not have been
traded in the first place (no options, sub-$3 prices, thin volume, or
delisted names whose prices no free source still serves), and the
survivors are a biased slice of what remains. The only clean way to
measure the tradeable subset is to record it forward, at the time it
happens, with the tradeability decided by live data on day 0 and never
revised. That is what this ledger does.

## Daily job (weekdays, after 22:40 UTC)

Run order is fixed. Each step writes what it saw; a step that fails writes
an error record and the run continues to the marks step.

1. EVENT QUERY. EFTS full-text search for the PRIOR BUSINESS DAY's filings
   of forms NT 10-K, NT 10-Q, and 8-K (including 8-K/A) carrying Item 4.02
   or Item 1.03. Same collector conventions as v2's collect_events.py:
   0.17s request spacing, declared email User-Agent, cache-quirk defense.
   Filing date is the EDGAR accepted date; day 0 is the first trading day
   on or after the filing date on which the stock actually traded.
2. CIK TO TICKER. Live https://www.sec.gov/files/company_tickers.json
   first, then the v2 time-aware map at
   research/2026-09-02-edgar-distress-v2/mapping.json.gz, with the
   identity-conflict guard from v2 (map_events.py / driftstudy.py guard B):
   if the live file maps the resolved ticker to a DIFFERENT CIK than the
   filer, the event is logged as ticker_identity_conflict and not priced.
   Unmapped CIKs are logged as unmapped. Both are logged-only.
3. TRADEABILITY GATE. All three must hold, evaluated once, on day 0:
   a. Prior-30-trading-day median dollar volume (close x volume, Yahoo v8
      chart API, bare "Mozilla/5.0" UA, 2-3s pacing, query2 fallback)
      >= $5,000,000.
   b. Day-0 close >= $3.00.
   c. Cboe delayed quotes
      (https://cdn.cboe.com/api/global/delayed_quotes/options/<TICKER>.json)
      return at least one PUT with 45 to 120 calendar days to expiry and
      bid > 0.
   An event that fails any part is written to the ledger with the failing
   reason(s) as a LOGGED-ONLY row. It still gets the stock marks and exit
   (so the untradeable population is described), but it never counts
   toward N, the success metric, or the kill criteria.
4. ENTRY RECORD (gate-passing events only). Written on day 0's run:
   - close[0] of the stock and close[0] of IWM;
   - the selected put: the ATM-or-first-OTM strike (highest strike <=
     close[0]) at the nearest expiry that is >= 60 TRADING days out, with
     its OCC symbol, bid, ask, implied vol, and open interest as served by
     Cboe on day 0;
   - simulated $1,000-notional SHORT of the stock at close[0]
     (shares = 1000 / close[0], fractional, held as a number);
   - simulated $1,000-notional SHORT of the stock at open[+1], recorded by
     the next run once open[+1] exists (the anchor-robustness leg);
   - simulated LONG of ONE put contract BOUGHT AT THE ASK, plus $0.65
     commission on entry (and $0.65 again on exit).
   If the nearest expiry >= 60 trading days out has no put with bid > 0 at
   the selected strike, the event passes the gate (step 3c) but is tagged
   put_unavailable_at_entry; it counts toward N for the stock metric and
   is excluded from the put P&L metric, and the count of such events is
   reported next to the put P&L.
5. DAILY MARKS. Every run, for every open row: stock close, IWM close,
   and the put BID from Cboe (Cboe unavailable or contract missing is
   written as a mark error, carried forward, and counted).
6. EXIT. At +60 trading days from day 0, at that day's close for the
   stock and IWM and at the put BID for the option, less $0.65
   commission. If the stock delists before +60:
   - PRIMARY: last observed close is carried flat to +60 (biases toward
     zero, against the hypothesis). The put is marked at its last Cboe
     bid, carried flat.
   - SECONDARY (reported, never gates): a one-time -55% is imputed at the
     last observed close (Shumway-style), put treated as PRIMARY.
7. TIERS. Every gate-passing row is tagged with both dollar-volume tiers
   it clears: tier_5m (>= $5M) and tier_20m (>= $20M). The success metric
   and kill criteria read the $5M tier; the $20M tier is reported
   alongside.

Abnormal return for a row is the stock's close[0] to close[+60] simple
return minus IWM's simple return over the same two closes. The short leg's
P&L is the negative of the stock's raw return on $1,000, with no borrow
cost modeled (stated limitation, see below).

## Success metric (pre-committed)

Evaluated ONCE, at the earlier of (i) N = 40 gate-passing events at the
>= $5M tier whose +60 trading-day windows have fully elapsed, or
(ii) 2027-03-02. All of the following must hold at the >= $5M tier:

1. Mean abnormal close[0] to close[+60] <= -8%, with plain t <= -2 AND
   ticker-clustered t <= -2 (one cluster per ticker).
2. Aggregate simulated put P&L (bought at ask, sold at bid, $0.65 per
   side) > 0, AND >= 55% of put-priced events have positive P&L.
3. The open[+1] anchor is within 3 percentage points of the close[0]
   anchor on the mean abnormal return (robustness to the entry print).

Passing all three produces a NEW PREREG proposal to the owner, describing
what a paper-only next step would look like. It does not produce a trade,
a sleeve, a watchlist entry, or a change to any bot file. Failing any one
of the three archives the lane with all results reported.

## Kill criteria (any one archives the lane)

a. Mean abnormal return at the >= $5M tier > -5% when N reaches 40.
b. Aggregate simulated put P&L <= 0 when N reaches 40.
c. Fewer than 6 gate-passing events per calendar month for two
   consecutive full calendar months (the tradeable population is too
   thin to ever reach a usable N).
d. Hard stop 2027-03-02 regardless of N.
e. Any change after the first event row is written to a threshold, a
   filter, a form list, a strike or expiry rule, a commission, or a mark
   source VOIDS THE LEDGER. Fixes to a crashed run that do not alter what
   is measured are allowed and must be committed with a message that
   starts with "forward-ledger: infra fix" and a note of which run(s)
   were affected. Anything else means a fresh directory and a fresh
   pre-registration.

## Fixed constants (repeated in one place so the daily job can assert them)

| constant | value |
|---|---|
| forms | NT 10-K, NT 10-Q, 8-K and 8-K/A with Item 4.02 or 1.03 |
| run window | weekdays, after 22:40 UTC, prior business day's filings |
| dollar-volume lookback | 30 trading days, median of close x volume |
| tier thresholds | $5,000,000 (gating), $20,000,000 (tag) |
| minimum day-0 close | $3.00 |
| gate put window | 45 to 120 calendar DTE, bid > 0 |
| entry put | highest strike <= close[0], nearest expiry >= 60 trading days out |
| put fill | buy at ask, mark and sell at bid, never mid |
| commission | $0.65 per contract per side |
| stock notional | $1,000 short at close[0]; $1,000 short at open[+1] |
| benchmark | IWM close |
| holding period | 60 trading days from day 0 |
| delisting | PRIMARY last close carried flat; SECONDARY -55% imputed |
| N for evaluation | 40 gate-passing at >= $5M with elapsed windows |
| hard stop | 2027-03-02 |
| min flow | 6 gate-passing events per month, two-month check |

## Data sources (all keyless, all public)

- EDGAR EFTS full-text search (event discovery) and company_tickers.json
  (live mapping), declared email UA.
- v2 mapping.json.gz (historical CIK to ticker, read-only from this lane).
- Yahoo v8 chart API for stock and IWM prices and volume (bare
  "Mozilla/5.0" UA, 2-3s pacing, query1 then query2).
- Cboe delayed quotes JSON for option bid, ask, IV, and OI (verified
  reachable 2026-09-02).
- Python 3 standard library only in every script.

## Ledger format

One append-only JSONL file per row type under this directory (events,
entries, marks, exits), each row stamped with: run timestamp (UTC),
prereg_commit (the hash of the commit that adds this file), the source
that served each number, and the raw response hashes for the day-0
quotes. Rows are never edited; corrections are new rows that reference the
row they supersede, with a reason. A results.md is regenerated by the job
from the JSONL files and is the only derived file.

## Known limitations (stated up front)

- Delayed quotes: Cboe data is 15-minute delayed and the run happens after
  the close, so "day-0 ask" is the last delayed print of the session, not
  a fillable price. The bid/ask convention is chosen to lean against the
  hypothesis.
- No borrow cost or hard-to-borrow availability is modeled on the short
  leg; distressed small caps are often expensive or impossible to borrow.
  This is why the put leg exists and why the put P&L is a separate
  requirement.
- One contract per event is a size convention, not a portfolio; results
  are per-event statistics, not a track record.
- N = 40 is small. The -8% and t <= -2 thresholds were chosen before any
  row exists and will not be relaxed; a near miss is a miss.
- Flow is unknown: the v2 attrition table suggests most filers will fail
  the gate, which is exactly what kill criterion (c) is for.
- Nothing in this document, the ledger, or its results is advice.
