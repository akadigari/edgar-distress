# openFDA drug-shortage differ — pre-registered test

Registered 2026-09-01 BEFORE analysis. All results reported; thresholds fixed.

## Hypothesis

FDA drug-shortage status changes mechanically alter who may legally sell a
drug (e.g. compounding is allowed during a shortage and must stop after
resolution) and shift pricing power among manufacturers. Because most flips
concern second-tier molecules nobody watches, prices adjust with a lag.

## Events

- **START**: a drug first appears with status Current (event date =
  initial_posting_date, or first snapshot appearance where reconstruction
  requires it).
- **RESOLUTION**: a drug's status flips Current → Resolved (event date = the
  flip date in reconstructed snapshots; update_date alone is NOT sufficient —
  it changes on reverification).
- Reconstruction sources, in order of trust: Wayback Machine snapshots of the
  openFDA endpoint / FDA Drug Shortages database pages (CDX API), the live
  endpoint's initial_posting_date field (START events only — note the
  censoring: resolved shortages leave the feed, so live-only reconstruction
  over-samples long shortages), and FDA/ASHP published shortage reports
  (public documents only; no scraping behind auth or against ToS).

## Ticker map (built BLIND to returns, before the event study runs)

For ~30-50 revenue-material molecules, map (molecule → tickers, predicted
sign per event type) using only fundamental reasoning and public revenue
data: e.g. shortage START = long pricing-power for rival manufacturers of
the same molecule, long compounders/telehealth for high-demand drugs;
RESOLUTION = the reverse (short compounder proxies like HIMS, relief for the
branded maker). The map is frozen before returns are examined. Unmapped
events are logged, not traded.

## Test

Abnormal return vs XLV: y1 = close[-1] → close[+5]; y2 = close[+5] →
close[+65] (trading days, event day = first trading day on/after the event).
Primary metric: mean y1 in the PREDICTED direction (sign-adjusted), pooled
and by event type, with a two-sided t-stat; split-half consistency
(chronological halves). Known-case validation: the 2024-2025 GLP-1
(semaglutide/tirzepatide) resolution events must reproduce the documented
HIMS-negative reaction, else the pipeline is broken.

## Deployment gate (pre-committed)

Promote to paper-sleeve candidacy ONLY if: N(mapped, sign-predicted events)
≥ 30 AND mean sign-adjusted y1 > 0 with |t| ≥ 2 AND positive in both
chronological halves. If N < 30 after honest reconstruction: verdict is
"insufficient history — live-validate", and the daily archiver snapshots
(archive/data/openfda_shortages/) become the source of a forward test with
the same frozen map and thresholds.

## Known limitations

- Reconstruction is the weak point; censoring biases START events toward
  long shortages. Report reconstruction coverage explicitly.
- Materiality mapping is judgment — frozen ex-ante to keep it honest.
- Generic manufacturers are diversified; single-molecule effects are diluted
  except for concentrated names (compounders, single-asset specialists).
