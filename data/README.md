# data/

Everything here is derived from public SEC files. No prices are shipped.

## events.csv.gz

17,383 distress filings, 2019-01-02 to 2025-12-31, mapped to a ticker with
the point-in-time map and passed through the study's 30-day same-ticker,
same-form-family overlap filter. This is the eligible population the v2 study
sampled 800 events from and the v3 study evaluated in full (1,670 passed
v3's liquidity floor; see `study/v3/results.md` for the attrition by
reason). It is not an analyzed sample.

| column | meaning |
|---|---|
| cik | SEC Central Index Key, no leading zeros |
| adsh | accession number of the filing |
| form | NT 10-K, NT 10-Q, 8-K, 8-K/A |
| item | 4.02, 1.03, or 1.03;4.02 for 8-K forms; blank for NT forms |
| filing_date | EDGAR filing date, YYYY-MM-DD |
| ticker | symbol resolved for the filer as of the filing date |
| mapping_source | wayback (16,722), current (640), ixbrl (21) |

Counts by form: NT 10-Q 9,626; NT 10-K 5,229; 8-K [4.02] 1,851; 8-K [1.03]
641; 8-K/A [4.02] 31; 8-K/A [1.03] 5.

mapping_source tells you how much to trust the symbol. `wayback` means a
capture of company_tickers.json within 180 days of the filing listed the
link. `current` means only the live 2026-09-01 file listed it (the v1 method;
correct for issuers that never changed symbol, wrong for recycled symbols).
`ixbrl` means the symbol was read from dei:TradingSymbol on the filing's own
inline-XBRL cover page or the filer's nearest iXBRL filing within one year.

## mapping.json.gz, mapping_meta.json

The point-in-time map: 20,238 CIKs, 33,510 (cik, ticker) links. Each link is
`{"ticker", "first_seen", "last_seen"}` with YYYYMMDD capture stamps.
mapping_meta.json lists the 32 captures used (31 Wayback captures from
2018-11-06 to 2026-07-16 plus the live file on 2026-09-01). Cadence is
roughly quarterly, so a link's true start and end dates are known only to
within one capture interval; that is why lookups use a 180-day tolerance.

## pit_map.py

`lookup(cik, as_of_date)` returns the best link for a CIK on a date, or None.
`candidates(cik, as_of_date)` returns every valid link, best first. Both take
`tolerance_days` (default 180). Tie-break matches study/v2/map_events.py:
inside-window links first, then fewest days outside the window, then
shortest ticker, then alphabetical.

```
$ python3 data/pit_map.py 1000045 2020-06-30
best NICK     seen 2018-11-06 .. 2024-08-02  days_outside=0
$ python3 -m unittest data/test_pit_map.py
```

The test suite replays all 16,722 wayback-mapped rows of events.csv.gz and
requires the study's ticker every time.

## identity_conflicts.json

82 events (80 in-sample, 2 in the 2026 confirmation set) that the v2 study
dropped because the resolved symbol maps to a different CIK in the live SEC
file as of 2026-09-01. They collapse to 50 distinct (cik, ticker) pairs.
`pit_map.lookup()` sets `is_identity_conflict=True` on these pairs. The
mapping is right for its dates; it is a symbol-keyed price feed that returns
the wrong company. Verified cases from the audit: AMR (Alta Mesa Resources,
later Alpha Metallurgical), SPWR, ACIC, DFNS.

## map_summary.json

Coverage of the map against the raw filing population, by form bucket, plus
the sample counts the study drew. In-sample coverage: 1.03 94.0%, 4.02
97.2%, NT 88.5%. For 2026: 95.7%, 98.7%, 90.6%. v1's current-file method had
covered 8.8%, 45%, and 44%.

## events_2026.csv.gz

The 2026 confirmation population (1,154 rows, same columns as `events.csv.gz`):
every mapped, overlap-filtered NT 10-K/10-Q and 8-K Item 4.02/1.03 filing dated
2026-01-01 through 2026-08-31. Of these, 494 had elapsed 60-trading-day windows
and usable prices as of 2026-08-31 (see `study/v2/results_2026.json`); the rest
are listed so the drop reasons can be audited. Under v3's liquidity floor, 171
of them had a complete window and passed, with 63 more floor-passing but
pending (`study/v3/results_2026.md`). This set was SEEN before v2 was
designed and again before v3; treat it as a confirmation set, never as a
holdout.
