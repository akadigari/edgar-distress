# EDGAR distress-filing differ v2 — pre-registered test

Registered 2026-09-01 BEFORE analysis. Thresholds fixed; all results reported.
Successor to research/2026-09-01-edgar-distress (v1), which was archived at the
gate with evidence pointing negative and two quantified UPWARD survivorship
biases. v2 exists to fix exactly those two data defects. The hypothesis, event
definitions, windows, benchmark, and gate thresholds are IDENTICAL to v1 for
comparability — only the data pipeline changes.

## What v2 fixes (and nothing else)

1. **Historical CIK→ticker mapping.** v1 used today's company_tickers.json,
   erasing 91% of Item-1.03 filers, 55% of 4.02, 56% of NT. v2 builds a
   time-aware mapping from, in priority order:
   a. Wayback Machine captures of https://www.sec.gov/files/company_tickers.json
      (union across roughly-quarterly captures 2019-2026; per CIK→ticker link
      record first-seen and last-seen capture dates);
   b. the event filing's own inline-XBRL cover page (dei:TradingSymbol,
      dei:SecurityExchangeName) for event CIKs still unmapped — mandatory on
      8-K/10-K/10-Q covers since mid-2019 (NT forms lack iXBRL; for NT events
      use the filer's nearest other iXBRL filing within ±1 year);
   c. current company_tickers.json (as in v1).
   A mapping is valid for an event only if its source window is consistent
   with the filing date (a Wayback link counts if the filing date falls
   within [first_seen − 180d, last_seen + 180d]). Report mapping coverage by
   form type vs v1's numbers.
2. **Delisting-aware prices.** Price chain per ticker: Nasdaq API → Yahoo v8
   chart API (query1/query2, browser UA, paced, cached) → missing. For an
   event whose price series ENDS inside the [0, +60td] window (the delisting
   tail v1 dropped):
   - PRIMARY (gates the study): "observed-terminal" — the return is measured
     to the last observed close, carried flat to +60 (this biases TOWARD
     ZERO, i.e. against the hypothesis — conservative).
   - SECONDARY (reported, not gated): "imputed" — if delisting evidence
     exists within the window (Form 25, Form 15, or an Item-1.03 filing, via
     the filer's submissions JSON), append a one-time −55% return at the
     last observed close (Shumway-style performance-delisting correction).
   An event with NO price data at all from either source is still dropped,
   but now counted per form type with delisting evidence noted — the
   remaining attrition must be reported next to every headline number.

## Unchanged from v1 (verbatim)

- Events: NT 10-K, NT 10-Q, 8-K Items 4.02/1.03, filed 2019-01-01..2025-12-31
  (reuse v1's collected raw event lists where intact; re-collect otherwise).
  30-day same-ticker+form-family overlap filter.
- Order (as fixed by the v1 audit): mapping → price-eligibility → overlap
  filter → sample. Sample cap raised to 800 (seed 42, random.Random(42),
  chronologically sorted input) — larger N is the point of better data.
- Windows: day 0 = first trading day on/after filing; y1 = close[0]→close[+5],
  y2 = close[+5]→close[+60], gate metric close[0]→close[+60]; abnormal vs IWM.
  close[-1] anchoring reported as sensitivity (v1 audit convention).
- Reporting: pooled, by form type, by dollar-volume tercile, by year; plain t
  primary with ticker-clustered t reported.

## Gate (identical thresholds to v1, pre-committed)

Graduates ONLY if, on the PRIMARY (observed-terminal) treatment:
pooled mean close[0]→close[+60] abnormal ≤ −3% with |t| ≥ 2 AND negative mean
in ≥ 5 of 7 in-sample years AND the 2026 confirmation set is negative.
HONESTY NOTE: 2026 was already seen in v1 (−23.9% under v1's biased pipeline),
so it is a CONFIRMATION set here, not a pristine holdout — stated as such.

## Deployment shape if the gate passes (pre-committed)

The paper bot is long-only, so:
1. GUARD RULE: if a ticker held by either sleeve files NT/4.02/1.03, sell at
   the next verified close and journal the filing.
2. DISTRESS LOG: weekly journal section listing new distress filings among
   mapped small-caps with their 60-trading-day follow-up returns — a live
   out-of-sample track record, no capital.
No short exposure, no options, regardless of results.

## Known limitations

- Wayback capture cadence leaves mapping windows approximate (the ±180d
  tolerance is a judgment call, fixed here before analysis).
- Yahoo/Nasdaq still lack some OTC/delisted history; residual attrition is
  reported, not hidden — and remains an UPWARD bias on the primary treatment.
- The −55% imputation is a literature convention, not measured; it never
  gates.
- 2026 is a seen confirmation set (stated above).
