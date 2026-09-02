# EDGAR distress v2 — tradeability characterization (lane A) — pre-registration

Registered 2026-09-02 BEFORE any tradeability analysis. Committed to the repo
before a single cost-adjusted number is computed. Every threshold below is
fixed; all results are reported regardless of direction. This is research-only
output and is never to be framed as advice.

## Scope and what this document is NOT

v2 (PREREG.md, results.md) tested a long-only-relevant distress-filing drift
signal on 800 in-sample events (2019-2025, results.json.gz) and a 494-event
2026 confirmation set (results_2026.json). Its gate has already been evaluated
under its own pre-registered thresholds; this document does not reopen it.

This lane answers a narrower, purely descriptive question: **if the observed
post-filing drift in the frozen sets were expressed through a listed put,
would anything survive realistic liquidity filters and transaction costs?**
It (a) characterizes a signal that is dead for the long-only paper bot and
(b) defines a forward estimand for the distress log. It does NOT rescue v2's
gate, does NOT change any verdict already recorded in results.md, and no
threshold in this file may be tuned after seeing results. No options, no
shorting, and no capital of any kind are attached to this lane; the paper bot
is untouched (strategy.md, portfolio.json, watchlist.md, memory/* are not
modified by this lane).

## Inputs (frozen)

- In-sample: results.json.gz, 800 records (day0, day60 closes, dollar_vol,
  gate metrics as produced by driftstudy.py).
- Confirmation: results_2026.json, 494 records (ticker, cik, filing_date,
  form_label, day0, day60, gate, gate_m1, dollar_vol, price_source).
- Price caches listed in the lane brief (scratchpad edgar-signal-v2/cache/prices,
  cache/edgar, edgar-signal/prices) are read-only inputs for open[+1] lookups.
  If open[+1] is unavailable for a record, that record is excluded from the
  open[+1] anchor only and the exclusion count is reported per tier.
- Tooling: python3 stdlib only (no pandas on this machine).

## (1) Dollar-volume tiers

`dollar_vol` = prior-30-trading-day median daily dollar volume, exactly as
computed in v2 (no recomputation). Three nested tiers, all reported:

| tier | rule |
|---|---|
| T1 | dollar_vol >= $1,000,000 / day |
| T5 | dollar_vol >= $5,000,000 / day |
| T20 | dollar_vol >= $20,000,000 / day |

Tiers are cumulative (T20 is a subset of T5 is a subset of T1). N per tier
is reported next to every number. Records with missing dollar_vol are
reported as a fourth "unknown" bucket and are never included in any tier.

## (2) Options-eligibility proxy

A record is "options-eligible (proxy)" if close[0] >= $3.00. This mirrors the
Cboe Rule 5.3 price floor for initial listing of options on an underlying.

**Stated bias:** this is a survivor-biased proxy. Historical existence of an
option chain on a specific date is not available at zero cost, so we cannot
verify that a chain actually traded on day 0. The proxy is necessary, not
sufficient: names that pass the price floor may still have had no chain, and
names with a chain on day 0 that were later delisted are treated identically
to survivors. Direction of the bias on the cost-adjusted estimate is not
signed in advance; it is disclosed, not corrected.

Results are reported both with and without the proxy filter applied within
each tier.

## (3) Cost model

### Spread calibration (measured 2026-09-02, Cboe delayed quotes)

Six live near-ATM put quotes were pulled today via the keyless Cboe delayed
quote JSON (https://cdn.cboe.com/api/global/delayed_quotes/options/<TICKER>.json).
Round-trip cost is the full bid-ask spread as a % of mid (buy at ask, sell at
bid). Observed:

| ticker | round-trip spread (% of mid) | assigned tier (by dollar_vol) |
|---|---|---|
| HIMS | 4.9% | T20 |
| RILY | 17% | T20 |
| HLIT | 33% | T5 (not T20) |
| VERI | 33% | T1 (not T5) |
| HUBG | 131% | T5 (not T20) |
| BALY | 183% | T1 (not T5) |

**Mapping rule (fixed here):** the spread cost for a tier is the median of the
observed spreads whose underlying falls in that tier's exclusive band
(T20 band: >= $20M; T5 band: $5M-$20M; T1 band: $1M-$5M). With only two
quotes per band, the median is taken as the observed quote nearest the
band's central tendency and is pre-committed to the following constants;
the raw two-point median is also reported as a sensitivity so the choice is
auditable:

| tier band | observations | pre-committed constant `s` | raw two-point median (sensitivity) |
|---|---|---|---|
| >= $20M | HIMS 4.9%, RILY 17% | 17% | 11% |
| $5M-$20M | HLIT 33%, HUBG 131% | 33% | 82% |
| $1M-$5M | VERI 33%, BALY 183% | 100% (floor) | 108% |

At `s >= 100%` no round trip can be net-positive on a drift of the magnitude
v2 observed, so the T1-only band is reported as "untradeable by
construction" and its number is shown for completeness only.

The tier assignment of each calibration ticker is computed from its own
prior-30-trading-day median dollar volume as of 2026-09-01, using the same
definition as v2, and the assignment table above is frozen with this file.
If a recomputation moves a calibration name across a band, the constants
above still stand (they are pre-committed); the discrepancy is footnoted.

### Commission

IBKR US options: $0.65 per contract per side, i.e. $1.30 per contract round
trip. Exchange/regulatory fees are ignored (they are small relative to the
spread constants above and their omission biases toward tradeability, i.e.
against the null we expect to fail to reject).

### Instrument and formula

Position: one $1,000-notional ATM put, delta approx. -0.5, opened at the
anchor price and closed at close[+60]. Contracts held is fixed at
`c = 1` for the commission term (a $1,000 notional in a $3-$50 stock is
0.2-3.3 round lots; we charge one contract's commission regardless, which
slightly overstates cost for the cheapest names and understates for the
priciest — disclosed, not tuned).

For a stock drift `d` (anchor -> close[+60], signed, expressed as a fraction,
abnormal vs IWM exactly as in v2's gate metric), the put P&L is approximated
by the delta term only (no gamma, vega, or theta):

```
gross_put_return_on_notional = -0.5 * d
                                 (a stock drift of -10% => +5% of notional gross)

premium_at_risk              = notional * m
                                 where m = ATM premium as a fraction of notional;
                                 we fix m = 0.10 (a 10% premium on a 60-day ATM
                                 put in a 60-70% IV small cap) and report
                                 sensitivity at m = 0.05 and m = 0.20

spread_cost_on_notional      = s * m
                                 (round-trip spread s applies to the premium, not
                                 the notional: with m = 0.10 and s = 0.17 the
                                 spread costs 1.7% of notional)

commission_on_notional       = 1.30 * c / notional
                                 = 1.30 / 1000 = 0.13% of notional

net_put_return_on_notional   = -0.5 * d  -  s * m  -  1.30 * c / notional
```

The headline "net-of-cost mean" for a tier is the sample mean of
`net_put_return_on_notional` across records in that tier, with the plain t
statistic (mean / (sd / sqrt(N))) and a ticker-clustered t reported
alongside, matching v2's reporting convention. All numbers are reported as a
% of the $1,000 notional.

## (4) Anchors

Both anchors are computed and reported for every tier and both sets:

- **close[0]**: day-0 close, identical to v2's PREREG gate anchor. Not
  realistically achievable (the filing is usually public after the close or
  intraday).
- **open[+1]**: the next trading day's open — the earliest realistic entry
  for a signal read after day 0. This is the primary tradeability anchor.

The verdict in section (6) is evaluated on **open[+1]**; close[0] is reported
for continuity with v2.

## (5) Terminal treatment

Exactly as in v2:

- **PRIMARY**: observed-terminal — if the price series ends inside the
  [0, +60td] window, the drift is measured to the last observed close and
  carried flat (biases toward zero). The verdict is read on this treatment.
- **SECONDARY**: -55% imputed — where delisting evidence exists within the
  window, a one-time -55% return is appended at the last observed close.
  Reported, never gated.

## (6) Pre-registered READ (fixed before any number is computed)

Evaluated at tier **T5 (dollar_vol >= $5M/day)**, anchor **open[+1]**,
**PRIMARY** terminal treatment, options-eligibility proxy **applied**, spread
constant `s = 0.33`, premium fraction `m = 0.10`, one contract commission.

Let `mu_IS`, `t_IS` be the net-of-cost mean and plain t on the 800-record
in-sample set, and `mu_C`, `t_C` the same on the 494-record confirmation set.

> **If (mu_IS > -5% OR |t_IS| < 2) AND (mu_C > -5% OR |t_C| < 2)** — i.e.
> the net-of-cost put return fails to be reliably *positive* in both sets
> (recall the sign: a profitable put shows a positive net return; the
> condition above is written on the put's net return, so "> -5%" in the
> brief maps to "the put does not lose more than 5% AND is not significantly
> positive" — see the sign convention note below) — then the verdict line is
> written verbatim as:
>
> **"no tradeable edge in the frozen sets"**
>
> and the forward distress-log ledger's kill N drops from 80 to 40.

**Sign convention note (fixed now to avoid post-hoc reinterpretation):** the
brief states the condition on the *stock-drift-implied* net return. To remove
ambiguity we evaluate BOTH of the following and require them to agree; if
they disagree the more conservative (i.e. "no tradeable edge") reading wins:

- (a) put-side: net_put_return mean <= +5% OR |t| < 2  -> no edge
- (b) stock-side: the cost-adjusted stock drift `d_net = d + 2*(s*m + 1.3/1000)`
  (costs expressed back in stock-drift units by dividing by delta 0.5)
  has mean > -5% OR |t| < 2  -> no edge

Under the delta-only model these are algebraically the same statement
(net_put = -0.5 * d_net), so they will agree; the dual statement exists only
so that a reader cannot pick a sign convention after the fact.

If the condition is NOT met in at least one set, the verdict line is
"cost-adjusted drift survives in [set(s)]" and the forward ledger's kill N
stays at 80. Nothing else changes: no deployment, no options, no shorting.

Any other cut (T1, T20, close[0] anchor, proxy off, SECONDARY treatment,
m = 0.05 / 0.20, s sensitivities) is reported as sensitivity and cannot
change the verdict line.

## (7) Explicit statement of purpose and limits

- This characterizes a **dead long-only signal**. v2's gate outcome stands as
  recorded in results.md and is not revisited here.
- This **defines a forward estimand** for the distress log: the per-event
  net-of-cost put return at T5 / open[+1] / PRIMARY, so that the forward
  ledger accumulates a number that is directly comparable to the frozen-set
  numbers in this file.
- This does **NOT** rescue v2's gate, does **NOT** authorize any trade in the
  paper bot, and adds no options or short exposure anywhere.
- **No threshold may be tuned after seeing results.** The tiers, the $3.00
  proxy, the spread constants, m = 0.10, c = 1, the -5% / |t| = 2 read, the
  T5 / open[+1] / PRIMARY evaluation cell, and the 80 -> 40 kill-N rule are
  all frozen by the commit that adds this file. Any later edit to this file
  must be a separate commit that leaves the original text intact and appends
  a dated amendment explaining why, and any amendment made after results
  exist is disclosed as post-hoc in results.

## Known limitations (disclosed in advance)

- Delta-only put model ignores gamma (which would help a large down move),
  theta (which hurts over 60 days), and vega (IV typically spikes into
  distress and then decays). The direction of the net omission is not signed.
- Spread calibration is six quotes on one day in 2026 applied to 2019-2026
  events; spreads in 2020-2022 small-cap chains were plausibly wider.
- The $3.00 proxy cannot see whether a chain actually existed; disclosed in
  section (2).
- open[+1] may be missing for some records in the price caches; exclusions
  are counted per tier and reported.
- Residual attrition from v2 (events with no price data) carries through
  unchanged and remains an upward bias on the PRIMARY treatment.
