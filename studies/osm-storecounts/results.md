# OSM store-count velocity — pre-registered study results

Run 2026-09-01 against PREREG.md (registered before analysis; all thresholds fixed ex-ante).

## Verdict

**FAIL — do not deploy (validity failed; spread < +1.5%; |t| < 2; not positive in both halves)**

## Headline

| Metric | Value | Bar | Pass |
|---|---:|---:|:---:|
| Validity: median per-brand corr | 0.189 | >= 0.50 | no |
| corr CAVA (n=12) | 0.401 | — | — |
| corr BROS (n=19) | 0.341 | — | — |
| corr WING (n=29) | 0.314 | — | — |
| corr SG (n=18) | -0.177 | — | — |
| corr SHAK (n=28) | 0.064 | — | — |
| corr PLNT (n=29) | -0.165 | — | — |
| Return events used (long+avoid) | 111 | >= 40 for deploy | YES |
| Long bucket n / mean abn ret | 0 / n/a | — | — |
| Avoid bucket n / mean abn ret | 111 / 1.84% | — | — |
| Long-minus-avoid spread | n/a | >= +1.50% | no |
| Welch t-stat | n/a | \|t\| >= 2 | no |
| Half 1 spread (n=55) | n/a | > 0 | no |
| Half 2 spread (n=56) | n/a | > 0 | no |

## Import-event flags (excluded from both tests)

- CAVA: 2021Q4
- BROS: 2019Q1
- WING: 2019Q1
- SG: 2020Q2, 2021Q4
- SHAK: 2019Q1, 2019Q2
- PLNT: 2019Q1

## Return test detail

- Signals computed: 111 (long 0 / middle 0 / avoid 111); events used (long+avoid): 111
- Skipped brand-quarters: {"flagged": 0, "no_deflated_adds": 0, "no_trailing_reported": 74, "nonpositive_trailing": 0, "no_event_date": 1, "no_prices": 0}
- Long mean abnormal: n/a; Avoid mean abnormal: 1.84%; Spread: n/a; t: n/a
- Half 1: n=55 (long 0 / avoid 55), spread n/a
- Half 2: n=56 (long 0 / avoid 56), spread n/a

## Diagnostic (NOT pre-registered — excluded from the gate)

The literal pre-registered signal (deflated OSM adds / reported adds) is degenerate: deflated counts are in 2019Q1-equivalent units (~10x below raw by 2026) and OSM covers only ~55-90% of true stores, so every signal lands below the 0.8 avoid threshold and no long bucket exists. A scale-free variant (annualized deflated-OSM growth RATE / trailing reported growth RATE, same thresholds/window/exclusions) is reported here only as a diagnostic:

- Signals: 111 (long 50 / middle 23 / avoid 38); used 88
- Long mean abn: -0.98%; Avoid mean abn: 4.22%; Spread: -5.20%; t: -1.98
- Half 1: n=44 (long 22 / avoid 22), spread 0.38%
- Half 2: n=44 (long 28 / avoid 16), spread -10.52%

## Per-brand OSM vs reported comparison

| Ticker | Quarter | OSM raw | OSM raw adds | OSM defl adds | Reported units | Reported adds | Import flag |
|---|---|---:|---:|---:|---:|---:|:---:|
| CAVA | 2021Q4 | 16 | 16 | 2.1 |  |  | FLAG |
| CAVA | 2022Q1 | 42 | 26 | 3.3 |  |  |  |
| CAVA | 2022Q2 | 69 | 27 | 3.3 |  |  |  |
| CAVA | 2022Q3 | 77 | 8 | 0.8 |  |  |  |
| CAVA | 2022Q4 | 85 | 8 | 0.8 |  |  |  |
| CAVA | 2023Q1 | 94 | 9 | 1.0 |  |  |  |
| CAVA | 2023Q2 | 107 | 13 | 1.5 | 279 |  |  |
| CAVA | 2023Q3 | 113 | 6 | 0.6 | 290 | 11 |  |
| CAVA | 2023Q4 | 124 | 11 | 0.9 | 309 | 19 |  |
| CAVA | 2024Q1 | 127 | 3 | -0.0 | 323 | 14 |  |
| CAVA | 2024Q2 | 137 | 10 | 0.9 | 341 | 18 |  |
| CAVA | 2024Q3 | 147 | 10 | 0.9 | 352 | 11 |  |
| CAVA | 2024Q4 | 165 | 18 | 1.3 | 367 | 15 |  |
| CAVA | 2025Q1 | 176 | 11 | 1.1 | 382 | 15 |  |
| CAVA | 2025Q2 | 185 | 9 | 0.8 | 398 | 16 |  |
| CAVA | 2025Q3 | 202 | 17 | 1.7 | 415 | 17 |  |
| CAVA | 2025Q4 | 213 | 11 | 1.1 | 439 | 24 |  |
| CAVA | 2026Q1 | 228 | 15 | 1.4 | 459 | 20 |  |
| CAVA | 2026Q2 | 244 | 16 | 1.5 | 476 | 17 |  |
| BROS | 2019Q1 | 145 | 145 | 145.0 |  |  | FLAG |
| BROS | 2019Q2 | 159 | 14 | -88.0 |  |  |  |
| BROS | 2019Q3 | 172 | 13 | -16.8 |  |  |  |
| BROS | 2019Q4 | 181 | 9 | -8.6 |  |  |  |
| BROS | 2020Q1 | 198 | 17 | 0.7 |  |  |  |
| BROS | 2020Q2 | 206 | 8 | 0.4 |  |  |  |
| BROS | 2020Q3 | 215 | 9 | 0.2 |  |  |  |
| BROS | 2020Q4 | 229 | 14 | 1.0 |  |  |  |
| BROS | 2021Q1 | 239 | 10 | 0.2 |  |  |  |
| BROS | 2021Q2 | 254 | 15 | 1.6 |  |  |  |
| BROS | 2021Q3 | 266 | 12 | 0.9 | 503 |  |  |
| BROS | 2021Q4 | 287 | 21 | 1.7 | 538 | 35 |  |
| BROS | 2022Q1 | 295 | 8 | 0.1 | 572 | 34 |  |
| BROS | 2022Q2 | 304 | 9 | 0.4 | 603 | 31 |  |
| BROS | 2022Q3 | 326 | 22 | 2.0 | 641 | 38 |  |
| BROS | 2022Q4 | 345 | 19 | 1.4 | 671 | 30 |  |
| BROS | 2023Q1 | 354 | 9 | 0.6 | 716 | 45 |  |
| BROS | 2023Q2 | 372 | 18 | 1.8 | 754 | 38 |  |
| BROS | 2023Q3 | 389 | 17 | 1.5 | 794 | 40 |  |
| BROS | 2023Q4 | 408 | 19 | 1.1 | 831 | 37 |  |
| BROS | 2024Q1 | 430 | 22 | 1.3 | 876 | 45 |  |
| BROS | 2024Q2 | 503 | 73 | 7.2 | 912 | 36 |  |
| BROS | 2024Q3 | 528 | 25 | 2.1 | 950 | 38 |  |
| BROS | 2024Q4 | 547 | 19 | -0.3 | 982 | 32 |  |
| BROS | 2025Q1 | 573 | 26 | 2.4 | 1012 | 30 |  |
| BROS | 2025Q2 | 598 | 25 | 2.2 | 1043 | 31 |  |
| BROS | 2025Q3 | 621 | 23 | 2.1 | 1081 | 38 |  |
| BROS | 2025Q4 | 666 | 45 | 4.5 | 1136 | 55 |  |
| BROS | 2026Q1 | 690 | 24 | 2.0 | 1177 | 41 |  |
| BROS | 2026Q2 | 732 | 42 | 3.8 | 1225 | 48 |  |
| WING | 2018Q4 | 1 |  |  |  |  |  |
| WING | 2019Q1 | 110 | 109 | 104.0 | 1273 |  | FLAG |
| WING | 2019Q2 | 183 | 73 | -44.4 | 1303 | 30 |  |
| WING | 2019Q3 | 221 | 38 | -14.0 | 1340 | 37 |  |
| WING | 2019Q4 | 246 | 25 | -8.7 | 1385 | 45 |  |
| WING | 2020Q1 | 267 | 21 | 0.6 | 1413 | 28 |  |
| WING | 2020Q2 | 280 | 13 | 0.9 | 1436 | 23 |  |
| WING | 2020Q3 | 303 | 23 | 1.9 | 1479 | 43 |  |
| WING | 2020Q4 | 333 | 30 | 2.9 | 1538 | 59 |  |
| WING | 2021Q1 | 355 | 22 | 1.3 | 1579 | 41 |  |
| WING | 2021Q2 | 369 | 14 | 1.2 | 1624 | 45 |  |
| WING | 2021Q3 | 395 | 26 | 2.5 | 1673 | 49 |  |
| WING | 2021Q4 | 422 | 27 | 2.0 | 1731 | 58 |  |
| WING | 2022Q1 | 449 | 27 | 2.1 | 1791 | 60 |  |
| WING | 2022Q2 | 471 | 22 | 1.6 | 1858 | 67 |  |
| WING | 2022Q3 | 495 | 24 | 1.9 | 1898 | 40 |  |
| WING | 2022Q4 | 529 | 34 | 2.7 | 1959 | 61 |  |
| WING | 2023Q1 | 552 | 23 | 2.1 | 1996 | 37 |  |
| WING | 2023Q2 | 579 | 27 | 2.7 | 2046 | 50 |  |
| WING | 2023Q3 | 606 | 27 | 2.4 | 2099 | 53 |  |
| WING | 2023Q4 | 644 | 38 | 2.6 | 2214 | 115 |  |
| WING | 2024Q1 | 671 | 27 | 1.2 | 2279 | 65 |  |
| WING | 2024Q2 | 969 | 298 | 31.5 | 2352 | 73 |  |
| WING | 2024Q3 | 1040 | 71 | 6.5 | 2458 | 106 |  |
| WING | 2024Q4 | 1075 | 35 | -0.8 | 2563 | 105 |  |
| WING | 2025Q1 | 1105 | 30 | 2.6 | 2689 | 126 |  |
| WING | 2025Q2 | 1138 | 33 | 2.6 | 2818 | 129 |  |
| WING | 2025Q3 | 1177 | 39 | 3.5 | 2932 | 114 |  |
| WING | 2025Q4 | 1215 | 38 | 3.6 | 3056 | 124 |  |
| WING | 2026Q1 | 1257 | 42 | 3.5 | 3153 | 97 |  |
| WING | 2026Q2 | 1303 | 46 | 3.8 | 3255 | 102 |  |
| SG | 2020Q2 | 1 | 1 | 0.2 |  |  | FLAG |
| SG | 2020Q3 | 1 | 0 | -0.0 |  |  |  |
| SG | 2020Q4 | 1 | 0 | -0.0 |  |  |  |
| SG | 2021Q1 | 2 | 1 | 0.1 |  |  |  |
| SG | 2021Q2 | 2 | 0 | -0.0 |  |  |  |
| SG | 2021Q3 | 2 | 0 | -0.0 |  |  |  |
| SG | 2021Q4 | 39 | 37 | 4.9 | 150 |  | FLAG |
| SG | 2022Q1 | 51 | 12 | 1.4 | 158 | 8 |  |
| SG | 2022Q2 | 63 | 12 | 1.4 | 166 | 8 |  |
| SG | 2022Q3 | 68 | 5 | 0.5 | 176 | 10 |  |
| SG | 2022Q4 | 73 | 5 | 0.4 | 186 | 10 |  |
| SG | 2023Q1 | 81 | 8 | 0.9 | 195 | 9 |  |
| SG | 2023Q2 | 86 | 5 | 0.5 | 205 | 10 |  |
| SG | 2023Q3 | 91 | 5 | 0.5 | 220 | 15 |  |
| SG | 2023Q4 | 99 | 8 | 0.7 | 221 | 1 |  |
| SG | 2024Q1 | 112 | 13 | 1.2 | 227 | 6 |  |
| SG | 2024Q2 | 122 | 10 | 0.9 | 231 | 4 |  |
| SG | 2024Q3 | 128 | 6 | 0.5 | 236 | 5 |  |
| SG | 2024Q4 | 134 | 6 | 0.1 | 246 | 10 |  |
| SG | 2025Q1 | 141 | 7 | 0.7 | 251 | 5 |  |
| SG | 2025Q2 | 145 | 4 | 0.3 | 260 | 9 |  |
| SG | 2025Q3 | 151 | 6 | 0.6 | 266 | 6 |  |
| SG | 2025Q4 | 157 | 6 | 0.6 | 281 | 15 |  |
| SG | 2026Q1 | 162 | 5 | 0.4 | 285 | 4 |  |
| SG | 2026Q2 | 169 | 7 | 0.6 | 287 | 2 |  |
| SHAK | 2018Q4 | 1 |  |  |  |  |  |
| SHAK | 2019Q1 | 8 | 7 | 2.0 | 218 |  | FLAG |
| SHAK | 2019Q2 | 59 | 51 | 13.2 | 237 | 19 | FLAG |
| SHAK | 2019Q3 | 73 | 14 | -4.1 | 254 | 17 |  |
| SHAK | 2019Q4 | 82 | 9 | -2.8 | 275 | 21 |  |
| SHAK | 2020Q1 | 87 | 5 | -0.1 | 287 | 12 |  |
| SHAK | 2020Q2 | 94 | 7 | 0.7 | 292 | 5 |  |
| SHAK | 2020Q3 | 98 | 4 | 0.1 | 298 | 6 |  |
| SHAK | 2020Q4 | 107 | 9 | 0.8 | 311 | 13 |  |
| SHAK | 2021Q1 | 119 | 12 | 1.1 | 321 | 10 |  |
| SHAK | 2021Q2 | 127 | 8 | 0.9 | 339 | 18 |  |
| SHAK | 2021Q3 | 132 | 5 | 0.3 | 350 | 11 |  |
| SHAK | 2021Q4 | 142 | 10 | 0.8 | 369 | 19 |  |
| SHAK | 2022Q1 | 147 | 5 | 0.2 | 382 | 13 |  |
| SHAK | 2022Q2 | 154 | 7 | 0.5 | 395 | 13 |  |
| SHAK | 2022Q3 | 164 | 10 | 0.9 | 402 | 7 |  |
| SHAK | 2022Q4 | 170 | 6 | 0.3 | 436 | 34 |  |
| SHAK | 2023Q1 | 181 | 11 | 1.1 | 449 | 13 |  |
| SHAK | 2023Q2 | 195 | 14 | 1.5 | 471 | 22 |  |
| SHAK | 2023Q3 | 203 | 8 | 0.7 | 495 | 24 |  |
| SHAK | 2023Q4 | 213 | 10 | 0.6 | 518 | 23 |  |
| SHAK | 2024Q1 | 214 | 1 | -0.5 | 525 | 7 |  |
| SHAK | 2024Q2 | 227 | 13 | 1.0 | 547 | 22 |  |
| SHAK | 2024Q3 | 235 | 8 | 0.6 | 552 | 5 |  |
| SHAK | 2024Q4 | 253 | 18 | 0.9 | 579 | 27 |  |
| SHAK | 2025Q1 | 264 | 11 | 1.0 | 589 | 10 |  |
| SHAK | 2025Q2 | 274 | 10 | 0.9 | 610 | 21 |  |
| SHAK | 2025Q3 | 292 | 18 | 1.7 | 630 | 20 |  |
| SHAK | 2025Q4 | 301 | 9 | 0.9 | 659 | 29 |  |
| SHAK | 2026Q1 | 319 | 18 | 1.6 | 679 | 20 |  |
| SHAK | 2026Q2 | 335 | 16 | 1.4 | 703 | 24 |  |
| PLNT | 2018Q4 | 5 |  |  |  |  |  |
| PLNT | 2019Q1 | 141 | 136 | 111.1 | 1806 |  | FLAG |
| PLNT | 2019Q2 | 249 | 108 | -51.7 | 1859 | 53 |  |
| PLNT | 2019Q3 | 352 | 103 | -7.0 | 1899 | 40 |  |
| PLNT | 2019Q4 | 457 | 105 | -2.5 | 2001 | 102 |  |
| PLNT | 2020Q1 | 533 | 76 | 7.1 | 2039 | 38 |  |
| PLNT | 2020Q2 | 564 | 31 | 2.6 | 2059 | 20 |  |
| PLNT | 2020Q3 | 611 | 47 | 4.0 | 2086 | 27 |  |
| PLNT | 2020Q4 | 662 | 51 | 4.4 | 2124 | 38 |  |
| PLNT | 2021Q1 | 707 | 45 | 2.8 | 2146 | 22 |  |
| PLNT | 2021Q2 | 725 | 18 | 0.9 | 2170 | 24 |  |
| PLNT | 2021Q3 | 770 | 45 | 4.0 | 2193 | 23 |  |
| PLNT | 2021Q4 | 835 | 65 | 5.5 | 2254 | 61 |  |
| PLNT | 2022Q1 | 881 | 46 | 3.2 | 2291 | 37 |  |
| PLNT | 2022Q2 | 910 | 29 | 1.4 | 2324 | 33 |  |
| PLNT | 2022Q3 | 940 | 30 | 1.5 | 2353 | 29 |  |
| PLNT | 2022Q4 | 977 | 37 | 1.8 | 2410 | 57 |  |
| PLNT | 2023Q1 | 1015 | 38 | 3.3 | 2446 | 36 |  |
| PLNT | 2023Q2 | 1047 | 32 | 2.8 | 2472 | 26 |  |
| PLNT | 2023Q3 | 1097 | 50 | 4.4 | 2498 | 26 |  |
| PLNT | 2023Q4 | 1143 | 46 | 2.2 | 2575 | 77 |  |
| PLNT | 2024Q1 | 1175 | 32 | 0.3 | 2599 | 24 |  |
| PLNT | 2024Q2 | 1222 | 47 | 2.9 | 2617 | 18 |  |
| PLNT | 2024Q3 | 1249 | 27 | 1.4 | 2637 | 20 |  |
| PLNT | 2024Q4 | 1293 | 44 | -0.8 | 2722 | 85 |  |
| PLNT | 2025Q1 | 1345 | 52 | 4.8 | 2741 | 19 |  |
| PLNT | 2025Q2 | 1383 | 38 | 3.0 | 2762 | 21 |  |
| PLNT | 2025Q3 | 1420 | 37 | 3.2 | 2795 | 33 |  |
| PLNT | 2025Q4 | 1471 | 51 | 4.9 | 2896 | 101 |  |
| PLNT | 2026Q1 | 1512 | 41 | 3.2 | 2909 | 13 |  |
| PLNT | 2026Q2 | 1570 | 58 | 4.9 | 2930 | 21 |  |

## Method notes / deviations

- OSM counts via ohsome (OSHDB full history) after Overpass-attic infeasibility on public infrastructure; cross-validated 7/7 exact matches on all fetched Overpass attic cells (6 at the original run + SHAK 2019-07-01 fetched in audit; see data/osm_counts_sources.json).
- Attic timestamp YYYY-MM-01 taken as quarter-end state of the preceding quarter; deflator base = attic 2019-04-01 (2019Q1=1).
- 2019-01-01 counts near zero for all brands (brand:wikidata tag adoption ramp) — early quarters largely removed by the pre-registered import flag and missing reported history.
- Audit check (tag-schema undercount, ohsome name-based vs brand:wikidata, SHAK US bbox): 2019-01 name 67 vs tag 1; 2019-04 71 vs 8; 2019-07 76 vs 59; 2020-01 98 vs 82; 2022-07 158 vs 154; 2026-07 351 vs 335. Undercount is severe only in the 2019 tag-adoption ramp (quarters the import flag excludes) and <=7% from 2020 on — validity FAIL is not an early-quarter semantics artifact (raw: data/raw_overpass/ohsome_nameShakeShack.json).
- Sensitivity: WING 2024Q2 (raw add 298) narrowly escapes the literal import flag (3x trailing max = 327, set by the flagged 2019Q1 ramp add of 109) despite looking like a bulk-tagging event. WING validity corr with the quarter: 0.314; excluding it: 0.356 (n=28). The rule was applied as literally registered.
