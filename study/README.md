# study/

The EDGAR distress-filing drift study, in the order it happened. Every file
is the record as written at the time; nothing has been edited for
publication except a one-paragraph banner at the top of
v3/results_unaudited_run1.md marking it as superseded. PREREG files were
committed before the analysis they govern.

| dir | what | verdict |
|---|---|---|
| v1/ | 500 events, today's ticker map, Nasdaq prices only | gate FAILED: mean 0->60 -2.85% (t -0.80) vs <= -3% with abs t >= 2 |
| v2/ | 800 events, point-in-time map, delisting-aware prices, same thresholds | gate FAILED: mean +1.40% (t 0.31); median -17.0%; 2026 confirmation -21.3% (t -5.5) |
| tradeability/ | v2's frozen sets re-read through a costed listed-put model | "no tradeable edge in the frozen sets" |
| v3/ | full population (17,383 eligible), liquidity floor (nominal close[0] >= $1, median dollar volume >= $100k over >= 5 traded days), median estimand, no sampling | gate PASSED, seen-data asterisk: n 1,670, median -9.75% (sign p 4.6e-35, bootstrap CI [-11.17%, -8.23%]), 6/7 years negative, 2026 confirmation median -21.72% (n 171). Audit removed a look-ahead bug: unaudited run read -12.74% on n 1,941 |

## Files

v1/: PREREG.md, results.md, results.json (per-event rows), events.csv (the
500-event sample), collect_events.py (EDGAR EFTS sweep), driftstudy.py,
holdout.py (the 2026 leg), hand_verify.py (audit spot checks).

v2/: PREREG.md, results.md, results.json.gz (800 analyzed rows, 2,084
dropped rows with reasons, 2,084 substitutions), results_2026.json (494
confirmation rows, 660 dropped rows), build_mapping.py (Wayback captures ->
data/mapping.json.gz), map_events.py (mapping, overlap filter, sample),
driftstudy.py (prices, windows, audit guards A to D), confirm_2026.py,
fetch_opens.py (open[+1] for the tradeability lane), audit_handcheck.py.

tradeability/: tradeability_PREREG.md, tradeability.md, tradeability.py,
tradeability.json.gz (the full grid: tiers x proxy x anchor x treatment x
spread x premium).

v3/: PREREG.md (registered 2026-09-02 before analysis; its honesty section
states which v2 numbers were seen), results.md (the audited in-sample run:
population, attrition, gate conditions 1 to 3, family, form, tercile and
year tables, sensitivities, and the before/after of the audit fixes),
results_2026.md (gate condition 4, same pipeline), results_unaudited_run1.md
(the pre-audit snapshot, kept because the audit's catch is the point),
gate_eval.json (the four conditions re-derived by the auditor from the
per-event JSON and checked against the results files), study.py (the
pipeline: v2's guards A to D plus the floor, the median gate, and audit fixes
E and F), splitadj.py (nominal day-0 close reconstruction from cross-vendor
split records, and the split-aware in-window artifact guard),
confirm_2026_v3.py (imports study.py; whole 2026 eligible list). The
per-event JSON for v3 (results.json, 8 MB; results_2026.json) is not
shipped; the summary numbers it produced are in gate_eval.json.

## Running it again

The scripts are pure Python 3 standard library and hit only keyless public
endpoints (EDGAR EFTS and Archives, the Wayback Machine, the Nasdaq
historical API, the Yahoo v8 chart API). They also hardcode the scratch
directory the studies ran in (a path under /private/tmp) and expect raw
response caches that are not shipped here, so a re-run needs those constants
pointed at a local directory and a full re-fetch. v3/study.py additionally
expects the v2 and v1 scratch directories as siblings of its own (for
events_eligible_all.csv, the live ticker file, and the price and EDGAR
caches) and v3/splitadj.py expects fresh Yahoo chart responses with split
records under cache/yahoo_fresh. Expect hours: the SEC asks for 10 requests
per second or less and Yahoo is paced at 2.5 to 3 seconds per symbol.
