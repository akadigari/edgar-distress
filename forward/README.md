# forward/

The forward ledger: the only clean way left to measure the tradeable slice
of distress filers is to record them going forward, gate decided by live
data on day 0 and never revised.

## What is here

- PREREG.md: the pre-registration, fixed before the first daily run. Gate,
  success metric, kill criteria, constants, data sources, ledger format.
- forward_ledger.py, fl_fetch.py, fl_rules.py, fl_report.py: the daily job,
  pure standard library. test_fl_rules.py covers the gate and exit rules.
- distress-forward.workflow.yml: the GitHub Actions workflow that runs the
  job, copied for reference.

## Where the live ledger runs

The job runs weekdays at 22:40 UTC from the owner's private research
repository (private, path
research/2026-09-03-edgar-distress-forward/), where it appends to
ledger.jsonl and regenerates results.md. The registering commit stamped on
every ledger row is 6921ef308f3adae084d67d9cd803e75f73610d11. Ledger rows
are not mirrored here; the plan is to publish the ledger and its results.md
when the lane closes (N = 40 gate-passing events at the $5M tier, or the
hard stop on 2027-03-02, whichever comes first).

## The rules in one screen

Gate (all three on day 0): prior-30-trading-day median dollar volume >= $5M;
day-0 close >= $3.00; a Cboe-listed put with 45 to 120 calendar days to
expiry and bid > 0. Failing rows are logged and marked but never count.

Success, evaluated once at N = 40 or 2027-03-02: mean abnormal close[0] to
close[+60] vs IWM <= -8% with plain and ticker-clustered t <= -2; aggregate
simulated put P&L (bought at ask, sold at bid, $0.65 per side) > 0 with
>= 55% of put-priced events positive; open[+1] anchor within 3 points of
close[0]. Passing produces a new pre-registration proposal, not a trade.

Kill (any one): mean > -5% at N = 40; put P&L <= 0 at N = 40; fewer than 6
gate-passing events per month for two consecutive months; hard stop
2027-03-02; any change to a threshold, filter, form list, strike or expiry
rule, commission, or mark source after the first row voids the ledger.

Everything is simulated bookkeeping on public delayed quotes. No orders, no
capital, no advice.
