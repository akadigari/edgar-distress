# EDGAR distress drift study v3 — liquidity floor + median estimand (in-sample)

Computed 2026-09-02T21:22:54.638075+00:00 per PREREG.md v3 (registered 2026-09-02 before analysis). Abnormal returns vs IWM; day 0 = first TRADED day on/after filing; offsets in trading days.

## POPULATION DEFINITION AND ATTRITION — read first

**Population:** every mapped, 30-day-overlap-filtered NT 10-K/10-Q or 8-K Item 4.02/1.03 event 2019-01-01..2025-12-31 (17383 events; no sampling, no top-ups) that survives the v2 data-integrity guards (live-CIK identity, traded-rows day indexing, >=50x step artifact) and passes the liquidity floor AT ELIGIBILITY: close[0] >= $1.00 AND median daily dollar volume (close x volume) >= $100,000 over traded days in [filing_date - 30cd, day 0) with >= 5 traded days in that window.

**Attrition:** 17383 eligible -> **1670 floor-passing population** (15713 excluded: data_integrity: 545, measurement_failure: 96, non_population_floor: 5274, non_population_no_price_data: 9798). Reasons: floor:close0_lt_1usd: 450, floor:close0_lt_1usd+median_dollar_vol_lt_100k: 3262, floor:median_dollar_vol_lt_100k: 1259, floor:pre_traded_days_lt_5: 7, floor:pre_traded_days_lt_5+close0_lt_1usd: 2, floor:pre_traded_days_lt_5+close0_lt_1usd+median_dollar_vol_lt_100k: 196, floor:pre_traded_days_lt_5+median_dollar_vol_lt_100k: 98, no_data: 7514, no_day0: 2246, no_traded_rows: 38, series_step_artifact: 263, ticker_identity_conflict: 282, window_beyond_data: 96.

**Delisting evidence among exclusions:** 9798 events had no usable price data (non-population by construction); 1287 of them carry delisting evidence (Form 25/15 or Item 1.03 within filing_date + 90cd). These are the names vendors purged — the PREREG-known residual UPWARD bias channel: a floor-eligible name that delisted fast enough to lose its history is invisible here. Of the 5274 floor-failing exclusions, 215 carry delisting evidence (these are legitimately outside the tradable population).

**Delisting tail inside the population:** 1 of 1670 events have series ending inside [0,+60td]; 0 carry delisting evidence within the window. PRIMARY treatment carries the last close flat to +60 (biases toward zero; gates). SECONDARY appends a one-time -55% at the last close when evidence exists (never gates).

## AUDIT FIXES APPLIED (2026-09-02) — before/after

The unaudited first run (results_unaudited_run1.*) evaluated the $1 floor on SPLIT-ADJUSTED closes: a later 1:N reverse split multiplies every earlier close by N, so names that collapsed and reverse-split AFTER the filing entered the population at adjusted prices of $30 (OZSC, nominal ~$0.006), $6.4M (JAGX) — post-day-0 information selecting the collapse cases (bias toward the hypothesis). Fix E evaluates the floor on the NOMINAL day-0 close (adjusted close divided by the split factors the vendor applied after day 0; Yahoo split records with duplicates collapsed, PLUS splits Yahoo's list omits, discovered as permanent steps in the Nasdaq/Yahoo close ratio — e.g. COSM's 1:25 of 2022-12-16 — with application verified from the one-day jump in the series used). Fix F excludes split artifacts inside [0,+60] that the >=50x guard let through (TTOO 2022-08-16: unadjusted 1:50 on a -9% day = 45.5x, booked as +999.5%).

- Population 1941 -> **1670** (271 removed: floor:close0_lt_1usd: 271; 0 added). Removed events' median 0->60 = -41.37% (219 neg / 52 pos) — the look-ahead channel was indeed selecting collapses.
- Pooled median 0->60: -12.74% (unaudited) -> **-9.75%** (fixed).
- Unaudited CI [-14.43%, -10.86%], sign p 5.80e-53, negative years 6/7 — fixed values in the Gate section below.
- Nominal floor bookkeeping: 335 population events have >= 1 listed split after day 0; 0 carry a mis-adjusted split pattern (nominal estimate uses the observed jump); 3 lack fresh split records (nominal = adjusted assumed); 148 sit in [$1.00, $1.50); max nominal close0 $601.82 (vs 60 events with adjusted close0 >= $1,000 before, 0 after).
- Split-artifact exclusions (fix F): 0.
- Sparse-window sensitivity (reported, not gating): 60 traded days span exactly 60 IWM days for 1599 events, 61-63 for 36, > 63 for 35 (max 393); median 0->60 on span <= 63 only: -9.79% (n = 1635).
- Zero-volume rounding (heavily split names whose adjusted volume rounds to 0 on real trading days; invisible to fix A): 16 events have such rows in [-30cd, +60], 10 have >= 5 (AREB, GWAV, JAGX, KXIN, LGMK, NVVE, NXTT, REVB, TGL); median excluding those: -9.71% (n = 1660).
- Identity audit (fresh Yahoo longName vs EDGAR name/former names for every population ticker-CIK pair): 809 pairs, 804 name-matched, 4 mismatched (AREN: Yahoo 'Paradium AI, Inc.' vs EDGAR ['Arena Group Holdings, Inc.', 'theMaven, Inc.'], CRMT: Yahoo 'America's Car-Mart, Inc.' vs EDGAR ['AMERICAS CARMART INC', 'AMERICANS CARMART INC'], QCLS: Yahoo 'Q/C Technologies, Inc.' vs EDGAR ['Q/C TECHNOLOGIES, INC.', 'Q/C TECHNOLOGIES, INC.'], SVIX: Yahoo '-1x Short VIX Futures ETF' vs EDGAR ['VS Trust']), 1 unverifiable (no Yahoo name); 55 pairs have tickers absent from today's company_tickers.json (the live-CIK guard cannot see them) — all name-checked above.
- Ticker changes inside the window look like truncations: the one truncated population event (BCAC 2022-08-15) is the Brookline Capital -> Apexigen (APGN) SPAC ticker change on 2022-09-01, not a delisting; its last close is carried flat from 2022-08-31 (PRIMARY). One event; noted, not corrected.

## SEEN-DATA ASTERISK (PREREG honesty disclosure)

v2's diagnostics were SEEN before v3 was registered: in-sample pooled median -17.0%, 2026 confirmation median -29.7%, liquid-tercile mean -11.8% (t -4.4). The v3 estimand and floor were chosen KNOWING those numbers, so an in-sample pass here carries a seen-data asterisk and can never carry the evidential weight of a first registration. The genuinely clean tests are (a) thresholds set well inside the seen values and (b) future confirmation windows (2027+). If the gate fails: archive, nothing deploys, no v4 re-registration against this history.

## Gate (conditions 1-3 in-sample; PRIMARY observed-terminal)

- Condition 1 — population n = 1670 >= 300: MET
- Condition 2 — pooled median 0->+60 = **-9.75%** <= -5.00%; sign test p = 4.63e-35 < 0.05 (1086 neg / 584 pos, 0 ties dropped); bootstrap 95% CI [-11.17%, -8.23%] entirely below 0: MET
- Condition 3 — median negative in 6 of 7 years (need >= 5): MET
- **In-sample gate (1-3): PASSED** — condition 4 (2026 confirmation, same pipeline + floor, median <= -5.0%) is the auditor's job; 2026 is seen twice and can confirm, not prove.

## Both treatments side by side (pooled 0->60)

| treatment | n | median | mean | trimmed mean (10%/tail) | sign p | bootstrap 95% CI (median) |
|---|---|---|---|---|---|---|
| PRIMARY observed-terminal (gates) | 1670 | **-9.75%** | -8.13% | -10.43% | 4.63e-35 | [-11.17%, -8.23%] |
| SECONDARY -55% imputed (reported) | 1670 | -9.75% | -8.13% | -10.43% | 4.63e-35 | [-11.17%, -8.23%] |

## Sensitivities

- close[-1] anchor: median -10.06% (n = 1670, sign p = 1.53e-37, CI [-11.78%, -8.66%]). Gate uses close[0] only.
- Per-ticker collapsed (one obs per ticker = median of its event returns; addresses clustering): median -9.08% across 809 tickers, sign p = 1.26e-23, CI [-10.93%, -7.37%].
- Truncated-in-window: 1 events (0.1% of population), 0 with delisting evidence; PRIMARY carries last close flat (toward zero), SECONDARY imputes -55% on evidence.

## Results — PRIMARY (observed-terminal); medians gate, means/trimmed means are diagnostics

### Pooled

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| all events | 1670 | -9.75% | -8.13% | -10.43% | 4.63e-35 | -1.87% | -7.34% |

### By form family

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| NT | 1340 | -10.60% | -9.77% | -11.85% | 1.28e-34 | -1.87% | -8.45% |
| 4.02 | 313 | -6.02% | -2.51% | -5.43% | 6.71e-04 | -1.79% | -4.61% |
| 1.03 | 17 | +9.00% | +17.49% | +17.77% | 0.3323 | -3.81% | +9.64% |

### By exact form

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 8-K [1.03] | 17 | +9.00% | +17.49% | +17.77% | 0.3323 | -3.81% | +9.64% |
| 8-K [4.02] | 310 | -5.47% | -2.16% | -5.06% | 0.0012 | -1.60% | -4.47% |
| 8-K/A [4.02] | 3 | -41.68% | -38.24% | -38.24% | 0.2500 | -9.59% | -32.91% |
| NT 10-K | 594 | -10.22% | -8.60% | -10.11% | 1.69e-11 | -1.87% | -6.93% |
| NT 10-Q | 746 | -10.89% | -10.70% | -13.39% | 2.11e-25 | -1.91% | -9.65% |

### By dollar-volume tercile WITHIN the floored population (mean close x volume, days -30..-1)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| T1_small | 557 | -13.10% | -11.72% | -13.57% | 9.38e-20 | -1.85% | -10.15% |
| T2_mid | 557 | -9.69% | -8.19% | -10.36% | 1.06e-13 | -2.04% | -7.81% |
| T3_large | 556 | -6.22% | -4.47% | -7.35% | 1.52e-06 | -1.72% | -3.58% |

### By year

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 2019 | 111 | -2.50% | -2.43% | -3.78% | 0.0871 | -0.39% | -1.66% |
| 2020 | 144 | +0.65% | +8.01% | +1.74% | 0.8027 | -2.04% | +2.40% |
| 2021 | 227 | -8.03% | -6.47% | -6.95% | 5.29e-04 | -1.68% | -5.78% |
| 2022 | 243 | -11.17% | -11.67% | -12.86% | 2.31e-09 | -3.00% | -8.65% |
| 2023 | 283 | -9.08% | -7.47% | -9.39% | 4.89e-05 | -1.86% | -6.18% |
| 2024 | 337 | -12.79% | -12.77% | -14.51% | 3.75e-12 | -1.79% | -10.22% |
| 2025 | 325 | -13.64% | -11.51% | -15.66% | 4.42e-16 | -2.08% | -10.99% |

## Results — SECONDARY (-55% imputed at delisting)

### Pooled (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| all events | 1670 | -9.75% | -8.13% | -10.43% | 4.63e-35 | -1.87% | -7.34% |

### By form family (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| NT | 1340 | -10.60% | -9.77% | -11.85% | 1.28e-34 | -1.87% | -8.45% |
| 4.02 | 313 | -6.02% | -2.51% | -5.43% | 6.71e-04 | -1.79% | -4.61% |
| 1.03 | 17 | +9.00% | +17.49% | +17.77% | 0.3323 | -3.81% | +9.64% |

### By year (imputed)

| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean (10%/tail) | sign p | y1 median | y2 median |
|---|---|---|---|---|---|---|---|
| 2019 | 111 | -2.50% | -2.43% | -3.78% | 0.0871 | -0.39% | -1.66% |
| 2020 | 144 | +0.65% | +8.01% | +1.74% | 0.8027 | -2.04% | +2.40% |
| 2021 | 227 | -8.03% | -6.47% | -6.95% | 5.29e-04 | -1.68% | -5.78% |
| 2022 | 243 | -11.17% | -11.67% | -12.86% | 2.31e-09 | -3.00% | -8.65% |
| 2023 | 283 | -9.08% | -7.47% | -9.39% | 4.89e-05 | -1.86% | -6.18% |
| 2024 | 337 | -12.79% | -12.77% | -14.51% | 3.75e-12 | -1.79% | -10.22% |
| 2025 | 325 | -13.64% | -11.51% | -15.66% | 4.42e-16 | -2.08% | -10.99% |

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
