# NHTSA complaint-velocity signal — pre-registered test

Registered 2026-09-01 BEFORE analysis. Thresholds fixed; all results reported.

## Hypothesis

Abnormal growth in NHTSA consumer complaints for a manufacturer's vehicles
leads ODI investigations, recalls, and negative stock drift by weeks to
months, because complaint filings are public but unwatched while recalls are
headline events (documented 2-7% single-day hits).

## Data

- NHTSA complaints (keyless): live-probe the API family under
  api.nhtsa.gov/complaints/* and the ODI flat files under
  static.nhtsa.gov/odi/ffdd/ (complaints + recalls + investigations). Use
  whichever gives complete date-of-filing records 2015-2026; a large one-time
  flat-file download parsed streaming is acceptable locally.
- Key fields: date complaint FILED (not incident date — filing date is what
  was knowable), manufacturer/make, crash/fire/injury flags.
- Recalls & investigations: NHTSA recall and ODI investigation records with
  announcement dates (for the prediction test).
- Prices: Nasdaq API daily closes; universe F, GM, TSLA, RIVN, TM, HMC, STLA
  (US-listed common or liquid ADR); benchmark = equal-weight of the same
  seven (a manufacturer is judged against its peers, which nets out sector
  shocks like rates/tariffs).

## Signal (monthly, computed with a 14-day filing-lag buffer)

Per manufacturer-month m: C(m) = complaints filed in month m for that maker's
vehicles (all model years). Z(m) = (C(m) − mean C over months m−13..m−2) /
std over the same window (12-month baseline, 1-month gap). Severity variant
S(m): same construction on crash+fire-flagged complaints only.

## Tests (all reported)

1. **Return test (gates deployment):** monthly cross-sectional — each month
   rank the 7 makers by Z; portfolio metric = mean next-month abnormal return
   (vs the EW-7 basket) of the top-2-Z makers MINUS bottom-2-Z makers,
   2016-01..2026-08. Predicted sign: NEGATIVE (high complaints → future
   underperformance). Report mean spread, t-stat, hit rate, halves.
2. **Recall-prediction test (diagnostic):** for each maker, does Z(m) ≥ 2
   precede a recall affecting ≥ 100k vehicles or an ODI investigation opening
   within the next 3 months more often than base rate? Report lead-time
   distribution.
3. Severity variant S run identically (reported, not gated separately).

## Deployment gate (pre-committed)

Promote ONLY if: monthly top2-minus-bottom2 spread ≤ −0.4% mean with |t| ≥ 2
over the full sample AND negative in both chronological halves AND the recall-
prediction test shows above-base-rate lead (diagnostic must not contradict).
Otherwise archive; the signal may still be logged monthly as a bot journal
observation if the diagnostic alone is strong.

## Known limitations

- Complaint volume scales with vehicles-on-road and press attention
  (reflexivity after a publicized incident); the 12-month self-baseline
  handles level differences but not attention cascades — noted, not modeled.
- 7 names → weak cross-section; TSLA's complaint dynamics (OTA fixes,
  fanbase/detractor effects) may dominate — report leave-one-out.
- Filing-date backdating risk in flat files is unknown; the 14-day buffer is
  the mitigation.
