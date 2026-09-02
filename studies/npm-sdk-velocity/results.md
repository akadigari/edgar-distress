# npm SDK download velocity → earnings signal: results

Pre-registered design: `PREREG.md` (registered 2026-09-01, before analysis).
All numbers in `results.json` (per-event rows included). Code: `eventstudy.py`.
Data repair + QA log: `qa_journal.json`, section "Data repair" below.

## Headline: deployment gate — **FAIL**

| Gate condition (pre-committed) | Result | Pass? |
|---|---|---|
| Pooled y1 Spearman IC ≥ 0.15 | **0.067** (n=190) | **NO** |
| Per-ticker y1 IC > 0 for ≥ 4 of 6 full-history tickers | 4/6 (TWLO, ESTC, NET, SNOW) | YES |
| y1 tercile spread > 0 in both halves | +1.45% (2019-22), +5.42% (2023-26) | YES |
| **Gate** | | **FAIL → archive as research, keep logging monthly** |

## Event study (primary)

190 events, 7 tickers, 2019-01-01..2026-08-31. x = ACCEL 5 trading days
pre-announcement (data lagged 3 calendar days); y1 = close[-2td..+5td] return;
y2 = close[+5td..+65td] drift.

| | Pooled IC | n |
|---|---|---|
| y1 (announcement window) | **+0.067** | 190 |
| y2 (drift window) | +0.045 | 186 |

Per-ticker Spearman IC:

| Ticker | y1 IC (n) | y2 IC (n) |
|---|---|---|
| DDOG | −0.146 (28) | −0.024 (27) |
| MDB | −0.002 (31) | −0.110 (31) |
| TWLO | +0.166 (35) | +0.092 (34) |
| ESTC | +0.026 (30) | −0.062 (30) |
| NET | +0.038 (28) | +0.007 (27) |
| SNOW | +0.039 (23) | +0.396 (23) |
| FSLY (partial history) | +0.421 (15) | −0.182 (14) |

Tercile spreads (top-ACCEL third minus bottom third, mean return):

| | y1 spread | y2 spread |
|---|---|---|
| Full sample | **+2.28%** | −2.04% |
| 2019-2022 (n=84) | +1.45% | −1.20% |
| 2023-2026 (n=106) | +5.42% | +1.26% |

Split-half pooled y1 IC: −0.017 (2019-22) vs +0.126 (2023-26) — whatever
signal exists is concentrated in the second half, which is also the period
easiest to have overfit the universe selection to (survivorship caveat in
PREREG applies).

## Control (AMZN / aws-sdk) — expected ≈ 0, came out **larger than treatment**

| | y1 | y2 |
|---|---|---|
| Pooled Spearman IC (n=31/30) | **+0.199** | +0.139 |
| Tercile y1 spread | +1.94% | — |

The diversified mega-cap control, where SDK velocity should predict nothing,
shows a *higher* y1 IC than the treatment universe. With n=31 this is noisy,
but it fails the sanity check directionally: it suggests the small positive
pooled IC is at least partly a generic beta/market-regime artifact (download
acceleration and tech returns co-moving), not an SDK-revenue channel.

## Continuous overlay (secondary)

Weekly, long top-2 ACCEL among YoYg>0 at 10% each (max 20% gross, rest cash),
399 weeks 2019-01..2026-08:

| Portfolio | Total ret | Ann ret | Ann vol | Sharpe |
|---|---|---|---|---|
| Overlay (20% gross) | +73.6% | 7.4% | 12.3% | 0.64 |
| Overlay per unit exposure | +416% | 23.9% | 61.5% | 0.64 |
| Equal-weight universe basket (100%) | +669% | 30.4% | 54.6% | **0.76** |
| SPY (100%) | +202% | 15.5% | 18.4% | **0.88** |

Exposure-matched, the overlay's Sharpe (0.64) is *below* both the passive
universe basket (0.76) and SPY (0.88). The selection rule subtracted
risk-adjusted value versus simply holding the basket.

## Honest read

- The primary pre-committed number missed by a wide margin (0.067 vs 0.15).
- The pieces that passed (4/6 tickers positive, tercile spread both halves)
  are weak versions of the claim: three of the four "positive" tickers are
  +0.03-0.04, i.e. indistinguishable from zero at n≈25-30.
- The control being stronger than the treatment undermines the mechanism
  story even for the weak positive pooled IC.
- The overlay adds no risk-adjusted value over its own benchmarks.
- Per PREREG: **archive as research, keep logging monthly.** Do not promote
  to a paper-bot sleeve.

## Data repair and QA (journal: qa_journal.json)

- **AMZN control repaired**: 429-failed windows re-fetched with 4-9s backoff
  and merged additively (aws-sdk: 2015-16 window + 2019-06..2023-11 three
  windows; @aws-sdk/client-s3: 2015-17 pre-existence windows, 2020-12..2023-11,
  2025-05..2026-08). All 11 windows succeeded — control series is now complete
  20150110..20260830, no missing days. Control ran on full range.
- **ESTC also repaired** (found in QA): the `elasticsearch` legacy package's
  two 2015-2017 windows had 429'd, leaving the merged series spuriously zero
  before 2017-12-18. Re-fetched and merged; PREREG's "sum both packages"
  instruction now actually holds for the full range.
- **npm stats-pipeline outage artifacts**: registry-wide single-day exact-zero
  cliffs found on 2020-06-22, 2022-07-22, 2023-11-03, 2026-07-12, 2026-08-14
  (all series) plus scattered 2026-05/06/07/08 dates and ticker-specific
  early-history single-day zeros (NET 108, SNOW 35 — genuine low-volume era
  noise). Per protocol, ONLY exact-zero single-day gaps with positive
  neighbors were linearly interpolated (neighbor mean), each logged in
  qa_journal.json: DDOG 12, MDB 5, TWLO 8, ESTC 6, NET 108, SNOW 35, FSLY 6,
  AMZN 5. No multi-day zero runs were touched. No near-zero (nonzero) cliffs
  met the interpolation rule.
- **Exclusions**: 14 before-2019 filings dropped by design; FSLY lost 14
  events to the 421-day download-history minimum and 1 to signal
  unavailability (package exists only from 2021-07); ESTC lost 1 event to
  price-window unavailability (filed 2026-08-27, +5td window extends past
  price data). Lookahead assertions (signal data end < signal date < event
  window start) held for every event.
- Prices are Nasdaq split-adjusted closes; earnings anchors are 8-K item-2.02
  filing dates with the conservative −2td..+5td window per PREREG.

## Adversarial audit (2026-09-01, independent re-computation)

An independent stdlib reimplementation (`audit_verify.py` — literal
date-by-date 28-day sums, separate rank/Spearman code, Kendall cross-check)
recomputed every one of the 190 primary and 31 control event rows straight
from the raw CSVs: **0 mismatches** in anchor, signal date, window dates,
ACCEL, y1, or y2 (tolerance 1e-9/1e-12). Lookahead ordering
(download-data end < signal date < window start) holds on every row; the
3-calendar-day download lag is enforced. npm series are contiguous
(no gaps/dups); the AMZN repair boundaries are continuous; the interpolation
journal matches the CSVs exactly and no qualifying single-day zero was missed.

Robustness decompositions (none of which were gate conditions; reported for
transparency, all computed post-hoc by the auditor):

- Leave-one-ticker-out pooled y1 IC: range +0.019 (drop FSLY) to +0.101
  (drop DDOG). No configuration reaches 0.15. Note FSLY (partial history,
  n=15, IC +0.42) supplies much of the pooled 0.067 — ex-FSLY the pooled IC
  is +0.019, essentially zero.
- Per-year pooled y1 IC: −0.02, −0.14, +0.20, −0.03, −0.23, +0.07, +0.09,
  +0.45 (2019..2026) — sign-unstable, concentrated in 2026.
- Within-ticker-demeaned pooled IC: +0.056 (so the pooled figure is not a
  cross-ticker level artifact, but it is no stronger either).
- Dropping the 4 near-duplicate 8-K 2.02 filings (<30 days after the prior
  one: TWLO x3, MDB x1): pooled y1 IC +0.073 (n=186). PREREG's "every 8-K
  item-2.02 date" keeps them; either way the gate outcome is unchanged.
- Kendall tau on pooled y1: +0.044, consistent in sign with the Spearman IC.

Audit verdict: results are reproduced exactly, no lookahead or computation
bug found, and the **gate FAIL stands** (and is robust — no defensible
variant lifts pooled y1 IC near 0.15).
