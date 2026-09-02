# EDGAR distress drift study v3 — 2026 CONFIRMATION set (gate condition 4)

Computed 2026-09-02T21:23:00.026933+00:00. Same pipeline + floor as the in-sample study (study.py imported). 2026 is SEEN twice (v1 and v2 diagnostics): it can confirm, it cannot prove.

## Population and attrition

- Eligible 2026 events (events_2026.csv, mapped + overlap-filtered, filed 2026-01-01..2026-08-31): 1154
- IWM calendar through 2026-08-31; last day 0 with a complete +60 trading-day window: 2026-06-04
- **Floor-passing population with complete windows: 171**
- Excluded 983: data_integrity: 7, measurement_failure: 116, non_population_floor: 323, non_population_no_price_data: 287, window_not_yet_complete: 250
- Reasons: floor:close0_lt_1usd: 57, floor:close0_lt_1usd+median_dollar_vol_lt_100k: 177, floor:median_dollar_vol_lt_100k: 88, floor:pre_traded_days_lt_5+close0_lt_1usd+median_dollar_vol_lt_100k: 1, no_data: 84, no_day0: 200, no_traded_rows: 3, series_step_artifact: 5, ticker_identity_conflict: 2, window_beyond_data: 116, window_not_yet_complete: 250
- Delisting evidence among exclusions by category: data_integrity: 4, measurement_failure: 6, non_population_floor: 13, non_population_no_price_data: 44, window_not_yet_complete: 17
- Pending (floor-passing but window not yet complete, will be measurable later): 63
- Truncated-in-window kept: 0 (0 with delisting evidence)

## Condition 4

- n = 171; pooled median 0->+60 = **-21.72%** (need <= -5.00%): MET
- sign test p = 4.49e-10 (126 neg / 45 pos, 0 ties); bootstrap 95% CI [-30.89%, -16.30%]
- per-ticker collapsed median -21.55% across 139 tickers (sign p = 3.98e-10)
- mean -20.65%; trimmed mean (10%/tail) -23.13%; SECONDARY imputed median -21.72%
- close[-1] anchor median -23.40% (n = 171)

### Pooled

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| all 2026 events | 171 | -21.72% | -20.65% | -23.13% | 4.49e-10 | -3.33% | -15.65% |

### By form family

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| NT | 144 | -23.36% | -24.46% | -25.26% | 4.86e-10 | -3.35% | -18.96% |
| 4.02 | 26 | -8.47% | -0.26% | -9.99% | 0.3269 | -3.63% | -4.39% |
| 1.03 | 1 | -1.62% | -1.62% | -1.62% | 1.0000 | +1.79% | -3.48% |

### By filing month

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 2026-01 | 3 | +11.96% | +46.41% | +46.41% | 1.0000 | -3.02% | +7.38% |
| 2026-02 | 19 | -5.89% | -7.92% | -7.55% | 0.3593 | -2.39% | -4.32% |
| 2026-03 | 59 | -20.63% | -16.81% | -21.29% | 2.04e-04 | -3.23% | -15.65% |
| 2026-04 | 27 | -31.01% | -26.59% | -27.20% | 0.0015 | -3.85% | -30.66% |
| 2026-05 | 62 | -23.72% | -28.62% | -28.36% | 1.76e-04 | -3.04% | -20.84% |
| 2026-06 | 1 | -35.39% | -35.39% | -35.39% | 1.0000 | -15.34% | -23.37% |

