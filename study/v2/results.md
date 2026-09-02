# EDGAR distress-filing drift study v2 — in-sample results

Computed 2026-09-02T06:12:26.442564+00:00 per PREREG.md v2 (pre-registered 2026-09-01; thresholds identical to v1). Abnormal returns vs IWM; day 0 = first trading day on/after filing; offsets in trading days.

## ATTRITION AND BIAS DIRECTION — read first

**Pipeline:** 17383 mapped+overlap-filtered eligible events → 800 sampled (seed 42) → 2884 attempted (incl. 2084 deterministic same-stratum top-up substitutions for zero-price drops) → **800 analyzed**. 2084 events had no usable price data from Nasdaq or Yahoo (72.3% of attempted; reasons: bad_prices: 1, no_data: 1631, no_day0: 315, no_traded_rows: 4, series_step_artifact: 39, ticker_identity_conflict: 80, window_beyond_data: 14). Of the dropped, 381 have delisting evidence (Form 25/15 or Item 1.03) near the event — these are the names v2 still cannot price.

**Delisting tail kept (v1 dropped it):** 14 analyzed events (1.8%) have price series ending inside [0,+60td]; 4 of them have delisting evidence within the window. PRIMARY treatment carries the last close flat to +60 — this biases the measured drift TOWARD ZERO (against the hypothesis; conservative). SECONDARY imputed treatment appends a one-time -55% at the last close when evidence exists (literature convention; never gates).

**Residual bias direction:** the remaining 2084-event no-price attrition (mostly OTC/deregistered names) still removes bad outcomes, so the PRIMARY numbers below remain biased UPWARD (toward zero/positive) for the full filing population; the flat-carry treatment adds a second, independent toward-zero bias. The imputed treatment bounds the delisting correction from below.

### Attrition by form type

| form | sampled | dropped (no price) | dropped w/ delist evidence | truncated kept | truncated w/ evidence | analyzed (incl. top-ups) |
|---|---|---|---|---|---|---|
| 8-K [1.03] | 29 | 246 | 246 | 1 | 1 | 29 |
| 8-K [4.02] | 83 | 655 | 56 | 1 | 1 | 83 |
| 8-K/A [4.02] | 2 | 1 | 0 | 0 | 0 | 2 |
| NT 10-K | 260 | 396 | 22 | 4 | 0 | 260 |
| NT 10-Q | 426 | 786 | 57 | 8 | 2 | 426 |

Price sources (analyzed events): nasdaq: 25, v1-nasdaq-cache: 216, yahoo: 559. Substitutions are listed one-by-one in results.json (`substitutions`, n=2084; 2084 same-stratum).

## Deployment gate (in-sample only, PRIMARY treatment)

- Pooled mean abnormal close[0]→close[+60]: **+1.40%** (plain t = +0.31, ticker-clustered t = +0.31 across 495 tickers, n = 800)
- Requirement: ≤ −3.00% with |t| ≥ 2 (plain) → NOT MET
- Negative-mean years: 5 of 7 (need ≥ 5) → MET
- **In-sample gate: FAILED** (2026 confirmation set — already seen in v1, stated in PREREG — is the auditor's job)

## Both treatments side by side (pooled 0→60)

| treatment | n | mean | plain t | clustered t | median |
|---|---|---|---|---|---|
| PRIMARY observed-terminal (gates) | 800 | +1.40% | +0.31 | +0.31 | -16.96% |
| SECONDARY -55% imputed (reported) | 800 | +1.39% | +0.31 | +0.31 | -16.96% |

## Day-0 convention sensitivity (v1 audit convention)

- PREREG anchor close[0]: mean +1.40% (t = +0.31, n = 800).
- Alternative anchor close[-1]: mean +1.74% (t = +0.38, n = 800, median -17.54%). The gate is evaluated on the close[0] anchor only.

## Results — PRIMARY (observed-terminal)

### Pooled

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| all events | 800 | +2.84% | +1.93 | +4.98% | +0.89 | +1.40% | +0.31 | -16.96% |

### By form family

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| NT | 686 | +3.37% | +2.05 | +3.15% | +0.52 | +0.03% | +0.01 | -17.24% |
| 4.02 | 85 | -2.18% | -1.03 | -5.32% | -0.89 | -8.60% | -1.36 | -14.88% |
| 1.03 | 29 | +4.94% | +0.51 | +78.45% | +1.47 | +63.18% | +1.47 | -12.80% |

### By exact form

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| 8-K [1.03] | 29 | +4.94% | +0.51 | +78.45% | +1.47 | +63.18% | +1.47 | -12.80% |
| 8-K [4.02] | 83 | -1.80% | -0.87 | -3.36% | -0.56 | -6.60% | -1.05 | -13.10% |
| 8-K/A [4.02] | 2 | -18.05% | -0.55 | -86.85% | -3.77 | -91.40% | -5.15 | -91.40% |
| NT 10-K | 260 | +3.53% | +1.23 | -5.75% | -1.39 | -3.79% | -0.86 | -14.14% |
| NT 10-Q | 426 | +3.27% | +1.65 | +8.58% | +0.91 | +2.36% | +0.32 | -20.23% |

### By dollar-volume tercile (close×volume, days −30..−1)

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| T1_small | 266 | +8.89% | +2.36 | +23.37% | +1.88 | +24.57% | +1.98 | -17.01% |
| T2_mid | 265 | -0.32% | -0.22 | +3.16% | +0.29 | -8.22% | -2.15 | -15.30% |
| T3_large | 265 | -1.41% | -1.19 | -10.72% | -3.37 | -11.78% | -3.56 | -17.41% |
| NA | 4 | +90.75% | +1.07 | -57.55% | -1.51 | -28.99% | -0.63 | -62.63% |

### By year

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| 2019 | 56 | -8.85% | -2.32 | -6.53% | -0.81 | -17.50% | -2.59 | -16.66% |
| 2020 | 92 | +2.69% | +0.81 | +44.60% | +2.58 | +47.55% | +2.79 | +1.23% |
| 2021 | 138 | +1.73% | +0.62 | -1.22% | -0.19 | -3.93% | -0.67 | -15.72% |
| 2022 | 165 | +2.53% | +1.08 | -12.75% | -3.00 | -11.90% | -2.61 | -18.43% |
| 2023 | 133 | +9.95% | +1.70 | -6.72% | -0.99 | -4.63% | -0.70 | -15.87% |
| 2024 | 140 | +2.95% | +0.80 | +25.48% | +0.93 | +6.57% | +0.33 | -24.31% |
| 2025 | 76 | +1.65% | +0.49 | -2.04% | -0.23 | -0.96% | -0.11 | -14.69% |

## Results — SECONDARY (−55% imputed at delisting)

### Pooled (imputed)

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| all events | 800 | +2.84% | +1.93 | +4.97% | +0.89 | +1.39% | +0.31 | -16.96% |

### By form family (imputed)

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| NT | 686 | +3.37% | +2.05 | +3.15% | +0.52 | +0.02% | +0.00 | -17.24% |
| 4.02 | 85 | -2.18% | -1.03 | -5.34% | -0.89 | -8.63% | -1.36 | -14.88% |
| 1.03 | 29 | +4.94% | +0.51 | +78.39% | +1.47 | +63.14% | +1.46 | -12.80% |

### By year (imputed)

| group | n | y1 mean | y1 t | y2 mean | y2 t | 0→60 mean | 0→60 t | 0→60 median |
|---|---|---|---|---|---|---|---|---|
| 2019 | 56 | -8.85% | -2.32 | -6.53% | -0.81 | -17.50% | -2.59 | -16.66% |
| 2020 | 92 | +2.69% | +0.81 | +44.60% | +2.58 | +47.55% | +2.79 | +1.23% |
| 2021 | 138 | +1.73% | +0.62 | -1.22% | -0.19 | -3.93% | -0.67 | -15.72% |
| 2022 | 165 | +2.53% | +1.08 | -12.75% | -3.00 | -11.90% | -2.61 | -18.43% |
| 2023 | 133 | +9.95% | +1.70 | -6.73% | -0.99 | -4.64% | -0.70 | -15.87% |
| 2024 | 140 | +2.95% | +0.80 | +25.45% | +0.93 | +6.53% | +0.33 | -24.31% |
| 2025 | 76 | +1.65% | +0.49 | -2.04% | -0.23 | -0.96% | -0.11 | -14.69% |

## Notes

- y1 = close[0]→close[+5]; y2 = close[+5]→close[+60]; gate = close[0]→close[+60]; all minus the same-window IWM return. For truncated series the missing tail dates come from the IWM calendar.
- Delisting evidence = Form 25 / Form 15 / 8-K Item 1.03 in the filer's EDGAR submissions JSON within [day0, day60] (for dropped events: within filing_date + 90 calendar days).
- The −55% imputation is a literature convention (Shumway-style), not measured; it never gates.
- Price chain per ticker: v1 Nasdaq cache (where complete for the window) → Nasdaq API → Yahoo v8 chart API → dropped+topped-up.
- Portfolio realism (per PREREG): the paper bot is long-only; if the gate passes the deployment shape is the pre-committed GUARD RULE (sell on distress filing) + DISTRESS LOG. No short exposure, no options, regardless of results.
- Medians reported alongside means; small-cap abnormal returns are heavy-tailed.
- AUDIT FIXES (2026-09-02): (A) traded-day calendar — no/zero-volume forward-fill rows (Expert-Market placeholder quotes like AURX's $0.0001 null-volume run) are removed before day-offset computation, so day 0 is a day the stock actually traded; (B) ticker-identity guard — events whose symbol maps to a DIFFERENT CIK in the live SEC ticker file are dropped (recycled symbols return the wrong company's prices; verified on AMR/SPWR/ACIC/DFNS); (C) Form 25/A and 15/A now count as delisting evidence; (D) step-artifact guard — a >=50x step between consecutive traded closes inside [day0,day60] drops the event (Yahoo raw closes are not retro-adjusted across OTC reverse splits; verified on NICH's 1:60000 split booking a phantom +3.6M%; unadjusted splits <50x remain a reported upward-bias risk on sub-penny names). Thresholds and treatments untouched.
- OUTLIER STRUCTURE (reported, not adjusted — PREREG fixes the mean-based gate): sub-penny OTC dust trades remain in sample when genuinely traded (e.g. USAE, a real $0.000002 print into a $0.003 print, books +149,900% on an $8 notional trade). Such events dominate the pooled MEAN while the MEDIAN stays negative. Both are reported; the pre-registered gate uses the mean and is evaluated as written. Thin OTC names also stretch 60 traded-day windows across many calendar months.
- SURVIVORSHIP CHANNEL MOVED, NOT CLOSED: v1 erased distressed filers at the mapping stage; v2 maps them (94% of 1.03) but Nasdaq AND Yahoo purge delisted/deregistered price histories, so the same names now exit as no-price attrition (e.g. every dropped 1.03 event carries delisting evidence). The headline remains biased UPWARD for the full filing population.

## 2026 CONFIRMATION set (SEEN — per PREREG honesty note, not a pristine holdout)

Computed by confirm_2026.py (same audit-fixed pipeline, PRIMARY observed-terminal, full eligible list, no sampling/no top-up). Full detail in results_2026.json.

- 1154 eligible → **494 analyzed**; 660 dropped (366 window_beyond_data — post-May filings whose 60-trading-day window has not elapsed by the 2026-08-31 IWM cutoff; 200 no_day0; 84 no_data; 5 series_step_artifact; 3 no_traded_rows; 2 ticker_identity_conflict). 71 dropped events carry delisting evidence. Effectively covers Jan–May 2026 filings.
- Pooled mean abnormal close[0]→close[+60]: **−21.27%** (plain t = −5.45, ticker-clustered t = −4.96 across 374 tickers, median −29.73%, n = 494). Imputed treatment identical to reported precision (9 truncated kept, 0 with in-window delisting evidence).
- By family: NT −22.3% (t −5.3, n 452); 4.02 −7.3% (n 39); 1.03 −45.0% (n 3). CONFIRMATION LEG: NEGATIVE → met.

## Full pre-registered gate — FINAL

1. In-sample pooled mean ≤ −3%: **+1.40% → NOT MET**
2. In-sample |t| ≥ 2 (plain): **0.31 → NOT MET**
3. Negative mean in ≥5 of 7 in-sample years: 5/7 → met
4. 2026 confirmation negative: −21.27% → met

**GATE: FAILED.** Per PREREG, the signal does not graduate: no guard rule goes live, no distress log ships, and (as pre-committed regardless of results) no short exposure and no options. The 2026 tension with the in-sample mean is dust-outlier structure: the in-sample MEAN is dragged positive by a handful of sub-penny OTC prints (drop the top 5 of 800 and it is ≈ −5.7%) while medians are negative everywhere — but the pre-registered mean-based gate is evaluated as written.
