# EDGAR distress v2: tradeability re-test of the frozen sets (lane A)

Computed 2026-09-02T20:11:40.607951+00:00 per tradeability_PREREG.md (commit 62d6a9d, registered before any cost-adjusted number was computed). This characterizes a signal that is DEAD for the long-only paper bot and defines a forward estimand for the distress log. It does not rescue v2's gate (results.md: GATE FAILED stands). No options, no shorting, no capital. Research output, not advice.

## Headline table (options-eligibility proxy ON: close[0] >= $3.00)

Abnormal drift = stock return anchor -> close[+60] minus the same-window IWM return, as in v2. Net-of-cost = -0.5 x drift - s x m - $1.30/$1,000, m = 0.10, c = 1, s = the pre-committed spread constant for the tier (T1 100% is untradeable by construction). All numbers are % of a $1,000 put notional; a positive net means the put made money in the delta-only model. Tiers are nested (T20 within T5 within T1).

| set | tier | anchor | treatment | n | mean abn 0->60 | t | clust t | median | % neg | s | net-of-cost mean | net t | net clust t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS 2019-25 | T1 | close[0] | PRIMARY | 122 | -10.1% | -3.31 | -3.14 | -8.0% | 61% | 100% | -5.1% | -3.35 | -3.17 |
| IS 2019-25 | T1 | close[0] | SECONDARY | 122 | -10.1% | -3.31 | -3.14 | -8.0% | 61% | 100% | -5.1% | -3.35 | -3.17 |
| IS 2019-25 | T1 | open[+1] | PRIMARY | 121 | -10.7% | -3.76 | -3.54 | -6.9% | 60% | 100% | -4.8% | -3.35 | -3.15 |
| IS 2019-25 | T1 | open[+1] | SECONDARY | 121 | -10.7% | -3.76 | -3.54 | -6.9% | 60% | 100% | -4.8% | -3.35 | -3.15 |
| IS 2019-25 | T5 | close[0] | PRIMARY | 73 | -6.4% | -1.90 | -2.00 | -5.3% | 56% | 33% | -0.2% | -0.15 | -0.15 |
| IS 2019-25 | T5 | close[0] | SECONDARY | 73 | -6.4% | -1.90 | -2.00 | -5.3% | 56% | 33% | -0.2% | -0.15 | -0.15 |
| IS 2019-25 | T5 | open[+1] | PRIMARY | 72 | -7.1% | -2.45 | -2.66 | -5.3% | 54% | 33% | +0.1% | +0.09 | +0.10 |
| IS 2019-25 | T5 | open[+1] | SECONDARY | 72 | -7.1% | -2.45 | -2.66 | -5.3% | 54% | 33% | +0.1% | +0.09 | +0.10 |
| IS 2019-25 | T20 | close[0] | PRIMARY | 40 | -6.9% | -1.38 | -1.35 | -5.9% | 60% | 17% | +1.6% | +0.65 | +0.63 |
| IS 2019-25 | T20 | close[0] | SECONDARY | 40 | -6.9% | -1.38 | -1.35 | -5.9% | 60% | 17% | +1.6% | +0.65 | +0.63 |
| IS 2019-25 | T20 | open[+1] | PRIMARY | 39 | -9.1% | -2.41 | -2.39 | -6.0% | 59% | 17% | +2.7% | +1.45 | +1.43 |
| IS 2019-25 | T20 | open[+1] | SECONDARY | 39 | -9.1% | -2.41 | -2.39 | -6.0% | 59% | 17% | +2.7% | +1.45 | +1.43 |
| C 2026 | T1 | close[0] | PRIMARY | 84 | -24.2% | -4.84 | -4.51 | -20.6% | 71% | 100% | +2.0% | +0.79 | +0.74 |
| C 2026 | T1 | close[0] | SECONDARY | 84 | -24.2% | -4.84 | -4.51 | -20.6% | 71% | 100% | +2.0% | +0.79 | +0.74 |
| C 2026 | T1 | open[+1] | PRIMARY | 83 | -23.1% | -4.74 | -4.33 | -20.0% | 71% | 100% | +1.4% | +0.58 | +0.53 |
| C 2026 | T1 | open[+1] | SECONDARY | 83 | -23.1% | -4.74 | -4.33 | -20.0% | 71% | 100% | +1.4% | +0.58 | +0.53 |
| C 2026 | T5 | close[0] | PRIMARY | 49 | -10.1% | -1.56 | -1.55 | -10.1% | 61% | 33% | +1.6% | +0.50 | +0.49 |
| C 2026 | T5 | close[0] | SECONDARY | 49 | -10.1% | -1.56 | -1.55 | -10.1% | 61% | 33% | +1.6% | +0.50 | +0.49 |
| C 2026 | T5 | open[+1] | PRIMARY | 49 | -9.9% | -1.58 | -1.53 | -8.7% | 59% | 33% | +1.5% | +0.48 | +0.47 |
| C 2026 | T5 | open[+1] | SECONDARY | 49 | -9.9% | -1.58 | -1.53 | -8.7% | 59% | 33% | +1.5% | +0.48 | +0.47 |
| C 2026 | T20 | close[0] | PRIMARY | 29 | -4.5% | -0.77 | -0.81 | -1.6% | 52% | 17% | +0.4% | +0.15 | +0.16 |
| C 2026 | T20 | close[0] | SECONDARY | 29 | -4.5% | -0.77 | -0.81 | -1.6% | 52% | 17% | +0.4% | +0.15 | +0.16 |
| C 2026 | T20 | open[+1] | PRIMARY | 29 | -4.3% | -0.79 | -0.80 | +1.8% | 48% | 17% | +0.3% | +0.11 | +0.12 |
| C 2026 | T20 | open[+1] | SECONDARY | 29 | -4.3% | -0.79 | -0.80 | +1.8% | 48% | 17% | +0.3% | +0.11 | +0.12 |

## Verdict (pre-registered read, section 6)

Cell: tier T5, anchor open[+1], PRIMARY, proxy on, s = 0.33, m = 0.10, c = 1.

- In-sample: n = 72, net mean +0.1%, t +0.09; put-side no-edge = True, stock-side no-edge = True (d_net mean -0.3%, t -0.09); agree = True -> no edge = True.
- Confirmation: n = 49, net mean +1.5%, t +0.48; put-side no-edge = True, stock-side no-edge = True (d_net mean -3.0%, t -0.48); agree = True -> no edge = True.

**VERDICT: no tradeable edge in the frozen sets** -> forward distress-log ledger kill N = 40. Nothing else changes: no deployment, no options, no shorting; v2's gate verdict is untouched.

## Data notes

- Sensitivities at the verdict cell, in-sample: s=0.33, m=0.05: +1.8% (t +1.23); s=0.33, m=0.20: -3.2% (t -2.18); s=0.82, m=0.10: -4.8% (t -3.28); proxy off (n=79): -1.0% (t -0.61).
- Sensitivities at the verdict cell, confirmation: s=0.33, m=0.05: +3.2% (t +1.01); s=0.33, m=0.20: -1.8% (t -0.57); s=0.82, m=0.10: -3.4% (t -1.07); proxy off (n=68): +5.3% (t +1.95).
- The literal brief wording (mean > -5% OR |t| < 2 on the put's net return) reads no-edge = True (in-sample) / True (confirmation); it is reported for transparency only, the pre-registered dual (put-side / stock-side) reading above is the one that binds.
- open[+1] exclusions (excluded/records, proxy on): in-sample T1 1/122, T5 1/73, T20 1/40; confirmation T1 1/84, T5 0/49, T20 0/29. Reasons across all records: in-sample no_yahoo_close_on_day0: 2, yahoo_no_symbol: 5; confirmation no_yahoo_close_on_day0: 2. Excluded tickers are listed per tier in tradeability.json (open1_exclusions). Exclusion applies to the open[+1] anchor only; the close[0] anchor uses every record.
- 'unknown' dollar_vol bucket: in-sample n = 4, confirmation n = 0; never included in any tier (numbers in tradeability.json).
- For continuity, the untiered 'all records' open[+1] PRIMARY cell: in-sample n = 793 mean abn -1.4% (t -0.34), confirmation n = 492 mean abn -20.5% (t -6.05); no spread constant is defined below T1 so its net-of-cost column uses the 100% floor and is not meaningful.
- Opens: Yahoo v8 chart API (bare Mozilla/5.0 UA, 2.5 s pacing, query1/query2 fallback); day +1 = the next traded row after day 0 in the v2 close series (zero-volume placeholder rows on OTC names are not trading days; this only moves day +1 for untiered names, plus AEAE in T1). PRICE-BASIS DEFECT: the two close sources are restated for later reverse splits inconsistently. Nasdaq-sourced v2 series fetched after the split are restated (KIDZ $461.98 on 2026-03-31 vs $30.80 traded; DBGI $72 vs $1.80; BYND $24.25 on 2026-03-16 vs $0.81 traded), and Yahoo rows are restated for some splits (FEED $28.56 on 2026-03-31 vs $2.38 traded, its 1:12 of 2026-09-01) but not others (BYND's 1:30 of 2026-08-14). Dividing a Yahoo open into a v2 close therefore produced phantom 10-50x overnight moves, so the overnight gap close[0] -> open[+1] is measured inside the Yahoo series (same basis on consecutive days) and chained onto v2's own 0->60 return; the IWM leg is treated identically (v1-cache and Yahoo IWM closes agree to 1e-7). A same-source gap >= 50x is excluded as an artifact (v2 audit-fix-D guard). dollar_vol is basis-invariant (both sources restate volume inversely) and is used verbatim.
- $3.00 proxy basis (AUDIT FIX 2026-09-02): the first build evaluated the proxy on the Yahoo day-0 close, calling it raw; FEED shows that is false and that no mechanical rule recovers the traded price from these two sources. The binding flag is now the literal pre-registered rule, v2's close[0] >= $3.00 (PREREG sections 2 and 4; no amendment was ever filed for the Yahoo basis). Two alternative bases are reported as sensitivities: Yahoo day-0 close (the first build's rule) and both-bases (eligible only if v2 AND Yahoo show >= $3.00, robust to a reverse split restated in either source). Records whose flag flips vs the binding rule, and the verdict cell under each basis: in_sample yahoo_basis: flips 2 (T5: none), T5/open[+1]/PRIMARY n=72 net +0.1% (t +0.09) | in_sample both_bases: flips 2 (T5: none), T5/open[+1]/PRIMARY n=72 net +0.1% (t +0.09) | confirmation yahoo_basis: flips 12 (T5: BYND 2026-03-16, FEED 2026-03-31), T5/open[+1]/PRIMARY n=49 net +2.3% (t +0.69) | confirmation both_bases: flips 10 (T5: BYND 2026-03-16), T5/open[+1]/PRIMARY n=48 net +1.4% (t +0.43). Records where the two sources disagree by more than 20% on the day-0 close: in-sample CDT, COSM, DTST, GAME, GPUS, IDAI, NXTT, SMXT; confirmation BYND, CDT, CSAI, DBGI, FEED, GAME, GPUS, GRML, IPW, JUNS, KIDZ, MYSZ, PFSA, SCLX, SMXT, VEEA. PAVM (in-sample T5) is restated in BOTH sources (1:15 of 2023-12-07 and 1:30 of 2026-01-02 after the event) so every basis passes it; the proxy's survivor bias (PREREG section 2) is the governing caveat.
- POST-HOC sensitivity (added by the 2026-09-02 audit, not in PREREG, cannot change the verdict line): the delta-only formula lets a long put 'lose' 0.5 x d without limit (LWLG +172% drift -> -89% of notional), while a bought put cannot lose more than premium plus costs. Flooring each event's net at -13.4% of notional in the verdict cell gives: in_sample n=72 net +0.9% (t +0.68, clust t +0.70, 8 events floored); confirmation n=49 net +4.1% (t +1.77, clust t +1.62, 8 events floored). Read against the same +5% / |t| 2 put-side rule the floored cell says no edge = True / True (in-sample / confirmation); the omitted theta (60 days of decay on a 10% premium) works the other way and is not modeled.
- Same-source overnight gaps beyond 3x either way (kept, listed for audit): in_sample: IVBT 2023-12-04 x13.79, ACUR 2024-04-03 x7.69, AMMJ 2024-11-15 x5.00; confirmation: none.
- dollar_vol is v2's field verbatim. Note the v2 code computes the MEAN of close x volume over traded rows in the 30 calendar days before filing (driftstudy.compute_event uses statistics.fmean), while the PREREG text says 'median'; no recomputation was done, per PREREG (1).
- Calibration-ticker band check (v2 definition as of 2026-09-01, Yahoo data): HIMS prereg T20 / recomputed T20 ($394.7M/day); RILY prereg T20 / recomputed T1 ($4.2M/day); HLIT prereg T5 / recomputed T20 ($21.5M/day); HUBG prereg T5 / recomputed T20 ($54.1M/day); VERI prereg T1 / recomputed T5 ($5.2M/day); BALY prereg T1 / recomputed T1 ($1.3M/day). Constants stand as pre-committed regardless.
- Options-eligibility proxy (close[0] >= $3.00) is survivor-biased and cannot see whether a chain actually traded on day 0 (PREREG section 2). Spread constants are six 2026 quotes applied to 2019-2026 events. Delta-only put model: no gamma, theta or vega. The v2 no-price attrition (upward bias) carries through unchanged; PRIMARY flat-carry biases toward zero.
- Full grid (tiers x proxy on/off x anchor x treatment x spread variant x m) is in tradeability.json under grids.
