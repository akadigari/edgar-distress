# NHTSA complaint-velocity signal — pre-registered results (run 2026-09-01)

Implements PREREG.md exactly; all thresholds fixed before analysis. Signal month m -> traded month m+2 (14-day filing-lag buffer: Z(m) usable from the 14th of m+1; every entry close is asserted to postdate availability).

## Headline

| Test | Metric | Value | Gate requirement | Pass |
|---|---|---|---|---|
| 1 (Z) | mean top2-bot2 spread | +1.45%/mo (t=+1.68, n=128) | <= -0.40% with \|t\|>=2 | NO |
| 1 (Z) | halves | H1 +2.07%, H2 +0.84% | both negative | NO |
| 1 (Z) | hit rate (spread<0) | 50.0% | reported | - |
| 2 (Z) | P(event\|Z>=2) vs base | 73.8% vs 76.8% maker-matched (pooled 80.4%; n=107 triggers) | above base rate | NO |
| 1 (S) | mean spread | +1.64%/mo (t=+2.03, n=128) | reported, not gated | - |
| 2 (S) | P(event\|S>=2) vs base | 69.7% vs 76.3% maker-matched (n=66) | reported, not gated | - |
| Gate | verdict | **ARCHIVE (return gate failed; diagnostic not above base rate)** | all of the above | NO |

## Test 1 — return test (gates deployment)

- Return months 2016-01..2026-08, n=128 (skipped for <4 eligible makers: none).
- Mean monthly top2-minus-bottom2 abnormal spread: +1.45% (std 9.77%), t = +1.68 (Newey-West lag-6 t = +1.85), hit rate (negative months) 50.0%.
- Halves: 2016-01..2021-04 mean +2.07%; 2021-05..2026-08 mean +0.84%.

### Severity variant S (reported, not gated)

- Mean spread +1.64%, t = +2.03, n=128, hit rate 43.8%, halves +2.35% / +0.92%.

### Leave-one-out (Z variant)

| Excluded | mean spread | t | n |
|---|---|---|---|
| F | +1.61% | +1.88 | 128 |
| GM | +1.47% | +1.61 | 128 |
| TSLA | -0.26% | -0.38 | 128 |
| RIVN | +1.19% | +1.42 | 128 |
| TM | +1.41% | +1.48 | 128 |
| HMC | +1.35% | +1.52 | 128 |
| STLA | +1.72% | +2.03 | 128 |

## Test 2 — recall/investigation prediction (diagnostic)

- Universe: 849 valid maker-months (signal <= 2026-05); base rate of a vehicle recall >=100k units or ODI investigation opening in m+1..m+3: 80.4%.
- Z>=2 triggers: 107; with outcome: 79 (73.8%); vs pooled base 80.4% (lift 0.92x) and maker-matched base 76.8% (lift 0.96x). Above maker-matched base rate (gate criterion): False; above pooled: False.
- Per-maker (event frequency differs wildly, so the pooled base rate is confounded by trigger composition; the maker-matched base rate weights each maker's own base rate by its trigger count):

| Maker | months | base rate | triggers | trigger hits |
|---|---|---|---|---|
| F | 136 | 100.0% | 13 | 13 |
| GM | 136 | 80.9% | 15 | 10 |
| TSLA | 136 | 53.7% | 20 | 10 |
| RIVN | 33 | 18.2% | 8 | 2 |
| TM | 136 | 81.6% | 17 | 13 |
| HMC | 136 | 88.2% | 16 | 13 |
| STLA | 136 | 93.4% | 18 | 18 |

- Lead time (days from signal-month end to first event): min 1, median 23, max 89 (n=79); month-offset counts {1: 48, 2: 22, 3: 9}.
- Severity S>=2: 66 triggers, conditional 69.7% vs maker-matched base 76.3% (pooled 80.4%), lift 0.91x matched, above base rate: False.

### Z>=2 trigger log

| Maker | Month | Z | Outcome | First event | Kind | Lead (days) |
|---|---|---|---|---|---|---|
| F | 2016-06 | 3.31 | yes | 2016-07-01 | investigation PE16008 | 1 |
| F | 2016-07 | 5.09 | yes | 2016-09-06 | recall 16V643000 | 37 |
| F | 2016-08 | 3.38 | yes | 2016-09-06 | recall 16V643000 | 6 |
| F | 2017-10 | 5.34 | yes | 2017-11-20 | investigation EA17004 | 20 |
| F | 2017-11 | 5.48 | yes | 2017-12-11 | recall 17V787000 | 11 |
| F | 2019-07 | 5.08 | yes | 2019-08-12 | recall 19V590000 | 12 |
| F | 2022-06 | 8.95 | yes | 2022-07-07 | recall 22V484000 | 7 |
| F | 2022-07 | 7.68 | yes | 2022-08-08 | investigation RQ22004 | 8 |
| F | 2022-08 | 3.99 | yes | 2022-11-15 | recall 22V842000 | 76 |
| F | 2022-09 | 2.4 | yes | 2022-11-15 | recall 22V842000 | 46 |
| F | 2023-07 | 2.14 | yes | 2023-08-17 | investigation RQ23004 | 17 |
| F | 2023-08 | 2.6 | yes | 2023-09-15 | investigation RQ23006 | 15 |
| F | 2025-07 | 4.12 | yes | 2025-08-07 | investigation PE25007 | 7 |
| GM | 2016-08 | 2.07 | yes | 2016-09-08 | recall 16V651000 | 8 |
| GM | 2017-10 | 3.93 | no | - | - | - |
| GM | 2017-11 | 3.74 | no | - | - | - |
| GM | 2019-01 | 2.87 | yes | 2019-02-01 | investigation PE19001 | 1 |
| GM | 2019-02 | 2.01 | yes | 2019-04-18 | recall 19V312000 | 49 |
| GM | 2019-03 | 2.85 | yes | 2019-04-18 | recall 19V312000 | 18 |
| GM | 2020-01 | 2.39 | no | - | - | - |
| GM | 2023-01 | 2.38 | yes | 2023-04-06 | recall 23V247000 | 65 |
| GM | 2023-07 | 4.77 | yes | 2023-09-27 | investigation PE23016 | 58 |
| GM | 2023-08 | 4.03 | yes | 2023-09-27 | investigation PE23016 | 27 |
| GM | 2025-01 | 7.17 | yes | 2025-04-24 | recall 25V274000 | 83 |
| GM | 2025-02 | 3.65 | yes | 2025-04-24 | recall 25V274000 | 55 |
| GM | 2025-03 | 2.58 | yes | 2025-04-24 | recall 25V274000 | 24 |
| GM | 2025-04 | 3.12 | no | - | - | - |
| GM | 2025-05 | 2.72 | no | - | - | - |
| TSLA | 2015-06 | 2.21 | no | - | - | - |
| TSLA | 2016-03 | 3.67 | yes | 2016-06-28 | investigation PE16007 | 89 |
| TSLA | 2016-04 | 3.49 | yes | 2016-06-28 | investigation PE16007 | 59 |
| TSLA | 2016-06 | 7.22 | no | - | - | - |
| TSLA | 2016-07 | 4.93 | no | - | - | - |
| TSLA | 2016-08 | 3.74 | no | - | - | - |
| TSLA | 2016-09 | 5.23 | no | - | - | - |
| TSLA | 2018-05 | 2.87 | no | - | - | - |
| TSLA | 2019-08 | 7.85 | yes | 2019-10-01 | investigation DP19005 | 31 |
| TSLA | 2019-09 | 4.21 | yes | 2019-10-01 | investigation DP19005 | 1 |
| TSLA | 2019-10 | 7.21 | yes | 2020-01-13 | investigation DP20001 | 74 |
| TSLA | 2019-11 | 2.66 | yes | 2020-01-13 | investigation DP20001 | 44 |
| TSLA | 2020-01 | 4.66 | no | - | - | - |
| TSLA | 2020-06 | 5.47 | no | - | - | - |
| TSLA | 2020-07 | 7.17 | no | - | - | - |
| TSLA | 2022-01 | 2.35 | yes | 2022-02-01 | recall 22V045000 | 1 |
| TSLA | 2022-02 | 26.39 | yes | 2022-04-12 | recall 22V235000 | 43 |
| TSLA | 2022-03 | 5.44 | yes | 2022-04-12 | recall 22V235000 | 12 |
| TSLA | 2023-08 | 3.68 | no | - | - | - |
| TSLA | 2024-12 | 2.49 | yes | 2025-01-06 | investigation PE24033 | 6 |
| RIVN | 2023-09 | 4.87 | no | - | - | - |
| RIVN | 2023-10 | 3.05 | no | - | - | - |
| RIVN | 2023-11 | 6.0 | no | - | - | - |
| RIVN | 2023-12 | 7.03 | no | - | - | - |
| RIVN | 2025-02 | 3.16 | no | - | - | - |
| RIVN | 2025-07 | 2.12 | yes | 2025-09-22 | investigation PE25011 | 53 |
| RIVN | 2025-10 | 3.55 | no | - | - | - |
| RIVN | 2026-04 | 2.13 | yes | 2026-05-26 | investigation PE26004 | 26 |
| TM | 2017-03 | 2.58 | yes | 2017-04-27 | recall 17V285000 | 27 |
| TM | 2017-04 | 2.04 | no | - | - | - |
| TM | 2017-08 | 3.98 | yes | 2017-10-18 | recall 17V657000 | 48 |
| TM | 2020-01 | 2.6 | no | - | - | - |
| TM | 2022-09 | 2.27 | no | - | - | - |
| TM | 2023-08 | 2.42 | yes | 2023-10-26 | recall 23V720000 | 56 |
| TM | 2023-09 | 2.02 | yes | 2023-10-26 | recall 23V720000 | 26 |
| TM | 2024-05 | 2.72 | yes | 2024-06-20 | recall 24V461000 | 20 |
| TM | 2024-06 | 2.56 | yes | 2024-09-20 | recall 24V708000 | 82 |
| TM | 2024-07 | 3.07 | yes | 2024-09-20 | recall 24V708000 | 51 |
| TM | 2024-08 | 2.46 | yes | 2024-09-20 | recall 24V708000 | 20 |
| TM | 2025-05 | 2.18 | no | - | - | - |
| TM | 2025-08 | 2.23 | yes | 2025-09-11 | recall 25V595000 | 11 |
| TM | 2025-09 | 2.25 | yes | 2025-10-01 | recall 25V657000 | 1 |
| TM | 2025-11 | 2.0 | yes | 2026-01-23 | recall 26V038000 | 54 |
| TM | 2025-12 | 4.3 | yes | 2026-01-23 | recall 26V038000 | 23 |
| TM | 2026-01 | 4.84 | yes | 2026-03-05 | recall 26V128000 | 33 |
| HMC | 2016-07 | 11.25 | yes | 2016-10-11 | recall 16V725000 | 72 |
| HMC | 2016-08 | 9.23 | yes | 2016-10-11 | recall 16V725000 | 41 |
| HMC | 2017-12 | 5.18 | yes | 2018-01-09 | recall 18V042000 | 9 |
| HMC | 2018-01 | 2.59 | yes | 2018-03-13 | recall 18V170000 | 41 |
| HMC | 2018-10 | 2.52 | yes | 2018-11-09 | recall 18V795000 | 9 |
| HMC | 2022-02 | 3.79 | no | - | - | - |
| HMC | 2022-03 | 2.05 | yes | 2022-06-03 | investigation PE22005 | 64 |
| HMC | 2022-06 | 2.62 | no | - | - | - |
| HMC | 2022-07 | 2.0 | no | - | - | - |
| HMC | 2023-08 | 3.41 | yes | 2023-10-19 | recall 23V704000 | 49 |
| HMC | 2023-12 | 2.74 | yes | 2024-02-01 | recall 24V064000 | 32 |
| HMC | 2024-01 | 4.92 | yes | 2024-02-01 | recall 24V064000 | 1 |
| HMC | 2024-02 | 2.4 | yes | 2024-03-07 | investigation PE24008 | 7 |
| HMC | 2025-01 | 4.67 | yes | 2025-02-11 | investigation EA25003 | 11 |
| HMC | 2026-03 | 3.86 | yes | 2026-04-09 | recall 26V227000 | 9 |
| HMC | 2026-04 | 2.71 | yes | 2026-06-04 | recall 26V365000 | 35 |
| STLA | 2015-03 | 2.79 | yes | 2015-04-17 | investigation DP15003 | 17 |
| STLA | 2015-07 | 5.53 | yes | 2015-08-12 | recall 15V509000 | 12 |
| STLA | 2015-08 | 4.79 | yes | 2015-10-19 | recall 15V673000 | 49 |
| STLA | 2018-10 | 2.24 | yes | 2018-11-16 | investigation DP18004 | 16 |
| STLA | 2018-11 | 3.57 | yes | 2018-12-17 | investigation PE18016 | 17 |
| STLA | 2019-01 | 2.12 | yes | 2019-02-05 | recall 19V067000 | 5 |
| STLA | 2019-03 | 2.37 | yes | 2019-04-11 | recall 19V293000 | 11 |
| STLA | 2019-07 | 2.56 | yes | 2019-09-09 | investigation PE19014 | 40 |
| STLA | 2019-08 | 2.2 | yes | 2019-09-09 | investigation PE19014 | 9 |
| STLA | 2019-09 | 2.17 | yes | 2019-10-24 | recall 19V757000 | 24 |
| STLA | 2022-08 | 4.71 | yes | 2022-11-10 | recall 22V835000 | 71 |
| STLA | 2022-12 | 2.28 | yes | 2023-01-27 | investigation DP22005 | 27 |
| STLA | 2023-01 | 3.79 | yes | 2023-02-09 | recall 23V060000 | 9 |
| STLA | 2023-02 | 2.54 | yes | 2023-03-17 | investigation EA23001 | 17 |
| STLA | 2023-03 | 2.21 | yes | 2023-04-13 | recall 23V265000 | 13 |
| STLA | 2023-08 | 4.12 | yes | 2023-09-28 | recall 23V654000 | 28 |
| STLA | 2025-09 | 2.95 | yes | 2025-10-09 | recall 25V674000 | 9 |
| STLA | 2025-10 | 6.76 | yes | 2025-11-06 | recall 25V766000 | 6 |

## Gate (pre-committed)

- mean spread <= -0.40%: False (+1.45%)
- |t| >= 2: False (t = +1.68)
- both halves negative: False
- diagnostic above base rate: False
- **Gate passed: False — ARCHIVE (return gate failed; diagnostic not above base rate)**

## Notes

- Benchmark is EW of makers with returns each month (RIVN enters 2021-12); the EW term cancels in the long-short spread, so this choice does not affect Test 1.
- Makers need 13 months of complaint history and nonzero baseline std for a valid Z (RIVN first valid signal month 2023-09).
- Qualifying recalls restricted to recall_type Vehicle (PREREG says '>=100k vehicles'; excludes e.g. Honda equipment/motorcycle campaigns).
- Known limitations per PREREG: reflexivity/attention cascades not modeled; 7-name cross-section is weak; DATEA backdating risk mitigated only by the 14-day buffer (audit: DATEA != LDATE on only 0.05% of in-window rows).
- 2026-09-01 audit fixes: SCION->TM and MASERATI->STLA added to the complaint/investigation make map (1,520 + 281 complaints over 2014-2026, previously dropped); Maserati North America added to the recall map; Test-2 gate diagnostic switched from pooled to maker-matched base rate (both fail).
