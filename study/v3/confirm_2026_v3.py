#!/usr/bin/env python3
"""2026 CONFIRMATION set under the v3 pipeline (PREREG v3 gate condition 4).

Same pipeline + floor as study.py (imported, not copied): identity guard,
traded-rows indexing, step/split guards, liquidity floor, PRIMARY
observed-terminal. Whole eligible 2026 list; no sampling, no top-up.
2026 is SEEN twice (v1, v2): it confirms, it cannot prove.

Windows: an event is measurable only if 60 IWM trading days exist after
its day 0 within the IWM calendar (through its last cached date).
Events filed too late for a complete window are reported as
`window_not_yet_complete` (pending), never carried flat.
"""
import bisect
import datetime as dt
import json
import os
import statistics

import study as ds

BASE = os.path.dirname(os.path.abspath(__file__))
EVENTS_2026 = os.path.join(ds.V2, "events_2026.csv")
OUT_JSON = os.path.join(BASE, "results_2026.json")
OUT_MD = os.path.join(BASE, "results_2026.md")


def floor_only(ev, series):
    """Floor evaluation for pending events (day0 + pre-window only)."""
    dates = ds.traded_dates(ev["ticker"], series)
    f_iso = ev["date"].isoformat()
    i0 = bisect.bisect_left(dates, f_iso)
    if i0 >= len(dates):
        return None
    day0 = dates[i0]
    if (dt.date.fromisoformat(day0) - ev["date"]).days > ds.MAX_DAY0_LAG_CAL_DAYS:
        return None
    return ds.floor_check(ev, series, dates, i0, day0)


def main():
    os.makedirs(ds.PRICE_CACHE, exist_ok=True)
    os.makedirs(ds.EDGAR_CACHE, exist_ok=True)
    events = ds.load_event_rows(EVENTS_2026)
    events.sort(key=ds.sort_key)
    with open(os.path.join(ds.V1_PRICES, "IWM.json")) as fh:
        iwm = json.load(fh)["series"]
    iwm_dates = sorted(iwm.keys())
    last_complete_day0 = iwm_dates[-(ds.D60 + 1)]
    print(f"2026 eligible events: {len(events)}; IWM through {iwm_dates[-1]}; "
          f"last day0 with a complete +60 window: {last_complete_day0}",
          flush=True)
    live_map = ds.load_live_ticker_map()
    ticker_lo = {}
    for ev in events:
        lo = (ev["date"] - dt.timedelta(days=ds.FETCH_PRE_BUFFER_D)).isoformat()
        if ev["ticker"] not in ticker_lo or lo < ticker_lo[ev["ticker"]]:
            ticker_lo[ev["ticker"]] = lo

    records, exclusions, pending = [], [], []
    for k, ev in enumerate(events):
        live_ciks = live_map.get(ev["ticker"])
        series = None
        if live_ciks is not None and ev["cik"] not in live_ciks:
            rec, reason = None, "ticker_identity_conflict"
            ds._ticker_sources[ev["ticker"]] = "identity-conflict-skip"
        else:
            series = ds.get_series(ev["ticker"], ticker_lo[ev["ticker"]])
            rec, reason = (ds.compute_event(ev, series, iwm_dates, iwm)
                           if series else (None, "no_data"))
        if rec is not None:
            records.append(rec)
            continue
        if reason == "window_beyond_data" and \
                ev["date"].isoformat() > last_complete_day0:
            reason = "window_not_yet_complete"
            fl = floor_only(ev, series) if series else None
            if fl is not None and not fl["fails"]:
                pending.append({"ticker": ev["ticker"], "cik": ev["cik"],
                                "adsh": ev["adsh"],
                                "filing_date": ev["date"].isoformat(),
                                "form_label": ds.form_label(ev), **fl})
        hi = (ev["date"] + dt.timedelta(
            days=ds.DROP_EVIDENCE_GRACE_CAL_DAYS)).isoformat()
        evidence = ds.delist_evidence(ev["cik"], ev["date"].isoformat(), hi)
        exclusions.append({
            **{k2: v for k2, v in ev.items() if k2 != "date"},
            "filing_date": ev["date"].isoformat(),
            "form_label": ds.form_label(ev), "year": ev["date"].year,
            "reason": reason,
            "category": ("window_not_yet_complete"
                         if reason == "window_not_yet_complete"
                         else ds.exclusion_category(reason)),
            "delist_evidence": evidence,
            "price_source": ds._ticker_sources.get(ev["ticker"], "none")})
        if (k + 1) % 200 == 0:
            print(f"  {k + 1}/{len(events)} ({len(records)} in population)",
                  flush=True)
    print(f"2026 population: {len(records)}; excluded {len(exclusions)}; "
          f"pending (floor-passing, window incomplete): {len(pending)}",
          flush=True)

    excl_by_reason, excl_by_cat, ev_by_cat = {}, {}, {}
    for x in exclusions:
        excl_by_reason[x["reason"]] = excl_by_reason.get(x["reason"], 0) + 1
        excl_by_cat[x["category"]] = excl_by_cat.get(x["category"], 0) + 1
        if x["delist_evidence"]:
            ev_by_cat[x["category"]] = ev_by_cat.get(x["category"], 0) + 1

    pooled = ds.stats_block(records, with_boot=True)
    pooled_imp = ds.stats_block(records, "_imp", with_boot=True)
    by_family = {fam: ds.stats_block([r for r in records if r["family"] == fam])
                 for fam in ("NT", "4.02", "1.03")}
    by_month = {}
    for r in records:
        by_month.setdefault(r["filing_date"][:7], []).append(r)
    by_month = {m: ds.stats_block(v) for m, v in sorted(by_month.items())}
    by_ticker = {}
    for r in records:
        by_ticker.setdefault(r["ticker"], []).append(r["gate"])
    collapsed = [{"gate": statistics.median(v)} for v in by_ticker.values()]
    sens_ticker = ds.median_block(collapsed, "gate", with_boot=True)
    sens_ticker["n_tickers"] = len(collapsed)
    m1 = [{"gate": r["gate_m1"]} for r in records if r["gate_m1"] is not None]
    sens_m1 = ds.median_block(m1, "gate", with_boot=True) if m1 else None
    n_trunc = sum(1 for r in records if r["truncated"])
    n_trunc_ev = sum(1 for r in records if r["truncated"] and r["delist_evidence"])
    g = pooled["gate"]
    ci = g["bootstrap_median_ci95"]
    cond4 = g["median"] is not None and g["median"] <= ds.GATE_MEDIAN_THRESHOLD

    results = {
        "label": "2026 CONFIRMATION set under PREREG v3 pipeline + floor — "
                 "SEEN twice (v1, v2): confirms, cannot prove",
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "pipeline": ds.PIPELINE_NOTE,
        "iwm_last_date": iwm_dates[-1],
        "last_complete_day0": last_complete_day0,
        "events_eligible": len(events),
        "population_n": len(records),
        "exclusions_total": len(exclusions),
        "exclusions_by_reason": dict(sorted(excl_by_reason.items())),
        "exclusions_by_category": dict(sorted(excl_by_cat.items())),
        "delist_evidence_among_exclusions_by_category": dict(sorted(ev_by_cat.items())),
        "pending_floor_passing_window_incomplete": len(pending),
        "truncated_kept": n_trunc,
        "truncated_with_delist_evidence": n_trunc_ev,
        "pooled_primary": pooled,
        "pooled_imputed": pooled_imp,
        "by_family_primary": by_family,
        "by_filing_month_primary": by_month,
        "sensitivity_close_minus1_anchor": sens_m1,
        "sensitivity_per_ticker_collapsed": sens_ticker,
        "confirmation": {
            "definition": "PREREG v3 condition 4: 2026 pooled median 0->+60 "
                          "abnormal (PRIMARY) <= -5.0%",
            "n": g["n"],
            "median_0_60_primary": g["median"],
            "sign_test": g["sign_test"],
            "bootstrap_median_ci95": ci,
            "per_ticker_collapsed_median": sens_ticker["median"],
            "median_0_60_imputed": pooled_imp["gate"]["median"],
            "cond4_median_le_minus5pct": cond4,
        },
        "records": records,
        "pending_events": pending,
        "exclusion_log": exclusions,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=1, default=str)

    fp, fq = ds.fmt_pct, ds.fmt_p
    md = [
        "# EDGAR distress drift study v3 — 2026 CONFIRMATION set (gate condition 4)",
        "",
        f"Computed {results['computed_utc']}. Same pipeline + floor as the "
        "in-sample study (study.py imported). 2026 is SEEN twice (v1 and v2 "
        "diagnostics): it can confirm, it cannot prove.",
        "",
        "## Population and attrition",
        "",
        f"- Eligible 2026 events (events_2026.csv, mapped + overlap-filtered, "
        f"filed 2026-01-01..{max(e['date'] for e in events).isoformat()}): "
        f"{len(events)}",
        f"- IWM calendar through {iwm_dates[-1]}; last day 0 with a complete "
        f"+60 trading-day window: {last_complete_day0}",
        f"- **Floor-passing population with complete windows: {len(records)}**",
        f"- Excluded {len(exclusions)}: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(excl_by_cat.items())),
        f"- Reasons: " + ", ".join(f"{k}: {v}" for k, v in sorted(excl_by_reason.items())),
        f"- Delisting evidence among exclusions by category: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(ev_by_cat.items())),
        f"- Pending (floor-passing but window not yet complete, will be "
        f"measurable later): {len(pending)}",
        f"- Truncated-in-window kept: {n_trunc} ({n_trunc_ev} with delisting evidence)",
        "",
        "## Condition 4",
        "",
        f"- n = {g['n']}; pooled median 0->+60 = **{fp(g['median'])}** "
        f"(need <= -5.00%): {'MET' if cond4 else 'NOT MET'}",
        f"- sign test p = {fq(g['sign_test']['p_two_sided'])} "
        f"({g['sign_test']['n_neg']} neg / {g['sign_test']['n_pos']} pos, "
        f"{g['sign_test']['n_ties_dropped']} ties); bootstrap 95% CI "
        f"[{fp(ci['lo']) if ci else 'n/a'}, {fp(ci['hi']) if ci else 'n/a'}]",
        f"- per-ticker collapsed median {fp(sens_ticker['median'])} across "
        f"{sens_ticker['n_tickers']} tickers (sign p = "
        f"{fq(sens_ticker['sign_test']['p_two_sided'])})",
        f"- mean {fp(g['mean'])}; trimmed mean (10%/tail) "
        f"{fp(g['trimmed_mean_10pct'])}; SECONDARY imputed median "
        f"{fp(pooled_imp['gate']['median'])}",
        (f"- close[-1] anchor median {fp(sens_m1['median'])} (n = {sens_m1['n']})"
         if sens_m1 else "- close[-1] anchor: n/a"),
        "",
        ds.md_table("Pooled", [("all 2026 events", pooled)]),
        ds.md_table("By form family", list(by_family.items())),
        ds.md_table("By filing month", list(by_month.items())),
    ]
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    print(json.dumps({k: results[k] for k in (
        "population_n", "exclusions_by_category", "pending_floor_passing_window_incomplete",
        "confirmation")}, indent=1, default=str), flush=True)


if __name__ == "__main__":
    main()
