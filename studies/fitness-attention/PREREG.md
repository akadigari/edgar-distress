# Fitness-economy attention signal — pre-registered backtest design

Registered 2026-08-31, BEFORE any backtest was run. All variants below get
reported regardless of outcome. No new variants or thresholds may be added
after results are seen (Challet & Bel Hadj Ayed keyword-selection-bias lesson).

## Data (in ./data/)

- `views_<T>.csv` — daily Wikipedia pageviews (agent=user), summed across the
  ticker's brand articles (canonical + historical redirect titles), 2016-01-01
  to 2026-08-30. Fetched from Wikimedia REST pageviews API.
- `prices_<T>.csv` — daily closes from the Nasdaq API, split-adjusted (verified
  vs DECK 6:1 on 2024-07-15), NOT dividend-adjusted (price returns only — note
  this in results; the live bot's own benchmark is also price-based).
- Universe (fixed ex-ante): ONON LULU NKE DECK GRMN PLNT PTON (core),
  BIRK AS LTH (borderline — report with and without). SPY = benchmark.

## Execution model (mirrors the live bot)

- Weekly decision cadence: on the FIRST trading day of each week, compute
  signals using pageviews **through the prior Thursday** (2-day completeness
  lag — Wikimedia's latest 1-2 days are partial) and prices through the prior
  Friday. Trade at the decision day's CLOSE (the bot trades at close).
- Long-only. Equal position size = 10% of current portfolio value at entry.
  Max 4 concurrent signal positions. Skip a buy if cash would drop below 20%
  of portfolio value. Start capital $10,000.
- Costs: $0 (paper-bot convention); ALSO report a 10bp-per-side sensitivity.
- A name with fewer than 200 days of pageview history is ineligible that week.

## Variants (all pre-registered)

- **V1 spike z-score** (Da-Engelberg-Gao shape):
  z = (mean_views_7d − mean_views_90d_ending_8d_ago) / std_views_90d.
  Enter if 1.0 ≤ z ≤ 4.0 (upper bound = bad-news veto). Exit when z < 0
  or after 20 trading days, whichever first.
- **V2 slow trend ratio**: R = mean_views_28d / mean_views_182d.
  Enter when R ≥ 1.15 on two consecutive weekly observations.
  Exit when R < 1.05.
- **V3 YoY deseasonalized trend**: G = mean_views_28d / mean_views_28d_same_
  window_1yr_ago − 1. Enter when G ≥ 0.25; exit when G < 0.05.
  (Handles the January fitness-resolution spike by construction.)
- **V4 guarded slow trend**: V2 + spike veto (skip entry if max 1-day views in
  last 7d > 5× the 90d median daily views) + January guard (no NEW entries
  with decision dates in January; existing holds unaffected).
- Tie-break when more candidates than slots: highest signal value first.

## Benchmarks

- SPY buy-and-hold (price return), $10,000 at backtest start.
- Equal-weight fitness basket buy-and-hold, monthly rebalanced, names enter
  when listed/eligible. Report core-7 and all-10 versions.

## Evaluation

- Full period 2016-08-01 → 2026-08-28, and subperiods: 2016–2019, 2020–2021,
  2022–2023, 2024–2026-08.
- Metrics: total return, CAGR, annualized vol, Sharpe (rf=0), max drawdown,
  exposure (avg % invested), #trades, hit rate, avg win/loss per trade,
  annual turnover.
- Robustness (after audit): thresholds ±20%, +1 week signal lag, drop-one-
  ticker, per-name P&L attribution, core-7 vs all-10.

## Known limitations (state in report)

- Survivorship/selection bias: universe picked in 2026 with knowledge of which
  brands stayed listed and relevant (no SKX/FL, which delisted 2025; ONON/DECK
  chosen partly because running boomed). Backtest overstates expectancy.
- Price returns only (no dividends) — hurts GRMN/NKE/SPY comparisons slightly.
- Wikipedia attention is one proxy for consumer demand; regime-dependent.
- Long-only capture of an anomaly whose published alpha is mostly short-leg.
