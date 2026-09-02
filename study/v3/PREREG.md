# EDGAR distress differ v3 — liquidity floor + median estimand

Registered 2026-09-02 BEFORE analysis. Successor to v2 (research/
2026-09-02-edgar-distress-v2), which failed a mean-based gate because the
mean is unestimable on sub-penny OTC dust while every robust cut was
negative.

## HONESTY DISCLOSURE (read first)

v2's diagnostics are SEEN: in-sample pooled median −17.0%, 2026 confirmation
median −29.7%, liquid-tercile mean −11.8% (t −4.4). v3's estimand and floor
are chosen because v2's audit showed the mean estimand is broken — but the
choice is made KNOWING those numbers, so an in-sample pass here carries a
seen-data asterisk and can never carry the evidential weight of a first
registration. The genuinely clean tests are (a) thresholds set well inside
the seen values rather than at them, and (b) future confirmation windows
(2027+) that do not exist yet. Both are used.

## Changes vs v2 (only these)

1. **Liquidity floor (defines the population, applied at eligibility):**
   an event qualifies only if, from traded rows (volume > 0):
   - close[0] ≥ $1.00, and
   - median daily dollar volume (close × volume) over traded days in
     [filing_date − 30cd, day 0) ≥ $100,000, with ≥ 5 traded days in that
     window.
   Events with no price data cannot pass the floor; they are excluded as
   NON-POPULATION (the strategy could never trade them), with counts and
   delisting-evidence tallies reported, not hidden.
2. **No sampling, no top-ups:** analyze the ENTIRE floor-passing population
   2019-01-01..2025-12-31 (v2's substitution machinery is deleted; its
   selection-bias problem disappears by construction).
3. **Median estimand, pre-registered gate below.** Means, 10%-per-tail
   trimmed means, terciles, form families, years: all reported as
   diagnostics, none gate.

## Unchanged from v2 (verbatim)

- Events (NT 10-K/10-Q, 8-K 4.02/1.03), the time-aware Wayback ticker
  mapping (mapping.json), the live-CIK identity guard, the ≥50x step-artifact
  guard, traded-rows-only day indexing, 30-day overlap filter, windows
  (day 0 = first TRADED day on/after filing; y1 0→+5; y2 +5→+60; gate
  metric 0→+60), abnormal vs IWM, close[−1] sensitivity, PRIMARY
  observed-terminal / SECONDARY −55%-imputed delisting treatments, caches.
- Reuse v2 artifacts throughout (events_eligible_all, mapping, price cache,
  EDGAR evidence cache); fetch only what the floor evaluation still lacks.

## Gate (pre-committed; PRIMARY treatment; all four required)

1. Floor-passing population size n ≥ 300 (else verdict = "insufficient
   population", no deployment either way).
2. In-sample pooled median 0→+60 abnormal ≤ −5.0%, with two-sided sign-test
   p < 0.05 (H0: median 0) AND bootstrap 95% CI (10,000 resamples,
   percentile method, seed 42) for the median entirely below 0.
3. Median negative in ≥ 5 of 7 in-sample years.
4. 2026 confirmation set (same pipeline + floor): pooled median ≤ −5.0% —
   noting 2026 is now seen TWICE; it confirms, it cannot prove.

## Deployment if the gate passes (pre-committed, long-only)

1. GUARD RULE in strategy.md: if a ticker held by any sleeve files
   NT 10-K/10-Q or an 8-K with Item 4.02/1.03, sell at next verified close
   and journal the filing.
2. DISTRESS LOG: weekly journal section listing new floor-passing distress
   filings with 60-trading-day follow-ups (live track record, no capital).
No shorts, no options, regardless of results. If the gate fails: archive,
nothing deploys, and no v4 re-registration against this same history —
the next test of this hypothesis must wait for unseen data.

## Known limitations

- Seen-data asterisk above.
- Liquid names that delist mid-window may still have purged vendor
  histories; quantify floor-eligible events lost this way (delisting
  evidence among excluded events) — residual upward bias on the reported
  numbers.
- Sign test assumes exchangeability across events; clustered structure
  (same ticker, same week) reported via a per-ticker-collapsed sensitivity
  (one observation per ticker: its median event return).
