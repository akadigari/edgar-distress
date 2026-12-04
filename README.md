# Seven public alt-data signals, pre-registered, adversarially audited: one survived, with an asterisk

**In short:** Can free public data predict stock moves? I tested sources like SEC filings, Wikipedia page views and car-safety complaints in a $10,000 paper-trading simulation. I wrote each pass/fail rule down before seeing results, and a second reviewer tried to break every result.

- **7 of 8 tests failed.** The one that passed: companies that file late or flag accounting problems with the SEC trailed small-cap stocks by a median 9.75% over the next 60 trading days (1,670 filings, 2019 to 2025). Caveat: that data had been seen in earlier tries.
- **The reviews caught 7 kinds of data errors** that would have faked a win.

The distress-filing signal this repository is named for failed its pre-registered gate twice and passed on the third registration, with an asterisk that does not come off. v1 measured a pooled 60-trading-day abnormal return of -2.85% (t -0.80, n 500) against a mean-based gate of <= -3% with |t| >= 2; v2, rebuilt on a point-in-time ticker map with delisting-aware prices and the same thresholds, measured +1.40% (t 0.31, n 800) with a median of -17.0%. v3, registered 2026-09-02 before analysis, changed two things and nothing else: a liquidity floor that defines the population (nominal day-0 close >= $1.00 and median daily dollar volume >= $100k over >= 5 traded days in the prior 30 calendar days, applied to every mapped, overlap-filtered event 2019 to 2025, no sampling) and a median estimand behind a four-condition gate. All four conditions passed: n 1,670; pooled median -9.75% vs IWM (exact sign test p 4.6e-35, 1,086 negative / 584 positive; bootstrap 95% CI [-11.17%, -8.23%]); median negative in 6 of 7 years (2020 +0.65%); 2026 confirmation under the same pipeline n 171, median -21.72% (p 4.5e-10, CI [-30.9%, -16.3%]). Four caveats travel with that pass. First, v2's medians (-17.0% in-sample, -29.7% for 2026) were seen when v3's floor and estimand were chosen, so this is a pass on seen data and cannot carry the weight of a first registration. Second, the 2026 set had already been seen twice (v1, v2) before v3 was registered; it confirms and cannot prove, and its 171 events are clustered in March and May (59 and 62). Third, 9,798 of the 17,383 eligible events had no usable price history and 1,287 of those carry delisting evidence (Form 25/15 or Item 1.03 within 90 days); a name that collapsed fast enough to lose its vendor history is invisible here, so the medians carry a residual upward bias that is quantified, not closed. Fourth, the adversarial audit of the first v3 run found a look-ahead bug: the $1 floor had been evaluated on split-adjusted vendor closes, so 271 names that collapsed and reverse-split after filing entered the population at fictitious day-0 prices (OZSC at an adjusted $30.00 against a nominal $0.006); their median return was -41.4%, and removing them moved the headline from -12.74% (n 1,941) to -9.75% (n 1,670). The unaudited run is kept at `study/v3/results_unaudited_run1.md`. The clean test is 2027+ windows, which the forward ledger is collecting. The published prior is Bartov and Konchitchki, "SEC Filings, Regulatory Deadlines, and Capital Market Consequences" (Accounting Horizons 31(4), 2017, pp. 109-131): significant negative short-window reactions when firms file Form NT, larger for filers that then miss the grace period, with continued negative drift. Read everything below against those facts.

Research output. Not advice. No real money was used at any point; see the standing note at the end.

## What this is

Between 2026-08-31 and 2026-09-02 seven public, keyless alternative-data sources were tested as trading signals for a $10,000 paper-trading simulation; the distress signal was tested three times. Each test followed the same protocol:

1. A pre-registration file (PREREG.md) committed before any result existed: hypothesis, event definition, windows, benchmark, sample rule, and a numeric deployment gate.
2. The study, in pure Python standard library, against free public endpoints.
3. An adversarial audit by a second agent with instructions to break the result: recompute from raw data, hunt for lookahead, check the sample against the pre-registered order of operations, hand-verify events end to end.
4. A verdict read off the pre-registered gate as written. If the audit found a bug, the fix was applied, the study re-run, and both numbers reported.

Seven of the eight tests failed their gates as written. The eighth, the distress signal's third registration, passed with the asterisks in paragraph one. The audits are still the useful part. They caught seven classes of defect that would each have produced a publishable false positive:

| defect | study | what it did to the headline | fix |
|---|---|---|---|
| Sampling order | EDGAR v1 | Sample drawn before price eligibility; the 500-event headline read +23%, a penny-stock tail artifact | Pre-registered order restored (eligibility, then overlap filter, then sample); corrected pooled drift -2.85% |
| Base-rate confound | NHTSA | Complaint spikes appeared to predict recalls against a pooled 80% base rate; makers' own rates run 18% to 100% | Maker-matched base rate; spikes predicted recalls at 73.8% vs 76.8%, below base |
| Wikipedia title split | fitness attention | Hoka's article was renamed twice; 11 months of DECK traffic vanished and the YoY signal read +11.2 while peers sat near -0.3 | Sum canonical plus historical titles; backtest re-run, V3 116.6% to 120.3%, no conclusion moved |
| Placeholder quotes | EDGAR v2 | Expert Market $0.0001 rows with null volume were treated as trading days and anchored day 0 | Traded-day calendar: zero-volume forward-fill rows removed before offsets are computed |
| Recycled tickers | EDGAR v2 | Symbol-keyed price lookups returned another company (Alta Mesa Resources priced with Alpha Metallurgical's closes) | Identity guard against the live SEC ticker file; 80 in-sample events dropped and listed |
| Unadjusted reverse splits | EDGAR v2, tradeability | A 1:60,000 OTC reverse split booked a phantom +3.6 million percent return; closes from two sources were restated for later splits inconsistently (10x to 50x phantom overnight gaps) | >= 50x step guard drops the event; overnight gaps measured within one source only; sub-50x splits remain a stated upward-bias risk |
| Look-ahead inside an eligibility floor | EDGAR v3 | The $1 floor was tested on split-adjusted closes, so reverse splits that came after the filing (they follow collapses) pulled 271 sub-dollar names into the population at adjusted prices of $30 to $6.4 million; headline -12.74% | Nominal day-0 close reconstructed from cross-vendor split records (`splitadj.py`); 271 events removed, headline -9.75% on n 1,670 |

Smaller catches, all recorded in the study files: 20 duplicate same-day, same-molecule openFDA events collapsed (N 64 to 58); an npm control (Amazon's aws-sdk, where SDK velocity should predict nothing) that scored a higher IC than the treatment; rate-limited npm windows that had silently zeroed two years of one series; two unmapped vehicle brands (Scion, Maserati) in the NHTSA make map; a 1:50 reverse split on a -9% day (TTOO, 45.5x, under the 50x guard) that had been booked as a +999.5% return until v3 added a split-aware in-window guard.

## Scoreboard

Rows 6 to 8 are one signal under three pre-registrations.

| # | signal | source | pre-registered gate | result | verdict |
|---|---|---|---|---|---|
| 1 | Consumer-brand attention for fitness stocks (10 tickers, 2016 to 2026) | Wikimedia pageviews | any variant beats its own equal-weight basket and survives threshold, lag, and drop-one perturbation | best variant +120% vs basket +270%; 86% of its P&L from two names | FAIL. One variant kept as a paper-only out-of-sample experiment with a pre-committed retirement test |
| 2 | SDK download acceleration as a usage-revenue nowcast (7 tickers, 190 earnings events) | npm registry | pooled Spearman IC >= 0.15 | IC 0.067; control IC 0.199 | FAIL, archived |
| 3 | Complaint-velocity z-score as a recall and return predictor (7 makers, 128 months) | NHTSA | top-minus-bottom spread <= -0.40%/month with |t| >= 2; spikes above base rate | +1.45%/month, wrong sign, a Tesla artifact (ex-TSLA -0.26%, t -0.38); 73.8% vs 76.8% base | FAIL, archived |
| 4 | Drug-shortage status flips (58 mapped events) | openFDA | mean sign-adjusted 5-day abnormal return > 0 with t >= 2, both halves agreeing | -0.18% (t -0.25); halves opposite-signed; the pipeline reproduced the two known GLP-1 cases | FAIL. Resolution leg +4.3% (t 1.87) on n = 9; a forward sample accrues under the frozen map |
| 5 | Mapped store-count velocity vs guided openings (6 brands) | OpenStreetMap via ohsome | median per-brand correlation with reported unit adds >= 0.50 before any return test | 0.189 (best brand 0.401) | FAIL at measurement validity |
| 6 | Distress-filing drift, v1 (500 events, 2019 to 2025) | SEC EDGAR | pooled 0->60 day abnormal <= -3% with |t| >= 2; 5 of 7 years negative; 2026 negative | -2.85% (t -0.80); 5/7; 2026 -23.9% | FAIL. Two survivorship channels quantified: 91% of bankruptcy filers erased by a current-day ticker map |
| 7 | Distress-filing drift, v2 (800 events, point-in-time map, delisting-aware) | SEC EDGAR, Wayback Machine | identical to v1 | +1.40% (t 0.31), median -17.0%; 5/7; 2026 confirmation -21.3% (t -5.5) | FAIL. Mean unestimable on sub-penny OTC prints; no robust estimator was pre-registered, so none may be read |
| 8 | Distress-filing drift, v3 (1,670 events, liquidity floor, median estimand, full population, no sampling) | SEC EDGAR, Wayback Machine | n >= 300; pooled median 0->60 <= -5% with sign-test p < 0.05 and bootstrap 95% CI below 0; median negative in >= 5 of 7 years; 2026 median <= -5% | -9.75% (p 4.6e-35, CI [-11.17%, -8.23%]); 6/7; 2026 -21.72% (n 171, p 4.5e-10) | PASS, seen-data asterisk. Audit removed a look-ahead bug (unaudited -12.74%, n 1,941). Pre-committed consequence: a long-only guard rule and a weekly distress log; no shorts, no options |

Full PREREG and results files: `study/` for 6 to 8, `studies/` for 1 to 5. The discovery sweep that graded 36 candidate sources down to the five in `studies/` is `studies/FINDINGS.md`, including the sources rejected as dead, crowded, or legally unclean.

## The distress signal in detail

Events: NT 10-K and NT 10-Q late-filing notices and 8-K filings carrying Item 4.02 (non-reliance on prior financials) or Item 1.03 (bankruptcy), collected from EDGAR full-text search. Day 0 is the first day on or after the filing date on which the stock actually traded. The gate metric is the stock's close[0] to close[+60 trading days] return minus IWM's over the same window. All versions report by form family, by dollar-volume tercile, and by year, with medians next to means because the cross-section is heavy-tailed.

v1 mapped filers to tickers with today's company_tickers.json, which lists only issuers that still have a ticker. That erased 91% of Item 1.03 filers, 55% of 4.02 filers, and 56% of NT filers before the study began. v2 fixed exactly that: a time-aware CIK-to-ticker map (below) lifted coverage to 94%, 97%, and 88.5%, and the price chain kept the delisting tail (series ending inside the window are carried flat, which biases toward zero). The map worked and opened the OTC swamp; the three critical audit fixes in the table above all came from it.

v2 post-fix in-sample (n 800, 2019 to 2025): pooled mean +1.40%, median -16.96%, ticker-clustered t 0.31 across 495 tickers. Dropping the top 5 of 800 events moves the mean to about -5.7%; the pre-registered gate is on the untrimmed mean and was evaluated as written. By form: NT +0.03% (n 686), 4.02 -8.60% (n 85), 1.03 +63.18% (n 29, median -12.80%). By dollar-volume tercile: small +24.57%, mid -8.22% (t -2.15), large -11.78% (t -3.56).

v2 2026 confirmation set (n 494, January to May filings, seen in v1, computed once with the audit-fixed pipeline, no sampling): pooled mean -21.27%, median -29.73%, plain t -5.45, ticker-clustered t -4.96 across 374 tickers. By family: NT -22.3% (n 452), 4.02 -7.3% (n 39), 1.03 -45.0% (n 3).

v2's post-mortem said the estimand, not the hypothesis, was the problem: the mean is unestimable on sub-penny OTC prints, and the sample was dominated by names nobody could have held. v3 is the response to that post-mortem, written down before it was run.

### v3: liquidity floor, median estimand, full population

`study/v3/PREREG.md` (registered 2026-09-02, before analysis) changes exactly two things relative to v2 and lists them. The population is every one of the 17,383 mapped, overlap-filtered events 2019-01-01 to 2025-12-31 (`data/events.csv.gz`) that survives v2's integrity guards and passes a liquidity floor at eligibility: nominal close[0] >= $1.00, and median daily dollar volume (close x volume) >= $100,000 over >= 5 traded days in [filing date - 30 calendar days, day 0). No sampling, no top-ups. The estimand is the pooled median; means, trimmed means, terciles, families and years are diagnostics and never gate. The PREREG's own honesty section states that v2's medians were seen when these choices were made, and that a pass here is therefore weaker than a first registration.

Attrition: 17,383 eligible, 1,670 in the population. 9,798 had no usable price data from either free source (1,287 with delisting evidence within 90 days: the residual upward-bias channel); 5,274 failed the floor (3,712 under $1, 1,259 under $100k/day at $1 or more, the rest with under 5 traded days; 215 with delisting evidence, legitimately outside a tradable population); 545 were dropped by the integrity guards (282 identity conflicts, 263 >= 50x steps); 96 had windows running past the data. One population event is truncated inside its window, a SPAC ticker change, carried flat.

The gate, read as written (PRIMARY observed-terminal treatment; `study/v3/gate_eval.json`):

| condition | threshold | observed | met |
|---|---|---|---|
| 1. population size | n >= 300 | 1,670 | yes |
| 2. pooled median 0->60 vs IWM | <= -5.0%, sign-test p < 0.05, bootstrap 95% CI entirely below 0 | -9.75%; p 4.63e-35 (1,086 neg / 584 pos, 0 ties); CI [-11.17%, -8.23%] (10,000 resamples, seed 42) | yes |
| 3. yearly medians | negative in >= 5 of 7 years | 6 of 7 (2020 +0.65%) | yes |
| 4. 2026 confirmation, same pipeline and floor | pooled median <= -5.0% | -21.72% (n 171; p 4.49e-10; CI [-30.89%, -16.30%]) | yes |

Diagnostics on the same 1,670 events: mean -8.13%; 10%-per-tail trimmed mean -10.43%; per-ticker collapsed (one observation per ticker, its median event return) -9.08% across 809 tickers (p 1.3e-23, CI [-10.93%, -7.37%]); close[-1] anchor -10.06%; close[+1] anchor -8.15% (1,060 neg / 610 pos, p 2.1e-28), so the median survives execution at the close after the filing day rather than on it. Within the floored population, by dollar-volume tercile: small (n 557) -13.10%, mid (557) -9.69%, large (556) -6.22%; the effect thins as liquidity rises, as it did in v2's 2026 tiers below. Of the 60-day drift, the first five trading days carry a median -1.87% and days 5 to 60 carry -7.34%.

By form family, in-sample:

| family | n | median | mean | trimmed mean | sign p |
|---|---|---|---|---|---|
| NT 10-K / NT 10-Q | 1,340 | -10.60% | -9.77% | -11.85% | 1.3e-34 |
| 8-K Item 4.02 | 313 | -6.02% | -2.51% | -5.43% | 6.7e-04 |
| 8-K Item 1.03 | 17 | +9.00% | +17.49% | +17.77% | 0.33 |

The bankruptcy family is positive. That is a selection effect of the floor, not a finding about bankruptcy: an Item 1.03 filer that still trades at $1 or more on $100k/day the day it files is a prepack or a survivor, and the other 1.03 filers in the 641-event eligible set sit in the no-price and sub-floor exclusions. n 17 is too small to read either way. By exact form: NT 10-Q -10.89% (n 746), NT 10-K -10.22% (n 594), 8-K [4.02] -5.47% (n 310), 8-K/A [4.02] -41.68% (n 3).

By year, in-sample:

| year | n | median | mean | trimmed mean | sign p |
|---|---|---|---|---|---|
| 2019 | 111 | -2.50% | -2.43% | -3.78% | 0.087 |
| 2020 | 144 | +0.65% | +8.01% | +1.74% | 0.80 |
| 2021 | 227 | -8.03% | -6.47% | -6.95% | 5.3e-04 |
| 2022 | 243 | -11.17% | -11.67% | -12.86% | 2.3e-09 |
| 2023 | 283 | -9.08% | -7.47% | -9.39% | 4.9e-05 |
| 2024 | 337 | -12.79% | -12.77% | -14.51% | 3.8e-12 |
| 2025 | 325 | -13.64% | -11.51% | -15.66% | 4.4e-16 |

2019 is inside the noise and 2020 is positive; the effect is concentrated in 2021 to 2025, and the population grows each year (111 to 325), which is a fact about who files late as much as about the market.

2026 confirmation under the v3 pipeline (`study/v3/results_2026.md`): 1,154 eligible events filed January to August, 171 with a passing floor and a complete 60-day window by 2026-08-31, 63 more floor-passing but pending. Median -21.72%, mean -20.65%, trimmed mean -23.13%, per-ticker -21.55% across 139 tickers, close[-1] anchor -23.40%. By family: NT -23.36% (n 144), 4.02 -8.47% (n 26, p 0.33), 1.03 -1.62% (n 1). By filing month: February -5.89% (n 19), March -20.63% (59), April -31.01% (27), May -23.72% (62); January and June have 3 and 1 events. 2026 was seen in v1 and v2 before v3 existed; the number confirms the sign and size of the in-sample median and proves nothing on its own.

The audit's catch is the method's proof point. The first v3 run passed all three in-sample conditions at n 1,941 and median -12.74% (p 5.8e-53, CI [-14.43%, -10.86%]). The audit found that the $1 test had been run on vendor closes that are restated for every later split: a name that collapses after filing and then reverse-splits 1:100 shows an adjusted day-0 close 100 times its nominal one. OZSC (filed 2020-11-16) sat at an adjusted $30.00 against a nominal $0.006; JAGX at an adjusted $6.4 million. That is post-day-0 information selecting exactly the collapse cases. The fix (`study/v3/splitadj.py`) reconstructs the nominal day-0 close from fresh split records, with duplicates collapsed and with splits the vendor's list omits recovered as permanent steps in the Nasdaq-to-Yahoo close ratio (COSM's 1:25 of 2022-12-16), each verified against the one-day jump in the series actually used. 271 events left, all for the sub-dollar reason, none entered; their median was -41.37% (219 negative / 52 positive). Dollar volume is split-invariant and did not move. Of the 1,670 that remain, 335 have at least one listed split after day 0 and 148 sit in [$1.00, $1.50). The same audit added the in-window split guard (TTOO), re-checked 1,662 event returns against fresh downloads (2 differ by more than 5 points: LVO, GAME), and name-matched all 809 ticker-CIK pairs against Yahoo (804 matched, 4 mismatched and listed, 1 unverifiable). The headline moved 3 points toward zero and still clears the -5% threshold; it would not clear a threshold set at v2's seen -17%, which is why the PREREG put the bar well inside the seen value rather than at it.

### Liquidity decay in v2's 2026 confirmation set

Nested tiers on v2's `dollar_vol` field (close times volume over traded rows in the 30 calendar days before the filing; the code takes the mean where the PREREG text says median, noted in `study/tradeability/tradeability.md` and not recomputed). Abnormal close[0] to close[+60] vs IWM, PRIMARY treatment.

| tier | n | mean | plain t | median |
|---|---|---|---|---|
| all analyzed | 494 | -21.3% | -5.45 | -29.7% |
| >= $1M/day | 135 | -26.8% | -6.9 | -30.1% |
| >= $5M/day | 68 | -17.7% | -3.2 | -19.5% |
| >= $20M/day | 35 | -11.8% | -2.0 | -11.7% |

The effect shrinks as liquidity rises, the sample shrinks faster, and the clustering caveats from paragraph one apply to every row.

### Tradeability: no tradeable edge in the frozen sets

`study/tradeability/` re-reads v2's two frozen sets through a costed listed-put model, pre-registered before any cost-adjusted number was computed: $1,000-notional ATM put, delta-only, premium m = 10% of notional, a per-tier round-trip spread constant calibrated from six live Cboe quotes on 2026-09-02 (33% of premium at the $5M to $20M band), $0.65 commission per side, options-eligibility proxy close[0] >= $3.00 (Cboe Rule 5.3 floor; survivor-biased, disclosed). Net-of-cost figures are percent of notional; positive means the put made money.

| set | anchor | n | mean abnormal drift | net-of-cost mean | net t |
|---|---|---|---|---|---|
| in-sample 2019 to 2025 | close[0] | 73 | -6.4% | -0.2% | -0.15 |
| in-sample 2019 to 2025 | open[+1] | 72 | -7.1% | +0.1% | +0.09 |
| 2026 confirmation | close[0] | 49 | -10.1% | +1.6% | +0.50 |
| 2026 confirmation | open[+1] | 49 | -9.9% | +1.5% | +0.48 |

The pre-registered read is the >= $5M tier, open[+1] anchor, PRIMARY treatment: in-sample +0.1% (t +0.09), confirmation +1.5% (t +0.48). Both fail to be reliably positive, so the verdict line was written as pre-committed: "no tradeable edge in the frozen sets". The one post-hoc sensitivity the audit added (flooring each event's loss at premium plus costs, since a bought put cannot lose more) reaches +4.1% (t 1.77) in the confirmation set and still reads no edge; it also omits 60 days of theta. The full grid is in `tradeability.json.gz`.

### Reconciling the v3 pass with the tradeability verdict

The two results answer different questions and both stand. v3 measures the drift a holder of the stock experiences after the filing: in the median, a name at $1 or more on $100k a day or more is 9.75 points behind IWM sixty trading days later, and 8.15 points behind if the holder does not act until the next close. Tradeability asks whether an outsider can buy that drift through a listed put in the slice liquid enough to have one (>= $5M/day, close >= $3, n 72 and 49): a 10% premium and a spread worth a third of it consume a 7 to 10 point mean drift, and the net is zero within noise. v3's own tercile table says the same thing from the other side: the large tercile of the floored population drifts -6.22% against -13.10% for the small one, and v2's 2026 tiers thin from -29.7% to -11.7% as the volume floor rises to $20M. The drift is real in the median and largest where nobody can trade it against the holder. That is why the deployment written into `study/v3/PREREG.md` before the result existed is long-only and defensive: a guard rule for the paper bot (a held ticker that files NT 10-K, NT 10-Q, or an 8-K with Item 4.02 or 1.03 is sold at the next verified close and the filing journaled) and a weekly distress log of new floor-passing filings with 60-trading-day follow-ups. No shorts, no options, no capital, regardless of results, and the forward ledger's gate and kill criteria below are unchanged by the pass.

## What else survived: a dataset and a point-in-time map

`data/events.csv.gz` holds the 17,383 distress filings from 2019-01-02 to 2025-12-31 that mapped to a ticker and passed the 30-day overlap filter: cik, accession number, form, item, filing date, ticker, and how the ticker was resolved (wayback 16,722, current 640, ixbrl 21). NT 10-Q 9,626; NT 10-K 5,229; 8-K [4.02] 1,851; 8-K [1.03] 641; 8-K/A 36. v2 sampled 800 of these; v3 evaluated all of them and kept the 1,670 that pass its floor.

`data/mapping.json.gz` is the point-in-time CIK-to-ticker map: 20,238 CIKs and 33,510 (cik, ticker) links, each with the first and last capture that listed it, built from 31 Wayback Machine captures of the SEC's company_tickers.json between 2018-11-06 and 2026-07-16 (roughly quarterly) plus the live file on 2026-09-01. Coverage against the raw filing population by form bucket is 88.5% (NT), 94.0% (Item 1.03), and 97.2% (Item 4.02) in-sample, and 90.6%, 95.7%, and 98.7% for 2026. The quarterly cadence means a link's true start and end are known to within one capture interval, which is why lookups carry a 180-day tolerance. History starts 2018-11.

`data/pit_map.py` exposes `lookup(cik, as_of_date)` and `candidates(cik, as_of_date)`, standard library only, with the same tie-break the study used; `data/test_pit_map.py` replays all 16,722 wayback-mapped events and requires the study's ticker every time. `data/identity_conflicts.json` lists the 80 in-sample events (plus 2 from 2026; 50 distinct pairs) whose symbol had been recycled to a different CIK by 2026-09-01. `lookup()` flags those pairs rather than hiding them, because the mapping is right for its dates and it is the symbol-keyed price feed that goes wrong.

```
from data.pit_map import lookup
m = lookup("1000045", "2020-06-30")   # -> NICK, seen 2018-11-06 .. 2024-08-02
m = lookup("1000045", "2025-06-30")   # -> OMCC
```

Known limits: the map only sees what company_tickers.json listed at capture time, so issuers that were never in that file (many OTC and foreign filers) are absent; the iXBRL fallback was budgeted at 400 lookups and hit 37; symbols in the file are not exchange-qualified. v3's identity audit found 55 population ticker-CIK pairs whose tickers are absent from today's file (the live-CIK guard cannot see them); all 55 were name-checked by hand.

## The forward ledger: live receipts

v2's post-mortem identified the estimand, not the hypothesis, as the problem: the historical sample is dominated by names that could not have been traded, and the survivors are a biased slice of the rest. v3 addressed the estimand on history; the ledger addresses the slice. `forward/PREREG.md` fixes a forward-only measurement, registered 2026-09-02 before the first daily run and stamped by commit hash on every row. Gate on day 0: prior-30-day median dollar volume >= $5M, close >= $3.00, and a Cboe-listed put with 45 to 120 days to expiry and a nonzero bid. Success requires mean abnormal 0->60 <= -8% with plain and clustered t <= -2, positive aggregate put P&L bought at the ask and sold at the bid with 55% of puts positive, and an open[+1] anchor within 3 points of close[0]. Kill criteria: mean > -5% at N = 40, put P&L <= 0 at N = 40, fewer than 6 gate-passing events per month for two consecutive months, any post-hoc change to any constant, and a hard stop on 2027-03-02 regardless of N. Passing produces a new pre-registration proposal, not a trade. None of these constants moved when v3 passed; the ledger's 2027 windows are also the first data v3's hypothesis has not seen.

The job runs weekdays from a private research repository; ledger rows are not mirrored here. The ledger and its results file will be published when the lane closes (N = 40 gate-passing events or 2027-03-02, whichever comes first).

## Layout

```
README.md                this write-up
LICENSE                  MIT
CITATION.cff
data/                    events.csv.gz, events_2026.csv.gz, mapping.json.gz,
                         mapping_meta.json, map_summary.json,
                         identity_conflicts.json, pit_map.py, test_pit_map.py,
                         README.md
study/                   the distress study: v1/, v2/, v3/, tradeability/
                         (PREREGs, results, code; per-event JSON for v1, v2
                         and tradeability)
studies/                 the other five signals (PREREG.md + results.md each)
                         and FINDINGS.md, the discovery sweep
forward/                 forward-ledger PREREG, code, workflow, and the pointer
                         to where the live ledger runs
```

Study code is shipped as the record it is: pure standard library, keyless public endpoints only, and constants that point at the scratch directory the studies ran in. See `study/README.md` before trying to re-run anything.

## Standing note

Nothing in this repository is investment advice or a recommendation to buy, sell, short, or hold anything. The author is not a licensed adviser. Every study here was research for a paper-trading simulation; no real money was used, and the simulation is long-only and never shorted or traded options. Seven of eight tests deployed nothing. The one pass, v3, earns exactly what its pre-registration committed to: a rule that sells a paper position when the name files a distress notice, and a log. Both went live in the paper bot on 2026-09-02, the day the audit closed. The 2026 numbers are a confirmation set that was seen before v3 was designed, with clustered filing months and repeated tickers; every in-sample figure is biased upward by no-price attrition; and the v3 medians were chosen as the estimand after v2's medians were known. Treat them as a description of a dataset, not an expected return.
