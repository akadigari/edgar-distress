# EDGAR distress-filing differ — pre-registered test

Registered 2026-09-01 BEFORE analysis. All results reported; thresholds fixed.

## Hypothesis

NT 10-K/NT 10-Q late-filing notices and 8-Ks with Item 4.02 (non-reliance on
prior financials) or Item 1.03 (bankruptcy) carry multi-week negative drift
(Bartov & Konchitchki 2017: ≈ −2.9% around NT filings plus continued drift),
persisting because institutions cannot scale into small-cap shorts.

## Events

- All NT 10-K and NT 10-Q filings, and all 8-K filings whose items include
  4.02 or 1.03, filed 2019-01-01 .. 2025-12-31 (in-sample) via the EDGAR
  full-text search API (efts.sec.gov) and/or daily indexes.
- **2026 YTD is a pre-registered HOLDOUT** — computed once, after the
  in-sample verdict is written.
- CIK → ticker via SEC company_tickers.json; keep only tickers with Nasdaq
  API price data covering the event window. Drop events within 30 days of a
  prior event for the same ticker+form family (overlap control,
  pre-registered here to avoid the double-count ambiguity the npm audit
  flagged).
- If eligible events exceed 500: random sample of 500, fixed seed 42.

## Test

Abnormal return vs IWM: y1 = close[0] → close[+5] (immediate),
y2 = close[+5] → close[+60] (drift), event day 0 = first trading day on/after
the filing date. Report by form type (NT vs 4.02 vs 1.03), by dollar-volume
tercile (small should be strongest), and by year. Portfolio realism note: the
paper bot is long-only, so the tradeable expression is AVOID/score, or
long-puts conceptually — report the raw drift and state this honestly.

## Deployment gate (pre-committed)

The signal graduates to a bot rule (an avoid-list or short-proxy sleeve) ONLY
if: pooled mean(y1+y2 combined window close[0]→close[+60]) ≤ −3% with |t| ≥ 2
AND negative in ≥ 5 of the 7 in-sample years AND the 2026 holdout is negative.
Otherwise archive.

## Known limitations

- Price returns only; no borrow/liquidity modeling — stated, and the smallest
  names are the least tradeable (report terciles for exactly this reason).
- Filing date ≠ market-hours timestamp; day-0 convention may straddle the
  reaction — window choices above are fixed regardless.
- EDGAR FTS item filtering has post-2024 form-rename quirks; the build must
  verify item extraction against a handful of raw filings.
