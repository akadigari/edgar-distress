> PRE-AUDIT SNAPSHOT. This is the first v3 run, written 2026-09-02 20:25 UTC before the adversarial audit. It is superseded by results.md in this directory. The audit found that the $1 floor below was evaluated on split-adjusted vendor closes, which let 271 names that collapsed and reverse-split after filing into the population at fictitious day-0 prices (look-ahead; their median 0->60 was -41.37%). Every number here is inflated by that channel: population 1,941 vs 1,670 fixed, pooled median -12.74% vs -9.75% fixed. Kept verbatim as the record of what the audit caught; this banner is the only edit.

# EDGAR distress drift study v3 — liquidity floor + median estimand (in-sample)

Computed 2026-09-02T20:25:31.718854+00:00 per PREREG.md v3 (registered 2026-09-02 before analysis). Abnormal returns vs IWM; day 0 = first TRADED day on/after filing; offsets in trading days.

## POPULATION DEFINITION AND ATTRITION — read first

**Population:** every mapped, 30-day-overlap-filtered NT 10-K/10-Q or 8-K Item 4.02/1.03 event 2019-01-01..2025-12-31 (17383 events; no sampling, no top-ups) that survives the v2 data-integrity guards (live-CIK identity, traded-rows day indexing, >=50x step artifact) and passes the liquidity floor AT ELIGIBILITY: close[0] >= $1.00 AND median daily dollar volume (close x volume) >= $100,000 over traded days in [filing_date - 30cd, day 0) with >= 5 traded days in that window.

**Attrition:** 17383 eligible -> **1941 floor-passing population** (15442 excluded: data_integrity: 545, measurement_failure: 96, non_population_floor: 5003, non_population_no_price_data: 9798). Reasons: floor:close0_lt_1usd: 179, floor:close0_lt_1usd+median_dollar_vol_lt_100k: 2894, floor:median_dollar_vol_lt_100k: 1627, floor:pre_traded_days_lt_5: 8, floor:pre_traded_days_lt_5+close0_lt_1usd: 1, floor:pre_traded_days_lt_5+close0_lt_1usd+median_dollar_vol_lt_100k: 189, floor:pre_traded_days_lt_5+median_dollar_vol_lt_100k: 105, no_data: 7514, no_day0: 2246, no_traded_rows: 38, series_step_artifact: 263, ticker_identity_conflict: 282, window_beyond_data: 96.

**Delisting evidence among exclusions:** 9798 events had no usable price data (non-population by construction); 1287 of them carry delisting evidence (Form 25/15 or Item 1.03 within filing_date + 90cd). These are the names vendors purged — the PREREG-known residual UPWARD bias channel: a floor-eligible name that delisted fast enough to lose its history is invisible here. Of the 5003 floor-failing exclusions, 203 carry delisting evidence (these are legitimately outside the tradable population).

**Delisting tail inside the population:** 1 of 1941 events have series ending inside [0,+60td]; 0 carry delisting evidence within the window. PRIMARY treatment carries the last close flat to +60 (biases toward zero; gates). SECONDARY appends a one-time -55% at the last close when evidence exists (never gates).

## SEEN-DATA ASTERISK (PREREG honesty disclosure)

v2's diagnostics were SEEN before v3 was registered: in-sample pooled median -17.0%, 2026 confirmation median -29.7%, liquid-tercile mean -11.8% (t -4.4). The v3 estimand and floor were chosen KNOWING those numbers, so an in-sample pass here carries a seen-data asterisk and can never carry the evidential weight of a first registration. The genuinely clean tests are (a) thresholds set well inside the seen values and (b) future confirmation windows (2027+). If the gate fails: archive, nothing deploys, no v4 re-registration against this history.

## Gate (conditions 1-3 in-sample; PRIMARY observed-terminal)

- Condition 1 — population n = 1941 >= 300: MET
- Condition 2 — pooled median 0->+60 = **-12.74%** <= -5.00%; sign test p = 5.80e-53 < 0.05 (1305 neg / 636 pos, 0 ties dropped); bootstrap 95% CI [-14.43%, -10.86%] entirely below 0: MET
- Condition 3 — median negative in 6 of 7 years (need >= 5): MET
- **In-sample gate (1-3): PASSED** — condition 4 (2026 confirmation, same pipeline + floor, median <= -5.0%) is the auditor's job; 2026 is seen twice and can confirm, not prove.

## Both treatments side by side (pooled 0->60)

| treatment | n | median | mean | trimmed mean (10%/tail) | sign p | bootstrap 95% CI (median) |
|---|---|---|---|---|---|---|
| PRIMARY observed-terminal (gates) | 1941 | **-12.74%** | -7.74% | -13.79% | 5.80e-53 | [-14.43%, -10.86%] |
| SECONDARY -55% imputed (reported) | 1941 | -12.74% | -7.74% | -13.79% | 5.80e-53 | [-14.43%, -10.86%] |

## Sensitivities

- close[-1] anchor: median -13.01% (n = 1941, sign p = 8.61e-57, CI [-14.70%, -11.39%]). Gate uses close[0] only.
- Per-ticker collapsed (one obs per ticker = median of its event returns; addresses clustering): median -10.91% across 887 tickers, sign p = 6.37e-31, CI [-13.27%, -8.78%].
- Truncated-in-window: 1 events (0.1% of population), 0 with delisting evidence; PRIMARY carries last close flat (toward zero), SECONDARY imputes -55% on evidence.

## Results — PRIMARY (observed-terminal); medians gate, means/trimmed means are diagnostics

### Pooled

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| all events | 1941 | -12.74% | -7.74% | -13.79% | 5.80e-53 | -2.09% | -9.52% |

### By form family

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| NT | 1584 | -13.77% | -8.63% | -15.39% | 4.33e-52 | -2.14% | -10.82% |
| 4.02 | 337 | -8.21% | -4.65% | -7.20% | 5.20e-05 | -1.89% | -5.40% |
| 1.03 | 20 | +6.13% | +11.39% | +10.56% | 0.5034 | -4.79% | +9.47% |

### By exact form

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 8-K [1.03] | 20 | +6.13% | +11.39% | +10.56% | 0.5034 | -4.79% | +9.47% |
| 8-K [4.02] | 333 | -7.70% | -4.11% | -6.71% | 1.18e-04 | -1.79% | -5.18% |
| 8-K/A [4.02] | 4 | -42.29% | -50.24% | -50.24% | 0.1250 | -12.06% | -35.38% |
| NT 10-K | 688 | -12.51% | -10.08% | -13.02% | 9.64e-18 | -1.83% | -9.32% |
| NT 10-Q | 896 | -15.65% | -7.52% | -17.35% | 1.09e-36 | -2.64% | -12.60% |

### By dollar-volume tercile WITHIN the floored population (mean close x volume, days -30..-1)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| T1_small | 647 | -16.95% | -6.51% | -17.39% | 7.18e-28 | -1.86% | -15.05% |
| T2_mid | 647 | -13.48% | -12.17% | -15.29% | 5.36e-23 | -2.67% | -10.82% |
| T3_large | 647 | -7.29% | -4.53% | -8.86% | 1.31e-08 | -1.89% | -4.38% |

### By year

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 2019 | 127 | -2.96% | -5.08% | -6.04% | 0.0207 | -0.13% | -2.69% |
| 2020 | 164 | +0.53% | +40.40% | +1.17% | 0.9378 | -2.31% | +2.10% |
| 2021 | 257 | -10.23% | -8.25% | -9.99% | 3.36e-06 | -1.99% | -8.46% |
| 2022 | 273 | -13.42% | -9.64% | -14.40% | 3.48e-11 | -3.01% | -9.62% |
| 2023 | 338 | -14.76% | -11.41% | -14.22% | 1.64e-08 | -2.80% | -9.32% |
| 2024 | 384 | -14.05% | -14.97% | -17.13% | 1.04e-15 | -2.05% | -13.71% |
| 2025 | 398 | -17.11% | -16.69% | -20.98% | 1.94e-24 | -2.52% | -15.92% |

## Results — SECONDARY (-55% imputed at delisting)

### Pooled (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| all events | 1941 | -12.74% | -7.74% | -13.79% | 5.80e-53 | -2.09% | -9.52% |

### By form family (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| NT | 1584 | -13.77% | -8.63% | -15.39% | 4.33e-52 | -2.14% | -10.82% |
| 4.02 | 337 | -8.21% | -4.65% | -7.20% | 5.20e-05 | -1.89% | -5.40% |
| 1.03 | 20 | +6.13% | +11.39% | +10.56% | 0.5034 | -4.79% | +9.47% |

### By year (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 2019 | 127 | -2.96% | -5.08% | -6.04% | 0.0207 | -0.13% | -2.69% |
| 2020 | 164 | +0.53% | +40.40% | +1.17% | 0.9378 | -2.31% | +2.10% |
| 2021 | 257 | -10.23% | -8.25% | -9.99% | 3.36e-06 | -1.99% | -8.46% |
| 2022 | 273 | -13.42% | -9.64% | -14.40% | 3.48e-11 | -3.01% | -9.62% |
| 2023 | 338 | -14.76% | -11.41% | -14.22% | 1.64e-08 | -2.80% | -9.32% |
| 2024 | 384 | -14.05% | -14.97% | -17.13% | 1.04e-15 | -2.05% | -13.71% |
| 2025 | 398 | -17.11% | -16.69% | -20.98% | 1.94e-24 | -2.52% | -15.92% |

## Notes

- y1 = close[0]->close[+5]; y2 = close[+5]->close[+60]; gate = close[0]->close[+60]; all minus the same-window IWM return. Truncated tails use the IWM calendar.
- Sign test: exact two-sided binomial, H0 median 0, ties (gate == 0 exactly) dropped and counted; p = 2 x min(tail), capped at 1.
- Bootstrap: 10,000 resamples with replacement of the event returns, percentile method, random.Random(42).
- Trimmed mean drops floor(10% x n) observations from EACH tail.
- Price chain per ticker: v3 cache -> v2 cache -> v1 Nasdaq cache -> Nasdaq API -> Yahoo v8 (bare-UA).
- Delisting evidence = Form 25/25A / 15/15A / 8-K Item 1.03 in the filer's EDGAR submissions JSON (within [day0, day60] for population events; within filing_date + 90cd for exclusions).
- The -55% imputation is a literature convention (Shumway-style), not measured; it never gates.
- Deployment if all four gate conditions pass (pre-committed, long-only): GUARD RULE (sell held names on distress filing) + weekly DISTRESS LOG. No shorts, no options, regardless.
- Residual limitations (PREREG): liquid names with purged vendor histories quantified above (delisting evidence among no-price exclusions) — residual UPWARD bias; unadjusted splits < 50x undetectable by the step guard on sub-penny names are largely mooted by the $1 floor; sign test assumes exchangeability — per-ticker-collapsed sensitivity reported.
