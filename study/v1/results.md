# EDGAR distress-filing drift study — in-sample results

Computed 2026-09-01T16:36:54.472355+00:00 per PREREG.md (pre-registered 2026-09-01). Abnormal returns vs IWM; day 0 = first trading day on/after filing; offsets in trading days.

## SURVIVORSHIP BIAS — read first (audit-corrected)

**Pipeline attrition:** 8462 mapped events → 3139 price-eligible (dropped 5323: no price series: 4638, no trading day within 5 days of filing: 680, series ends before day +60: 5, no IWM: 0) → 3099 after the 30-day overlap filter (dropped 40) → 500 analyzed (seed-42 sample, PREREG order: eligibility → overlap → sample).

**Two survivorship channels, quantified:** (1) CIK→ticker mapping uses today's company_tickers.json, which only lists issuers with a ticker NOW — issuers deregistered before the study date never enter the sample: 1.03: 755/828 (91%) excluded, 4.02: 1136/2050 (55%) excluded, NT: 9382/16857 (56%) excluded. Bankruptcy (1.03) events are almost entirely erased. (2) The Nasdaq price API has no data for OTC/pink-sheet and many delisted symbols (verified: retested no-data tickers return definitive 400s). Both channels preferentially remove the worst outcomes: **every number below is biased upward — the true post-event drift for the full filing population is more negative than reported, and the surviving sample over-represents companies still listed today.**

## Day-0 convention sensitivity (audit requirement)

- PREREG anchor close[0]: mean -2.85% (t = -0.80, n = 500). Filings accepted pre-market/intraday put the announcement crash BEFORE the anchor (e.g. PCG 2019-01-14: −52% pre-market crash excluded, event then measures +114.6% 'drift'); after-hours filings put it after.
- Alternative anchor close[-1] (last close strictly before filing date): mean -3.76% (t = -1.04, n = 494, median -9.40%). The PREREG gate is evaluated on the close[0] anchor only.

## Deployment gate (in-sample only)

- Pooled mean abnormal close[0]→close[+60]: **-2.85%** (t = -0.80, n = 500)
- Requirement: ≤ −3.00% with |t| ≥ 2 → NOT MET
- Negative-mean years: 5 of 7 (need ≥ 5) → MET
- **In-sample gate: FAILED** (2026 holdout still pending — auditor's job, after audit)

## Results

### Pooled

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| all events | 500 | -1.61% | -2.45 | -0.89% | -0.23 | -2.85% | -0.80 | -8.78% |

### By form family

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| NT | 407 | -1.99% | -2.62 | -1.25% | -0.28 | -3.76% | -0.89 | -10.33% |
| 4.02 | 92 | +0.52% | +0.47 | +1.31% | +0.30 | +2.09% | +0.46 | -0.05% |
| 1.03 | 1 | -45.77% | n/a | -54.23% | n/a | -88.77% | n/a | -88.77% |

### By exact form

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| 8-K | 93 | +0.02% | +0.02 | +0.71% | +0.16 | +1.11% | +0.24 | -0.07% |
| NT 10-K | 149 | -0.34% | -0.33 | +3.30% | +0.31 | +1.58% | +0.17 | -9.32% |
| NT 10-Q | 258 | -2.94% | -2.83 | -3.88% | -1.04 | -6.84% | -1.78 | -10.78% |

### By dollar-volume tercile (close×volume, days −30..−1)

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| T1_small | 163 | -0.68% | -0.61 | +12.16% | +1.14 | +10.45% | +1.06 | -5.98% |
| T2_mid | 163 | -2.27% | -1.77 | -10.39% | -3.15 | -12.66% | -3.82 | -13.42% |
| T3_large | 163 | -2.41% | -2.42 | -2.92% | -1.04 | -5.22% | -1.73 | -5.88% |
| NA | 11 | +6.22% | +0.96 | -23.32% | -2.25 | -19.78% | -2.01 | -9.32% |

### By year

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| 2019 | 34 | -2.39% | -0.88 | -3.28% | -0.47 | -8.12% | -1.34 | -5.91% |
| 2020 | 53 | -0.58% | -0.25 | +25.14% | +2.15 | +24.21% | +1.90 | -1.83% |
| 2021 | 72 | -0.64% | -0.69 | -0.30% | -0.10 | -0.44% | -0.14 | +1.06% |
| 2022 | 68 | +0.68% | +0.43 | -13.51% | -3.93 | -12.77% | -3.49 | -13.07% |
| 2023 | 82 | -2.64% | -2.09 | +5.31% | +0.68 | +2.69% | +0.34 | -7.02% |
| 2024 | 94 | -4.14% | -2.77 | -12.63% | -3.54 | -15.35% | -3.92 | -15.81% |
| 2025 | 97 | -0.91% | -0.46 | +0.29% | +0.02 | -3.22% | -0.22 | -16.97% |

## Notes

- y1 = close[0]→close[+5]; y2 = close[+5]→close[+60]; gate = close[0]→close[+60]; all minus the same-window IWM return.
- Portfolio realism (per PREREG): the paper bot is long-only, so the tradeable expression is an AVOID list / score penalty (or long puts conceptually). Raw drift is reported honestly; no borrow or liquidity modeling.
- Filing date ≠ market-hours timestamp; day-0 convention may straddle the immediate reaction (fixed in PREREG regardless).
- Dollar-volume terciles computed only over events with ≥1 pre-event trading day; the smallest tercile is the least tradeable.
- Medians are reported alongside means because small-cap abnormal returns are heavy-tailed.

## 2026 YTD holdout (pre-registered; computed once, after audit)

- Events 2026-01-01..2026-08-31, same pipeline, same rules: 1052 mapped ->
  341 price-eligible (563 no price data, 14 no day-0, 134 window incomplete
  because +60 trading days extend past 2026-08-31) -> 340 after the 30-day
  overlap filter (seeded with in-sample kept-event history); n <= 500 so no
  sampling.
- **Holdout pooled mean close[0]->close[+60]: -23.86%**
  (t = -7.77, n = 340,
  median -25.27%,
  79% of events negative). By family: NT -26.2%
  (n=300), 4.02 -6.0% (n=38),
  1.03 -14.1% (n=2).
- Caveats: single-year cross-section with clustered filing months (Mar-May
  2026) and 78 tickers contributing 2+ events -> the t-stat overstates
  independence. The holdout is also less survivorship-biased than the
  in-sample years (2026 filers have not yet had time to deregister:
  1.03 mapping exclusion is 48% in 2026 vs 91% in-sample), consistent with
  the audit finding that in-sample drift is biased upward.

## FINAL PREREG GATE

| condition | value | required | met |
|---|---|---|---|
| in-sample mean 0->60 | -2.85% | <= -3.00% | NO |
| in-sample abs t | 0.80 | >= 2 | NO |
| negative years | 5/7 | >= 5 | YES |
| 2026 holdout mean | -23.86% | < 0 | YES |

**FINAL GATE: FAILED -> ARCHIVE** per PREREG: the signal does not
graduate to a bot rule. The evidence direction is negative (holdout strongly
so, and in-sample is survivorship-biased upward), but the pre-committed
thresholds (mean <= -3% with |t| >= 2) are not met on the in-sample window,
so the study is archived without deployment.
