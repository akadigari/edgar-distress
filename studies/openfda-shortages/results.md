# openFDA drug-shortage event study — results (PREREG.md, run 2026-09-01; audited + re-run same day)

## Verdict: ARCHIVE (gate failed mechanically)

N = 58 mapped, sign-predicted, day-precision events ≥ 30, so the
"insufficient history" branch does NOT apply. But mean sign-adjusted y1 is
**-0.18% (t = -0.25)** — not positive, |t| < 2, and the chronological halves
disagree (first half -1.68%, second half +1.33%). Three of the four gate
conditions fail. The GLP-1 pipeline validation PASSED (both known cases
reproduce the documented HIMS-negative reaction), so this is a real negative
result, not a broken pipeline.

## Audit fixes applied (2026-09-01, before this final run)

1. **Duplicate same-day/same-molecule observations collapsed.** Multiple
   formulations of one molecule posted or resolved the same day (e.g. three
   Baxter IV-fluid entries on 2024-10-11, two lisdexamfetamine forms on
   2023-07-14) carried identical ticker links and identical returns but were
   counted as independent events, mechanically inflating |t|. 20 duplicate
   observations collapsed overall; primary N 64 → 58. Direction of every
   headline number is unchanged.
2. **Overlap-clustered robustness t added (reported, not gated).** Distinct
   events sharing a ticker with overlapping y1 windows are cross-sectionally
   correlated; clustering them (47 clusters) gives mean -0.04%, t = -0.05 —
   even weaker than the event-level t, so the archive verdict is robust to
   the correlation concern.
3. Hand-verification of 3 events end-to-end (independent fresh price fetch +
   raw-feed date checks) reproduced the pipeline's y1 values to 6 decimals;
   resolution `update_date` dating was checked against snapshot
   `update_type` fields (all Resolved records are "Revised", never
   "Reverified") and the semaglutide FDA announcement — no lookahead found.

## Headline table (primary = high+medium confidence events, event-level, abnormal vs XLV)

| Sample                              |  N | mean sign-adj y1 | t (y1) | mean sign-adj y2 | t (y2) |
|-------------------------------------|---:|-----------------:|-------:|-----------------:|-------:|
| Pooled (primary)                    | 58 |          -0.18%  |  -0.25 |          +0.91%  |   0.55 |
| Starts                              | 49 |          -0.99%  |  -1.51 |          +2.08%  |   1.34 |
| Resolutions                         |  9 |          +4.27%  |   1.87 |          -7.12%  |  -0.96 |
| First half (2016-08 → 2022-10)      | 29 |          -1.68%  |  -1.81 |               —  |     —  |
| Second half (2022-10 → 2026-08)     | 29 |          +1.33%  |   1.35 |               —  |     —  |
| Overlap-clustered (robustness)      | 47 |          -0.04%  |  -0.05 |               —  |     —  |
| Low-confidence (y2 horizon only)    | 37 |          +0.01%  |   0.01 |               —  |     —  |

y1 = close[-1] → close[+5]; y2 = close[+5] → close[+65]; trading days on the
XLV calendar; event day = first trading day on/after the event date.

## GLP-1 known-case validation (required; PASSED)

| Case                               | HIMS abnormal y1 | Required   | Result |
|------------------------------------|-----------------:|------------|--------|
| Tirzepatide resolution 2024-10-02  |          -3.09%  | negative   | PASS   |
| Semaglutide resolution 2025-02-21  |         -33.27%  | negative   | PASS   |

(Semaglutide: HIMS $66.41 → $45.09 over the window — the documented crash.
Both event dates match the FDA's public resolution announcements.)

## What the gate result actually says

- The **start** leg (49 of 58 primary events) drives the failure: slightly
  negative at ±5 days, weakly positive only at the slow y2 horizon
  (+2.1%, t = 1.3 — not significant, reported, not gated).
- The **resolution** leg — the leg the GLP-1 mechanism validates — is
  directionally right (+4.3% mean y1, t = 1.87) but has only **9**
  day-precision events, all 2025-2026. On its own it is deep in
  "insufficient history" territory (N < 30). The pre-committed gate pools
  both legs, so the verdict is archive; the honest footnote is that the
  resolution leg was never really testable with reconstructed history and
  the daily archiver snapshots (archive/data/openfda_shortages/) remain the
  only way to accumulate a clean forward sample under the same frozen map.
- Resolutions also show y1/y2 sign reversal (initial move partly retraces
  by +65d), consistent with an announcement-day jump, not a slow drift.

## Reconstruction coverage (why N = 58, honestly)

- 466 events total (240 starts / 226 resolutions). Only 127 carry
  high/medium confidence day-precision dates; low-confidence events carry
  Wayback snapshot-artifact dates (weeks-to-months of error) and were
  excluded from the ±5-day primary test, used only at the y2 horizon.
- Of the 127 precise events, 64 mapped to a nonzero-sign ticker link and
  had a computable y1; collapsing same-day same-molecule duplicates leaves
  **58 distinct market events: 49 starts + 9 resolutions**.
- Losses: 342/466 events matched no frozen-map molecule (map covers 37
  revenue-material molecules by design; unmapped events logged, not
  traded); 2 matched only no-view (sign 0) links; 4 pre-2016-09 events are
  unpriceable (Nasdaq API caps history at ~10y lookback); 1 event (rifampin
  2020-03-25) predates its only ticker's (VTRS) listing; 1 resolution
  (albuterol 2026-08-27) is too recent for a +5-day window.
- Day-precision resolutions exist essentially only from Feb 2025 (live-feed
  censoring: resolved records leave the openFDA feed). Known gaps: the
  Jul-Oct 2023 FDA database migration window, and Sep 2024-Sep 2025 Wayback
  captures (client-rendered dps UI); both documented in the event file.
- Start events skew toward long shortages pre-2020 (censoring), exactly as
  PREREG's limitations section predicted.

## Mechanics (documented join and computation rules)

- Match: substance_name (fallback generic_name), uppercased; molecule
  matches if any frozen match_term is a substring; first molecule in map
  order wins; combination products match on any component (2 combination
  events had two candidate molecules; the documented first-match rule
  decided both).
- Unit of analysis: distinct (date, type, molecule) event. An event's
  observation is the mean sign-adjusted abnormal return across its
  predicted ticker links. Per-link rows are in results.json.
- Prices: Nasdaq historical API, split-adjusted closes; XLV as benchmark;
  simple-return differences. API quirks (todate must be current; ~10y
  history cap) documented in eventstudy.py.
- Resolution dating: update_date of Resolved records at the first snapshot
  observing the resolved state. Checked: Resolved records carry
  update_type "Revised" (the resolution posting), never "Reverified", and
  linger ≤ ~6 months before leaving the feed, so this dates the flip
  itself (validated exactly on the semaglutide 2025-02-21 announcement).

## Files

- `eventstudy.py` — full pipeline (pure stdlib)
- `results.json` — all statistics + 273 per-event-link rows + skip/unmap logs
- `price_cache/` — cached Nasdaq closes (18 tickers + XLV)
