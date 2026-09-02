#!/usr/bin/env python3
"""Pre-registered 2026 YTD holdout — computed ONCE, after the audited
in-sample rerun. Same pipeline, same rules (PREREG order: map -> price
eligibility -> 30-day overlap filter -> seed-42 sample if > 500).

The 30-day overlap filter is seeded with the in-sample kept-event history
so a 2026 event within 30 days of a kept late-2025 event of the same
ticker+family is dropped (plain reading of "prior event" in PREREG).
"""
import csv
import datetime as dt
import json
import random

import build_events as be
import driftstudy as ds

DIR = ("/private/tmp/claude-501/-Users-kadigari/"
       "b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal")


def build_2026_mapped():
    with open(f"{DIR}/raw_filings_2026.json") as fh:
        raw = json.load(fh)
    cik_to_ticker = be.load_cik_to_ticker()
    merged = {}
    for records in raw.values():
        for rec in records:
            merged.setdefault((rec["adsh"], rec["cik"]), rec)
    events = []
    unmapped = 0
    for rec in merged.values():
        ticker = cik_to_ticker.get(rec["cik"])
        if ticker is None:
            unmapped += 1
            continue
        events.append({
            "date": dt.date.fromisoformat(rec["file_date"]),
            "form": rec["form"],
            "item": be.event_item(rec)
            if be.form_family(rec["form"]) == "8K" else "",
            "ticker": ticker,
            "adsh": rec["adsh"],
        })
    for ev in events:
        ev["family"] = ds.family(ev["form"], ev["item"])
    events.sort(key=lambda e: (e["date"].isoformat(), e["ticker"],
                               e["form"], e["adsh"]))
    print(f"2026 raw deduped: {len(merged)}  mapped: {len(events)}  "
          f"unmapped: {unmapped} ({unmapped / len(merged):.0%})")
    return events


def main():
    iwm = ds.load_or_fetch("IWM", "2018-11-01", dt.date.today().isoformat(),
                           assetclass="etf")
    iwm_dates = sorted(iwm.keys())

    # Rebuild the in-sample overlap state (cache makes this cheap).
    in_events = ds.load_events()
    in_series = ds.fetch_all_series(in_events)
    in_eligible, _ = ds.eligibility_pass(in_events, in_series,
                                         iwm_dates, iwm)
    _, last_kept = ds.overlap_filter(in_eligible)
    print(f"in-sample overlap state: {len(last_kept)} ticker+family keys")

    ho_events = build_2026_mapped()
    ho_series = ds.fetch_all_series(ho_events)
    # Trim to the pre-registered holdout close (2026-08-31) so tickers
    # cached earlier (ending 2026-08-31) and tickers fetched today
    # (ending 2026-09-01) face identical window-completeness rules.
    ho_series = {t: ({d: v for d, v in s.items() if d <= "2026-08-31"}
                     if s else s)
                 for t, s in ho_series.items()}
    ho_eligible, ho_drops = ds.eligibility_pass(ho_events, ho_series,
                                                iwm_dates, iwm)
    n_ineligible = sum(ho_drops.values())
    print(f"2026 eligible: {len(ho_eligible)}; dropped {n_ineligible} "
          f"{ho_drops}")

    kept, _ = ds.overlap_filter(ho_eligible, last_kept=last_kept)
    n_overlap = len(ho_eligible) - len(kept)
    print(f"2026 after overlap filter: {len(kept)} (dropped {n_overlap})")

    if len(kept) > 500:
        sampled = random.Random(42).sample(kept, 500)
        sampled.sort(key=lambda p: (p[0]["date"].isoformat(),
                                    p[0]["ticker"], p[0]["form"],
                                    p[0]["adsh"]))
    else:
        sampled = kept
    records = ds.assign_terciles([rec for _, rec in sampled])
    pooled = ds.stats_block(records)
    g = pooled["gate"]
    holdout_negative = g["mean"] is not None and g["mean"] < 0

    out = {
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "note": ("2026 YTD holdout, computed exactly once after the "
                 "audited in-sample rerun. Events filed too recently for "
                 "a complete +60-trading-day window are ineligible under "
                 "the same PREREG coverage rule (incomplete_window)."),
        "events_mapped": len(ho_events),
        "events_eligible": len(ho_eligible),
        "drop_reasons": ho_drops,
        "events_dropped_overlap": n_overlap,
        "events_analyzed": len(records),
        "pooled": pooled,
        "by_family": {fam: ds.stats_block(
            [r for r in records if r["family"] == fam])
            for fam in ("NT", "4.02", "1.03")},
        "holdout_mean_0_60": g["mean"],
        "holdout_t_0_60": g["t"],
        "holdout_negative": holdout_negative,
        "records": records,
    }
    with open(f"{DIR}/holdout_results.json", "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps({k: out[k] for k in
                      ("events_mapped", "events_eligible",
                       "events_dropped_overlap", "events_analyzed",
                       "holdout_mean_0_60", "holdout_t_0_60",
                       "holdout_negative")}, indent=2))


if __name__ == "__main__":
    main()
