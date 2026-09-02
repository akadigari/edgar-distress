#!/usr/bin/env python3
"""PREREG.md drift study: abnormal returns after EDGAR distress filings.

Pure stdlib. Fetches per-ticker price windows from the Nasdaq API (plus IWM
for the full range), computes abnormal returns vs IWM:
  y1   = close[0]  -> close[+5]
  y2   = close[+5] -> close[+60]
  gate = close[0]  -> close[+60]
Day 0 = first trading day on/after the filing date. Trading-day offsets are
in the stock's own trading calendar; IWM legs use the same calendar dates
(nearest prior IWM close if a date is absent from IWM).

Evaluates the IN-SAMPLE gate only (2026 holdout is the auditor's job).
"""
import csv
import datetime as dt
import json
import math
import os
import random
import statistics
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
EVENTS_CSV = os.path.join(BASE, "events_mapped.csv")  # AUDIT FIX: full
# mapped set — eligibility must run BEFORE the overlap filter and the
# seed-42 sample per PREREG (was: sample-then-drop, which cut n to 211).
CACHE_DIR = os.path.join(BASE, "prices")
RESULTS_JSON = os.path.join(BASE, "results.json")
RESULTS_MD = os.path.join(BASE, "results.md")

NASDAQ_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
             "AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/126.0.0.0 Safari/537.36")
REQUEST_SPACING_S = 1.5
MAX_RETRIES = 4
PRE_WINDOW_CAL_DAYS = 30      # calendar days before filing for $-volume
FETCH_PRE_BUFFER_D = 45       # fetch buffer before earliest event
FETCH_POST_BUFFER_D = 110     # fetch buffer after latest event (>=100 cal d)
MAX_DAY0_LAG_CAL_DAYS = 5     # day0 must be within 5 cal days of filing
D5, D60 = 5, 60
GATE_MEAN_THRESHOLD = -0.03
GATE_T_THRESHOLD = 2.0
GATE_NEG_YEARS_MIN = 5
IN_SAMPLE_YEARS = list(range(2019, 2026))

_last_request_ts = [0.0]


NO_DATA = "NO_DATA"  # sentinel: the API definitively has no such symbol


def fetch_json(url):
    """Rate-limited GET returning parsed JSON, with backoff on errors.

    Returns NO_DATA for a definitive 400/404 (symbol unknown to the API)
    and None only when retries are exhausted (transient failure) — AUDIT
    FIX so transient failures are never cached as permanent no-data.
    """
    for attempt in range(MAX_RETRIES):
        wait = REQUEST_SPACING_S - (time.time() - _last_request_ts[0])
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={
            "User-Agent": NASDAQ_UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
        })
        _last_request_ts[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                time.sleep(10 * (attempt + 1))
            elif e.code in (400, 404):
                return NO_DATA  # unknown/delisted symbol
            else:
                time.sleep(3 * (attempt + 1))
        except Exception:
            time.sleep(3 * (attempt + 1))
    return None


def parse_money(s):
    if not s or s in ("N/A", "--", ""):
        return None
    try:
        return float(s.replace("$", "").replace(",", ""))
    except ValueError:
        return None


def parse_volume(s):
    if not s or s in ("N/A", "--", ""):
        return None
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def nasdaq_history(symbol, fromdate, todate, assetclass="stocks"):
    """Return {date(iso): (close, volume)} or None if no data at all."""
    q = urllib.parse.quote(symbol, safe="")
    url = (f"https://api.nasdaq.com/api/quote/{q}/historical"
           f"?assetclass={assetclass}&fromdate={fromdate}&todate={todate}"
           f"&limit=9999")
    payload = fetch_json(url)
    if payload is None:
        return None  # transient failure — caller must NOT cache
    if payload == NO_DATA:
        return NO_DATA
    data = payload.get("data") or {}
    table = data.get("tradesTable") or {}
    rows = table.get("rows") or []
    out = {}
    for r in rows:
        try:
            d = dt.datetime.strptime(r.get("date", ""), "%m/%d/%Y").date()
        except ValueError:
            continue
        close = parse_money(r.get("close"))
        vol = parse_volume(r.get("volume"))
        if close is not None:
            out[d.isoformat()] = (close, vol)
    return out if out else NO_DATA  # empty-but-valid response = no data


def cache_path(symbol):
    safe = symbol.replace("/", "_").replace(".", "_")
    return os.path.join(CACHE_DIR, f"{safe}.json")


def load_or_fetch(symbol, fromdate, todate, assetclass="stocks"):
    p = cache_path(symbol)
    if os.path.exists(p):
        with open(p) as f:
            cached = json.load(f)
        return cached.get("series")
    series = nasdaq_history(symbol, fromdate, todate, assetclass)
    if series is None:
        return None  # transient failure: do not poison the cache
    stored = None if series == NO_DATA else series
    with open(p, "w") as f:
        json.dump({"symbol": symbol, "fromdate": fromdate,
                   "todate": todate, "series": stored}, f)
    return stored


def family(form, item):
    if form.startswith("NT"):
        return "NT"
    # AUDIT FIX (defensive): an 8-K carrying both items would previously
    # fall out of every by-family table; bankruptcy dominates.
    if "1.03" in item:
        return "1.03"
    return "4.02"


def load_events(path=EVENTS_CSV):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    events = []
    for r in rows:
        d = dt.datetime.strptime(r["filing_date"], "%Y%m%d").date()
        events.append({
            "date": d, "form": r["form"], "item": r["item"],
            "ticker": r["ticker"], "family": family(r["form"], r["item"]),
            "adsh": r.get("adsh", ""),
        })
    return events


def iwm_leg_close(iwm_dates, iwm_map, date_iso):
    """IWM close on date, else nearest prior IWM trading day."""
    if date_iso in iwm_map:
        return iwm_map[date_iso][0]
    import bisect
    i = bisect.bisect_right(iwm_dates, date_iso) - 1
    if i < 0:
        return None
    return iwm_map[iwm_dates[i]][0]


def compute_event(ev, series, iwm_dates, iwm_map):
    """Return (record, None) on success, (None, drop_reason) otherwise."""
    dates = sorted(series.keys())
    f_iso = ev["date"].isoformat()
    import bisect
    i0 = bisect.bisect_left(dates, f_iso)
    if i0 >= len(dates):
        return None, "no_day0"
    day0 = dates[i0]
    lag = (dt.date.fromisoformat(day0) - ev["date"]).days
    if lag > MAX_DAY0_LAG_CAL_DAYS:
        return None, "no_day0"
    if i0 + D60 >= len(dates):
        return None, "incomplete_window"
    d5, d60 = dates[i0 + D5], dates[i0 + D60]
    p0, p5, p60 = series[day0][0], series[d5][0], series[d60][0]
    if not p0 or not p5 or not p60:
        return None, "incomplete_window"
    m0 = iwm_leg_close(iwm_dates, iwm_map, day0)
    m5 = iwm_leg_close(iwm_dates, iwm_map, d5)
    m60 = iwm_leg_close(iwm_dates, iwm_map, d60)
    if not m0 or not m5 or not m60:
        return None, "no_iwm"
    y1 = (p5 / p0 - 1) - (m5 / m0 - 1)
    y2 = (p60 / p5 - 1) - (m60 / m5 - 1)
    gate = (p60 / p0 - 1) - (m60 / m0 - 1)
    # AUDIT ADDITION: close[-1]-anchored gate (last close strictly before
    # the filing date) for day-0-convention sensitivity reporting only;
    # the PREREG-fixed gate stays anchored at close[0].
    gate_m1 = None
    if i0 > 0:
        dm1 = dates[i0 - 1]
        pm1, mm1 = series[dm1][0], iwm_leg_close(iwm_dates, iwm_map, dm1)
        if pm1 and mm1:
            gate_m1 = (p60 / pm1 - 1) - (m60 / mm1 - 1)
    pre_start = (ev["date"] - dt.timedelta(days=PRE_WINDOW_CAL_DAYS)).isoformat()
    dvs = [series[d][0] * series[d][1]
           for d in dates[bisect.bisect_left(dates, pre_start):i0]
           if series[d][1] is not None]
    dollar_vol = statistics.fmean(dvs) if dvs else None
    return {
        "ticker": ev["ticker"], "filing_date": f_iso, "form": ev["form"],
        "item": ev["item"], "family": ev["family"], "year": ev["date"].year,
        "day0": day0, "day5": d5, "day60": d60,
        "y1": y1, "y2": y2, "gate": gate, "gate_m1": gate_m1,
        "dollar_vol": dollar_vol,
    }, None


def group_stats(records, key):
    vals = [r[key] for r in records]
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "t": None, "median": None}
    mean = statistics.fmean(vals)
    med = statistics.median(vals)
    if n < 2:
        return {"n": n, "mean": mean, "t": None, "median": med}
    sd = statistics.stdev(vals)
    t = mean / (sd / math.sqrt(n)) if sd > 0 else None
    return {"n": n, "mean": mean, "t": t, "median": med}


def stats_block(records):
    return {m: group_stats(records, m) for m in ("y1", "y2", "gate")}


def assign_terciles(records):
    with_dv = sorted((r for r in records if r["dollar_vol"] is not None),
                     key=lambda r: r["dollar_vol"])
    n = len(with_dv)
    labeled = []
    for i, r in enumerate(with_dv):
        terc = ("T1_small", "T2_mid", "T3_large")[min(3 * i // n, 2)]
        labeled.append({**r, "tercile": terc})
    labeled.extend({**r, "tercile": "NA"} for r in records
                   if r["dollar_vol"] is None)
    return labeled


def fmt_pct(x):
    return "n/a" if x is None else f"{100 * x:+.2f}%"


def fmt_t(x):
    return "n/a" if x is None else f"{x:+.2f}"


def md_table(title, groups):
    lines = [f"### {title}", "",
             "| group | n | y1 mean | y1 t | y2 mean | y2 t | "
             "0→60 mean | 0→60 t | 0→60 median |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, blk in groups:
        lines.append(
            f"| {name} | {blk['y1']['n']} | {fmt_pct(blk['y1']['mean'])} | "
            f"{fmt_t(blk['y1']['t'])} | {fmt_pct(blk['y2']['mean'])} | "
            f"{fmt_t(blk['y2']['t'])} | {fmt_pct(blk['gate']['mean'])} | "
            f"{fmt_t(blk['gate']['t'])} | {fmt_pct(blk['gate']['median'])} |")
    lines.append("")
    return "\n".join(lines)


def overlap_filter(eligible_sorted, overlap_days=30, last_kept=None):
    """PREREG 30-day filter per ticker+form family (NT vs 8-K)."""
    last_kept = dict(last_kept or {})
    kept = []
    for ev, rec in eligible_sorted:
        key = (ev["ticker"], "NT" if ev["form"].startswith("NT") else "8K")
        prev = last_kept.get(key)
        if prev is not None and (ev["date"] - prev).days <= overlap_days:
            continue
        last_kept[key] = ev["date"]
        kept.append((ev, rec))
    return kept, last_kept


def eligibility_pass(events, ticker_series, iwm_dates, iwm):
    """Apply price-eligibility to every event; PREREG orders this first."""
    eligible, drops = [], {"no_data": 0, "no_day0": 0,
                           "incomplete_window": 0, "no_iwm": 0}
    for ev in events:
        series = ticker_series.get(ev["ticker"])
        if not series:
            drops["no_data"] += 1
            continue
        rec, reason = compute_event(ev, series, iwm_dates, iwm)
        if rec is None:
            drops[reason] += 1
        else:
            eligible.append((ev, rec))
    eligible.sort(key=lambda p: (p[0]["date"].isoformat(), p[0]["ticker"],
                                 p[0]["form"], p[0]["adsh"]))
    return eligible, drops


def fetch_all_series(events):
    by_ticker = {}
    for ev in events:
        by_ticker.setdefault(ev["ticker"], []).append(ev)
    ticker_series = {}
    # NOTE: the Nasdaq API returns 0 rows when todate is far in the past
    # (verified live), so every fetch runs through today; fromdate honors
    # the earliest event window per ticker.
    for i, (tkr, evs) in enumerate(sorted(by_ticker.items())):
        lo = min(e["date"] for e in evs) - dt.timedelta(days=FETCH_PRE_BUFFER_D)
        hi = dt.date.today()
        ticker_series[tkr] = load_or_fetch(tkr, lo.isoformat(), hi.isoformat())
        if (i + 1) % 25 == 0:
            print(f"fetched {i + 1}/{len(by_ticker)} tickers", flush=True)
    return ticker_series


def mapping_survivorship_audit():
    """Quantify events erased at the CIK->ticker mapping stage.

    company_tickers.json only lists issuers with a ticker TODAY, so
    companies deregistered/delisted before the study date never map —
    the dominant survivorship channel (audit finding).
    """
    with open(os.path.join(BASE, "raw_filings.json")) as f:
        raw = json.load(f)
    with open(os.path.join(BASE, "company_tickers.json")) as f:
        tick = json.load(f)
    mapped_ciks = {str(int(r["cik_str"])) for r in tick.values()}
    merged = {}
    for records in raw.values():
        for rec in records:
            merged.setdefault((rec["adsh"], rec["cik"]), rec)
    counts = {}
    for rec in merged.values():
        fam = family(rec["form"], ";".join(
            sorted(i for i in rec["items"] if i in ("1.03", "4.02")))) \
            if not rec["form"].startswith("NT") else "NT"
        st = "mapped" if rec["cik"] in mapped_ciks else "unmapped"
        counts.setdefault(fam, {"mapped": 0, "unmapped": 0})[st] += 1
    out = {}
    for fam, c in counts.items():
        tot = c["mapped"] + c["unmapped"]
        out[fam] = {**c, "total": tot,
                    "excluded_share": round(c["unmapped"] / tot, 3)}
    return out


def main():
    os.makedirs(CACHE_DIR, exist_ok=True)
    events = load_events()
    print(f"loaded {len(events)} mapped events", flush=True)

    iwm = load_or_fetch("IWM", "2018-11-01", dt.date.today().isoformat(),
                        assetclass="etf")
    if not iwm:
        print("FATAL: no IWM data", file=sys.stderr)
        sys.exit(1)
    iwm_dates = sorted(iwm.keys())
    print(f"IWM: {len(iwm_dates)} trading days "
          f"({iwm_dates[0]}..{iwm_dates[-1]})", flush=True)

    ticker_series = fetch_all_series(events)

    # PREREG order: 1) price eligibility, 2) 30-day overlap filter,
    # 3) seed-42 sample of 500 if eligible > 500.
    eligible, drops = eligibility_pass(events, ticker_series, iwm_dates, iwm)
    n_dropped = sum(drops.values())
    print(f"eligible events: {len(eligible)}; dropped {n_dropped} {drops}",
          flush=True)

    kept, _ = overlap_filter(eligible)
    n_overlap_dropped = len(eligible) - len(kept)
    print(f"after 30-day overlap filter: {len(kept)} "
          f"(dropped {n_overlap_dropped})", flush=True)

    if len(kept) > 500:
        sampled = random.Random(42).sample(kept, 500)
        sampled.sort(key=lambda p: (p[0]["date"].isoformat(),
                                    p[0]["ticker"], p[0]["form"],
                                    p[0]["adsh"]))
    else:
        sampled = kept
    records = [rec for _, rec in sampled]

    records = assign_terciles(records)
    print(f"analysis sample: {len(records)} events", flush=True)

    pooled = stats_block(records)
    by_family = [(fam, stats_block([r for r in records if r["family"] == fam]))
                 for fam in ("NT", "4.02", "1.03")]
    by_form = [(fm, stats_block([r for r in records if r["form"] == fm]))
               for fm in sorted({r["form"] for r in records})]
    by_terc = [(tc, stats_block([r for r in records if r["tercile"] == tc]))
               for tc in ("T1_small", "T2_mid", "T3_large", "NA")
               if any(r["tercile"] == tc for r in records)]
    by_year = [(str(y), stats_block([r for r in records if r["year"] == y]))
               for y in IN_SAMPLE_YEARS]

    neg_years = sum(1 for _, blk in by_year
                    if blk["gate"]["n"] > 0 and blk["gate"]["mean"] < 0)
    g = pooled["gate"]
    passed = (g["mean"] is not None and g["mean"] <= GATE_MEAN_THRESHOLD
              and g["t"] is not None and abs(g["t"]) >= GATE_T_THRESHOLD
              and g["mean"] < 0
              and neg_years >= GATE_NEG_YEARS_MIN)

    # Day-0 convention sensitivity (audit requirement): gate anchored at
    # close[-1] instead of the PREREG close[0].
    m1_vals = [r["gate_m1"] for r in records if r["gate_m1"] is not None]
    sens = group_stats([{"g": v} for v in m1_vals], "g") if m1_vals else None

    surv = mapping_survivorship_audit()

    results = {
        "prereg": "PREREG.md — thresholds fixed before analysis",
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "events_mapped_total": len(events),
        "events_eligible": len(eligible),
        "events_dropped_ineligible": n_dropped,
        "drop_reasons": drops,
        "events_dropped_overlap": n_overlap_dropped,
        "events_analyzed": len(records),
        "day0_sensitivity_close_minus1": sens,
        "mapping_survivorship_audit": surv,
        "attrition_bias_note": (
            "AUDIT-CORRECTED. Two exclusion channels, quantified in "
            "mapping_survivorship_audit and drop_reasons: (1) CIK->ticker "
            "mapping uses TODAY'S company_tickers.json, so issuers "
            "deregistered/delisted before the study date never enter the "
            "sample at all — 91% of Item 1.03 bankruptcy filings and ~56% "
            "of NT/4.02 filings are erased here; (2) the Nasdaq price API "
            "has no data for OTC/pink-sheet symbols and many delisted "
            "names. Both channels preferentially remove the worst "
            "outcomes, so reported drift is biased upward (toward zero or "
            "positive); the surviving sample over-represents companies "
            "still listed in 2026."),
        "pooled": pooled,
        "by_family": dict(by_family),
        "by_form": dict(by_form),
        "by_dollar_volume_tercile": dict(by_terc),
        "by_year": dict(by_year),
        "gate": {
            "definition": ("pooled mean abnormal close[0]->close[+60] <= -3% "
                           "AND |t| >= 2 AND negative mean in >= 5 of 7 "
                           "in-sample years (2019-2025); 2026 holdout is "
                           "evaluated separately by the auditor"),
            "pooled_mean_0_60": g["mean"],
            "pooled_t_0_60": g["t"],
            "negative_years_of_7": neg_years,
            "in_sample_passed": passed,
        },
        "records": records,
    }
    with open(RESULTS_JSON, "w") as f:
        json.dump(results, f, indent=1, default=str)

    md = [
        "# EDGAR distress-filing drift study — in-sample results",
        "",
        f"Computed {results['computed_utc']} per PREREG.md "
        "(pre-registered 2026-09-01). Abnormal returns vs IWM; day 0 = first "
        "trading day on/after filing; offsets in trading days.",
        "",
        "## SURVIVORSHIP BIAS — read first (audit-corrected)",
        "",
        f"**Pipeline attrition:** {len(events)} mapped events → "
        f"{len(eligible)} price-eligible (dropped {n_dropped}: "
        f"no price series: {drops['no_data']}, "
        f"no trading day within {MAX_DAY0_LAG_CAL_DAYS} days of filing: "
        f"{drops['no_day0']}, "
        f"series ends before day +60: {drops['incomplete_window']}, "
        f"no IWM: {drops['no_iwm']}) → {len(kept)} after the 30-day "
        f"overlap filter (dropped {n_overlap_dropped}) → "
        f"{len(records)} analyzed (seed-42 sample, PREREG order: "
        "eligibility → overlap → sample).",
        "",
        "**Two survivorship channels, quantified:** (1) CIK→ticker mapping "
        "uses today's company_tickers.json, which only lists issuers with "
        "a ticker NOW — issuers deregistered before the study date never "
        "enter the sample: "
        + ", ".join(f"{fam}: {c['unmapped']}/{c['total']} "
                    f"({100 * c['excluded_share']:.0f}%) excluded"
                    for fam, c in sorted(surv.items())) +
        ". Bankruptcy (1.03) events are almost entirely erased. "
        "(2) The Nasdaq price API has no data for OTC/pink-sheet and many "
        "delisted symbols (verified: retested no-data tickers return "
        "definitive 400s). Both channels preferentially remove the worst "
        "outcomes: **every number below is biased upward — the true "
        "post-event drift for the full filing population is more negative "
        "than reported, and the surviving sample over-represents "
        "companies still listed today.**",
        "",
        "## Day-0 convention sensitivity (audit requirement)",
        "",
        (f"- PREREG anchor close[0]: mean {fmt_pct(g['mean'])} "
         f"(t = {fmt_t(g['t'])}, n = {g['n']}). Filings accepted "
         "pre-market/intraday put the announcement crash BEFORE the "
         "anchor (e.g. PCG 2019-01-14: −52% pre-market crash excluded, "
         "event then measures +114.6% 'drift'); after-hours filings put "
         "it after."),
        (f"- Alternative anchor close[-1] (last close strictly before "
         f"filing date): mean {fmt_pct(sens['mean']) if sens else 'n/a'} "
         f"(t = {fmt_t(sens['t']) if sens else 'n/a'}, "
         f"n = {sens['n'] if sens else 0}, "
         f"median {fmt_pct(sens['median']) if sens else 'n/a'}). "
         "The PREREG gate is evaluated on the close[0] anchor only."),
        "",
        "## Deployment gate (in-sample only)",
        "",
        f"- Pooled mean abnormal close[0]→close[+60]: "
        f"**{fmt_pct(g['mean'])}** (t = {fmt_t(g['t'])}, "
        f"n = {g['n']})",
        f"- Requirement: ≤ −3.00% with |t| ≥ 2 → "
        f"{'MET' if g['mean'] is not None and g['mean'] <= GATE_MEAN_THRESHOLD and g['t'] is not None and abs(g['t']) >= GATE_T_THRESHOLD else 'NOT MET'}",
        f"- Negative-mean years: {neg_years} of 7 (need ≥ 5) → "
        f"{'MET' if neg_years >= GATE_NEG_YEARS_MIN else 'NOT MET'}",
        f"- **In-sample gate: {'PASSED' if passed else 'FAILED'}** "
        "(2026 holdout still pending — auditor's job, after audit)",
        "",
        "## Results",
        "",
        md_table("Pooled", [("all events", pooled)]),
        md_table("By form family", by_family),
        md_table("By exact form", by_form),
        md_table("By dollar-volume tercile (close×volume, days −30..−1)",
                 by_terc),
        md_table("By year", by_year),
        "## Notes",
        "",
        "- y1 = close[0]→close[+5]; y2 = close[+5]→close[+60]; "
        "gate = close[0]→close[+60]; all minus the same-window IWM return.",
        "- Portfolio realism (per PREREG): the paper bot is long-only, so the "
        "tradeable expression is an AVOID list / score penalty (or long puts "
        "conceptually). Raw drift is reported honestly; no borrow or "
        "liquidity modeling.",
        "- Filing date ≠ market-hours timestamp; day-0 convention may "
        "straddle the immediate reaction (fixed in PREREG regardless).",
        "- Dollar-volume terciles computed only over events with ≥1 pre-event "
        "trading day; the smallest tercile is the least tradeable.",
        "- Medians are reported alongside means because small-cap abnormal "
        "returns are heavy-tailed.",
    ]
    with open(RESULTS_MD, "w") as f:
        f.write("\n".join(md) + "\n")
    print("wrote results.json and results.md", flush=True)


if __name__ == "__main__":
    main()
