#!/usr/bin/env python3
"""2026 CONFIRMATION set (SEEN, per PREREG — 2026 was already observed in
v1 under the biased pipeline; this is a confirmation set, NOT a pristine
holdout).

Same pipeline as driftstudy.py (audit-fixed: traded-day calendar,
ticker-identity guard), PRIMARY observed-terminal treatment. The full
eligible 2026 list is priced — no sampling and no top-up (top-up exists
only to maintain the in-sample N=800 draw); unpriceable events are
attrition, reported next to the headline number.
"""
import datetime as dt
import json
import os

import driftstudy as ds

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "results_2026.json")


def main():
    os.makedirs(ds.PRICE_CACHE, exist_ok=True)
    os.makedirs(ds.EDGAR_CACHE, exist_ok=True)
    events = ds.load_event_rows(os.path.join(BASE, "events_2026.csv"))
    events.sort(key=ds.sort_key)
    live_map = ds.load_live_ticker_map()

    with open(os.path.join(ds.V1_PRICES, "IWM.json")) as fh:
        iwm = json.load(fh)["series"]
    iwm_dates = sorted(iwm.keys())
    print(f"2026 eligible events: {len(events)}; IWM through {iwm_dates[-1]}",
          flush=True)

    records, dropped = [], []
    for k, ev in enumerate(events):
        live_ciks = live_map.get(ev["ticker"])
        if live_ciks is not None and ev["cik"] not in live_ciks:
            series, rec, reason = None, None, "ticker_identity_conflict"
        else:
            lo = (ev["date"]
                  - dt.timedelta(days=ds.FETCH_PRE_BUFFER_D)).isoformat()
            series = ds.get_series(ev["ticker"], lo)
            rec, reason = (ds.compute_event(ev, series, iwm_dates, iwm)
                           if series else (None, "no_data"))
        if rec is not None:
            records.append(rec)
        else:
            hi = (ev["date"] + dt.timedelta(
                days=ds.DROP_EVIDENCE_GRACE_CAL_DAYS)).isoformat()
            evidence = ds.delist_evidence(
                ev["cik"], ev["date"].isoformat(), hi)
            dropped.append({
                "ticker": ev["ticker"], "cik": ev["cik"], "adsh": ev["adsh"],
                "filing_date": ev["date"].isoformat(),
                "form_label": ds.form_label(ev), "drop_reason": reason,
                "delist_evidence": evidence})
        if (k + 1) % 100 == 0:
            print(f"  {k + 1}/{len(events)} ({len(records)} priced)",
                  flush=True)

    drop_reasons = {}
    for d in dropped:
        drop_reasons[d["drop_reason"]] = \
            drop_reasons.get(d["drop_reason"], 0) + 1

    pooled = ds.stats_block(records)
    pooled_imp = ds.stats_block(records, "_imp")
    clus = ds.clustered_t(records, "gate")
    by_family = {fam: ds.stats_block(
        [r for r in records if r["family"] == fam])
        for fam in ("NT", "4.02", "1.03")}
    n_trunc = sum(1 for r in records if r["truncated"])
    n_trunc_ev = sum(1 for r in records
                     if r["truncated"] and r["delist_evidence"])
    g = pooled["gate"]

    results = {
        "label": ("2026 CONFIRMATION set — SEEN in v1 (PREREG honesty "
                  "note), not a pristine holdout"),
        "pipeline": "driftstudy.py audit-fixed (traded-day calendar, "
                    "ticker-identity guard); PRIMARY observed-terminal "
                    "gates; no sampling, no top-up",
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "events_eligible": len(events),
        "events_analyzed": len(records),
        "events_dropped": len(dropped),
        "drop_reasons": drop_reasons,
        "dropped_with_delist_evidence": sum(
            1 for d in dropped if d["delist_evidence"]),
        "truncated_kept": n_trunc,
        "truncated_with_delist_evidence": n_trunc_ev,
        "pooled_primary": pooled,
        "pooled_imputed": pooled_imp,
        "pooled_gate_clustered_t": clus,
        "by_family_primary": by_family,
        "confirmation_mean_0_60_primary": g["mean"],
        "confirmation_t_0_60_primary": g["t"],
        "confirmation_median_0_60_primary": g["median"],
        "confirmation_negative": (g["mean"] is not None and g["mean"] < 0),
        "dropped_events": dropped,
        "records": records,
    }
    with open(OUT, "w") as fh:
        json.dump(results, fh, indent=1, default=str)
    print(json.dumps({k: results[k] for k in (
        "events_eligible", "events_analyzed", "events_dropped",
        "drop_reasons", "truncated_kept",
        "confirmation_mean_0_60_primary", "confirmation_t_0_60_primary",
        "confirmation_median_0_60_primary", "confirmation_negative")},
        indent=1), flush=True)


if __name__ == "__main__":
    main()
