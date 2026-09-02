# Fitness-attention signal backtest — results

Period 2016-08-01..2026-08-28 (effective start 2016-08-31), $10,000 start, price returns only, weekly decisions at close, signals through prior Thursday (>=2d lag).

## Headline (full period, cost = 0)

| Strategy | Total ret | CAGR | Vol | Sharpe | MaxDD | Exposure | Trades | Hit | CAGR@10bp |
|---|---|---|---|---|---|---|---|---|---|
| V1 core7 | 24.0% | 2.2% | 5.7% | 0.41 | -10.7% | 12% | 198 | 54% | 1.8% |
| V1 all10 | 48.7% | 4.0% | 6.3% | 0.67 | -11.1% | 14% | 228 | 55% | 3.6% |
| V2 core7 | 16.2% | 1.5% | 6.5% | 0.27 | -16.1% | 12% | 67 | 51% | 1.4% |
| V2 all10 | 14.6% | 1.4% | 7.3% | 0.22 | -15.8% | 14% | 78 | 50% | 1.2% |
| V3 core7 | 120.3% | 8.2% | 11.2% | 0.76 | -22.6% | 26% | 37 | 57% | 8.2% |
| V3 all10 | 138.6% | 9.1% | 11.5% | 0.82 | -22.6% | 28% | 44 | 59% | 9.0% |
| V4 core7 | 24.4% | 2.2% | 6.3% | 0.38 | -13.1% | 11% | 66 | 52% | 2.1% |
| V4 all10 | 22.8% | 2.1% | 7.1% | 0.33 | -13.1% | 13% | 76 | 51% | 1.9% |
| SPY_buy_hold | 253.9% | 13.5% | 18.0% | 0.79 | -34.1% | 100% | — | — | — |
| EW_basket_core7 | 269.8% | 14.0% | 28.9% | 0.60 | -54.3% | 100% | — | — | — |
| EW_basket_all10 | 397.9% | 17.4% | 28.5% | 0.71 | -53.7% | 100% | — | — | — |

## Subperiods (total return %, cost = 0)

| Strategy | 2016-2019 | 2020-2021 | 2022-2023 | 2024-2026-08 |
|---|---|---|---|---|
| V1 core7 | 7.0% | 11.9% | 2.7% | 0.9% |
| V1 all10 | 7.0% | 11.8% | 3.2% | 20.9% |
| V2 core7 | 13.4% | 4.7% | -1.0% | -0.8% |
| V2 all10 | 13.4% | 5.9% | -4.0% | 0.1% |
| V3 core7 | 34.2% | 31.4% | 10.9% | 12.3% |
| V3 all10 | 34.2% | 31.4% | 10.8% | 21.5% |
| V4 core7 | 12.7% | 5.1% | 4.3% | 1.1% |
| V4 all10 | 12.7% | 6.3% | 0.9% | 2.3% |
| SPY_buy_hold | 48.1% | 46.2% | -0.5% | 62.8% |
| EW_basket_core7 | 174.0% | 78.8% | -14.0% | -12.3% |
| EW_basket_all10 | 174.0% | 81.6% | -11.3% | 12.8% |

## Per-name P&L attribution (cost = 0, incl. open marks)

- **V1 core7**: DECK: +909 (42t), NKE: +519 (26t), GRMN: +450 (31t), ONON: +415 (18t), PLNT: +231 (23t), LULU: +131 (37t), PTON: -257 (21t)
- **V1 all10**: AS: +1161 (8t), DECK: +918 (42t), LTH: +573 (10t), BIRK: +519 (13t), GRMN: +517 (31t), NKE: +502 (26t), ONON: +388 (18t), PLNT: +215 (23t), LULU: +111 (37t), PTON: -29 (20t)
- **V2 core7**: DECK: +1308 (13t), PTON: +627 (10t), NKE: +106 (5t), LULU: +48 (14t), GRMN: +25 (4t), ONON: -192 (7t), PLNT: -304 (14t)
- **V2 all10**: DECK: +1306 (13t), PTON: +626 (10t), AS: +481 (3t), NKE: +98 (5t), LULU: +51 (14t), GRMN: +27 (4t), ONON: -159 (7t), LTH: -297 (5t), PLNT: -307 (14t), BIRK: -364 (4t)
- **V3 core7**: DECK: +6897 (3t), ONON: +3489 (2t), PTON: +1825 (6t), LULU: +332 (10t), GRMN: +312 (6t), NKE: -204 (3t), PLNT: -617 (7t)
- **V3 all10**: DECK: +6897 (3t), ONON: +3523 (2t), PTON: +2459 (5t), LTH: +708 (2t), BIRK: +531 (2t), LULU: +314 (10t), GRMN: +312 (6t), NKE: -121 (3t), AS: -276 (3t), PLNT: -491 (8t)
- **V4 core7**: DECK: +1330 (13t), PTON: +1065 (10t), LULU: +131 (14t), NKE: +99 (5t), GRMN: +41 (4t), ONON: -79 (7t), PLNT: -145 (13t)
- **V4 all10**: DECK: +1327 (13t), PTON: +1070 (10t), AS: +547 (3t), LULU: +163 (13t), NKE: +92 (5t), GRMN: +45 (4t), ONON: -45 (7t), PLNT: -156 (13t), LTH: -352 (5t), BIRK: -415 (4t)

## Known limitations (from DESIGN.md)

- Universe chosen in 2026 knowing which brands survived — survivorship/selection bias overstates expectancy.
- Price returns only (no dividends) understates GRMN/NKE/SPY.
- Long-only capture of an anomaly whose published alpha is mostly short-leg.
- Wikipedia attention is one demand proxy; regime-dependent.

## Robustness (rerun 2026-09-01 on DECK-repaired data)

| Variant | Excess vs basket (pp) | 3/4 subperiod sign-stable+ | Lag+1w total ret | Robust? |
|---|---|---|---|---|
| V1_core7 | -245.83 | False | 1.54% | NO |
| V1_all10 | -349.19 | False | 10.47% | NO |
| V2_core7 | -253.62 | False | 10.58% | NO |
| V2_all10 | -383.3 | True | 7.61% | NO |
| V3_core7 | -149.46 | False | 135.09% | NO |
| V3_all10 | -259.37 | False | 176.83% | NO |
| V4_core7 | -245.39 | False | 13.45% | NO |
| V4_all10 | -375.18 | True | 10.5% | NO |

V3 core7 drop-one jackknife (full = 120.35%): −DECK: 51.15%, −PTON: 101.81%, −ONON: 109.18%, −GRMN: 114.26%, −LULU: 116.43%, −NKE: 123.46%, −PLNT: 124.31%

Verdict unchanged after the DECK title-split repair: no variant has a robust positive
edge vs its own basket. V3 remains threshold-stable, rank-stable, and improves under a
+1-week lag (slow-demand behavior), but stays DECK-concentrated (drop DECK: 120% → 51%).
The 2025-26 DECK data artifact (article renamed to 'Hoka (brand)') was found during the
live dry-run, repaired by summing all three historical titles, and the backtest re-run —
changes were small (V3 core7 116.6% → 120.3%) and no conclusion moved.
