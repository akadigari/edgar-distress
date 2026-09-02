#!/usr/bin/env python3
"""Tradeability re-test of the frozen v2 distress sets (lane A).

Implements tradeability_PREREG.md (commit 62d6a9d) mechanically. Nothing in
here reopens v2's gate: results.md stands. This characterizes a signal that
is dead for the long-only paper bot and defines a forward estimand for the
distress log. Research output only; never advice.

Inputs (frozen): results.json.gz (800 in-sample records), results_2026.json
(494 confirmation records), the v2/v1 close caches (read-only) and the
opens cache written by fetch_opens.py (Yahoo v8, opens only).

Per record and anchor the stock drift d is the abnormal return vs IWM
(anchor -> close[+60]); PRIMARY carries a truncated series flat, SECONDARY
appends -55% at the last close when delisting evidence exists (as v2).

  net_put_return_on_notional = -0.5 * d - s * m - 1.30 * c / notional

Audit fix 2026-09-02 (see enrich): the binding $3.00 options-eligibility
proxy is v2's close[0] exactly as pre-registered; the Yahoo-basis proxy
the first build used is reported as a sensitivity only.

Pure stdlib (pandas segfaults on this machine).
"""
import bisect
import datetime as dt
import gzip
import json
import math
import os
import statistics
import sys

import driftstudy as ds

BASE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get(
    "EDGAR_SCRATCH",
    "/private/tmp/claude-501/-Users-kadigari/"
    "b916cb25-0437-4dc6-b367-30904919492b/scratchpad")
V2_PRICES = os.path.join(SCRATCH, "edgar-signal-v2", "cache", "prices")
V1_PRICES = os.path.join(SCRATCH, "edgar-signal", "prices")
OPENS_CACHE = os.path.join(SCRATCH, "edgar-signal-v2", "cache", "opens")
OUT_JSON = os.path.join(BASE, "tradeability.json")
OUT_MD = os.path.join(BASE, "tradeability.md")

# ---- frozen by tradeability_PREREG.md -------------------------------------
TIER_FLOORS = {"T1": 1_000_000.0, "T5": 5_000_000.0, "T20": 20_000_000.0}
TIER_ORDER = ("T1", "T5", "T20")
SPREAD_COMMITTED = {"T1": 1.00, "T5": 0.33, "T20": 0.17}
SPREAD_RAW_MEDIAN = {"T1": 1.08, "T5": 0.82, "T20": 0.11}   # sensitivity
PREMIUM_FRACTION = 0.10
PREMIUM_SENSITIVITY = (0.05, 0.20)
COMMISSION_ROUND_TRIP = 1.30
CONTRACTS = 1
NOTIONAL = 1000.0
PUT_DELTA = 0.5
PROXY_MIN_CLOSE = 3.00
READ_PUT_MEAN = 0.05        # put-side: mean net <= +5% -> no edge
READ_STOCK_MEAN = -0.05     # stock-side: mean d_net > -5% -> no edge
READ_T = 2.0
VERDICT_CELL = {"tier": "T5", "anchor": "open1", "treatment": "primary",
                "proxy": True}
VERDICT_NO_EDGE = "no tradeable edge in the frozen sets"
STEP_ARTIFACT_RATIO = ds.STEP_ARTIFACT_RATIO
CALIBRATION = {"HIMS": "T20", "RILY": "T20", "HLIT": "T5",
               "HUBG": "T5", "VERI": "T1", "BALY": "T1"}
CALIBRATION_ASOF = dt.date(2026, 9, 1)
# ---------------------------------------------------------------------------

COMMISSION_ON_NOTIONAL = COMMISSION_ROUND_TRIP * CONTRACTS / NOTIONAL


def cost_on_notional(spread, premium):
    return spread * premium + COMMISSION_ON_NOTIONAL


def net_put_return(drift, spread, premium):
    return -PUT_DELTA * drift - cost_on_notional(spread, premium)


def stock_side_net_drift(drift, spread, premium):
    """d_net = d + costs expressed in stock-drift units (divide by delta)."""
    return drift + cost_on_notional(spread, premium) / PUT_DELTA


# ------------------------------------------------------------------ loading

def load_json(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as fh:
        return json.load(fh)


def load_close_series(ticker):
    """Closes exactly as v2 saw them: v2 cache first, then v1 cache."""
    name = ds.cache_name(ticker)
    for root in (V2_PRICES, V1_PRICES):
        path = os.path.join(root, name)
        if os.path.exists(path):
            cached = load_json(path)
            if cached.get("series"):
                return cached["series"]
    return None


def load_open_series(ticker):
    path = os.path.join(OPENS_CACHE, ds.cache_name(ticker))
    if not os.path.exists(path):
        return None, "opens_not_fetched"
    cached = load_json(path)
    if not cached.get("series"):
        return None, "yahoo_no_symbol"
    return cached["series"], None


def leg_open(open_series, open_dates, date_iso):
    """Open on date_iso, else the nearest prior date (v2's IWM convention)."""
    if date_iso in open_series and open_series[date_iso][0]:
        return open_series[date_iso][0]
    i = bisect.bisect_right(open_dates, date_iso) - 1
    while i >= 0:
        o = open_series[open_dates[i]][0]
        if o:
            return o
        i -= 1
    return None


# ------------------------------------------------------------- per record

def enrich(rec, iwm_dates, iwm_map, iwm_open, iwm_open_dates):
    """Attach close0, proxy flag, tier flags and both anchors' drifts."""
    series = load_close_series(rec["ticker"])
    if series is None:
        raise RuntimeError(f"no close series cached for {rec['ticker']}")
    traded = sorted(d for d, v in series.items() if v[1])
    i0 = bisect.bisect_left(traded, rec["day0"])
    if i0 >= len(traded) or traded[i0] != rec["day0"]:
        raise RuntimeError(f"day0 {rec['day0']} not a traded row for "
                           f"{rec['ticker']}")
    close0 = series[rec["day0"]][0]
    last_close = series[rec["last_obs"]][0] if rec["truncated"] else None
    p60 = last_close if rec["truncated"] else series[rec["day60"]][0]
    imputed = bool(rec["truncated"] and rec["delist_evidence"])
    p60_imp = last_close * (1 + ds.DELIST_IMPUTED_RETURN) if imputed else p60
    m0 = ds.iwm_leg_close(iwm_dates, iwm_map, rec["day0"])
    m60 = ds.iwm_leg_close(iwm_dates, iwm_map, rec["day60"])

    # Recompute the close[0] anchor and require it to match v2 to the bit.
    check = (p60 / close0 - 1) - (m60 / m0 - 1)
    if abs(check - rec["gate"]) > 1e-9:
        raise RuntimeError(f"close[0] recompute mismatch for {rec['ticker']} "
                           f"{rec['day0']}: {check} vs {rec['gate']}")

    # BASIS NOTE: neither close source is reliably raw. Nasdaq-sourced v2
    # series fetched after a later reverse split are restated (KIDZ 461.98
    # on 2026-03-31 vs 30.80 traded; BYND 24.25 on 2026-03-16 vs 0.81
    # traded), and Yahoo rows are restated for some splits and not others
    # (FEED 28.56 on 2026-03-31 vs 2.38 traded, Yahoo applied its 1:12 of
    # 2026-09-01; BYND's 1:30 of 2026-08-14 not applied on day 0). A
    # split-consistent traded price is therefore not mechanically
    # recoverable from these two sources. AUDIT FIX (2026-09-02): the
    # binding $3.00 proxy is the literal pre-registered rule, v2's close[0]
    # (PREREG sections 2 and 4); the Yahoo-basis flag (the first build's
    # binding rule, never amended into PREREG) and a both-bases flag
    # (eligible only if BOTH sources show >= $3.00, robust to a reverse
    # split restated in either one) are reported as sensitivities only.
    # The overnight gap close[0] -> open[+1] is measured INSIDE the Yahoo
    # series (same basis on consecutive days) and chained onto v2's own
    # 0->60 return so the split basis cancels; that part is unaffected.
    opens, why = load_open_series(rec["ticker"])
    y0 = opens.get(rec["day0"]) if opens else None
    yahoo_close0 = y0[1] if y0 and y0[1] and y0[1] > 0 else None
    close0_yahoo = yahoo_close0 if yahoo_close0 else close0

    out = {
        "ticker": rec["ticker"], "cik": rec["cik"], "adsh": rec["adsh"],
        "filing_date": rec["filing_date"], "form_label": rec["form_label"],
        "family": rec["family"], "day0": rec["day0"], "day60": rec["day60"],
        "truncated": rec["truncated"], "imputed": imputed,
        "dollar_vol": rec["dollar_vol"], "close0": close0,
        "close0_yahoo": close0_yahoo,
        "close0_yahoo_basis": "yahoo" if yahoo_close0 else "v2_series",
        "proxy_eligible": close0 >= PROXY_MIN_CLOSE,           # binding
        "proxy_eligible_yahoo_basis": close0_yahoo >= PROXY_MIN_CLOSE,
        "proxy_eligible_both_bases": (close0 >= PROXY_MIN_CLOSE
                                      and close0_yahoo >= PROXY_MIN_CLOSE),
        "tiers": [t for t in TIER_ORDER if rec["dollar_vol"] is not None
                  and rec["dollar_vol"] >= TIER_FLOORS[t]],
        "d_close0_primary": rec["gate"],
        "d_close0_secondary": rec["gate_imp"],
        "day1": None, "open1": None, "overnight_gap": None,
        "open1_exclusion": None,
        "d_open1_primary": None, "d_open1_secondary": None,
    }

    if i0 + 1 >= len(traded):
        out["open1_exclusion"] = "no_traded_day_after_day0"
        return out
    day1 = traded[i0 + 1]
    out["day1"] = day1
    if opens is None:
        out["open1_exclusion"] = why
        return out
    if yahoo_close0 is None:
        out["open1_exclusion"] = "no_yahoo_close_on_day0"
        return out
    row = opens.get(day1)
    o1 = row[0] if row else None
    if not o1 or o1 <= 0:
        out["open1_exclusion"] = "no_open_on_day1"
        return out
    gap = o1 / yahoo_close0          # same-source overnight ratio
    if gap >= STEP_ARTIFACT_RATIO or gap <= 1 / STEP_ARTIFACT_RATIO:
        out["open1_exclusion"] = "open_step_artifact_vs_close0"
        return out
    mo1 = leg_open(iwm_open, iwm_open_dates, day1)
    m0_y = iwm_open.get(rec["day0"], [None, None])[1]
    if not mo1 or not m0_y:
        out["open1_exclusion"] = "no_iwm_open"
        return out
    iwm_gap = mo1 / m0_y
    out["open1"] = o1
    out["overnight_gap"] = gap
    # stock: open[+1] -> close[+60] = (close0 -> close60 in v2 basis) / gap
    out["d_open1_primary"] = ((p60 / close0) / gap - 1) \
        - ((m60 / m0) / iwm_gap - 1)
    out["d_open1_secondary"] = ((p60_imp / close0) / gap - 1) \
        - ((m60 / m0) / iwm_gap - 1)
    return out


# ------------------------------------------------------------------- stats

def drift_key(anchor, treatment):
    return f"d_{anchor}_{treatment}"


def cell_stats(rows, key, spread, premium):
    """n, drift stats, and net-of-cost stats for one cell."""
    vals = [r[key] for r in rows if r[key] is not None]
    n = len(vals)
    if n == 0:
        return {"n": 0}
    drift = ds.group_stats([{"x": v} for v in vals], "x")
    nets = [{"ticker": r["ticker"],
             "net": net_put_return(r[key], spread, premium),
             "dnet": stock_side_net_drift(r[key], spread, premium)}
            for r in rows if r[key] is not None]
    net = ds.group_stats(nets, "net")
    dnet = ds.group_stats(nets, "dnet")
    clus_d = ds.clustered_t([{"ticker": x["ticker"], "d": v}
                             for x, v in zip(nets, vals)], "d")
    clus_net = ds.clustered_t(nets, "net")
    return {
        "n": n,
        "mean_abnormal": drift["mean"], "t_plain": drift["t"],
        "t_clustered": clus_d["t"] if clus_d else None,
        "n_tickers": clus_d["n_clusters"] if clus_d else n,
        "median_abnormal": drift["median"],
        "pct_negative": sum(1 for v in vals if v < 0) / n,
        "spread": spread, "premium": premium,
        "cost_on_notional": cost_on_notional(spread, premium),
        "net_mean": net["mean"], "net_t_plain": net["t"],
        "net_t_clustered": clus_net["t"] if clus_net else None,
        "net_median": net["median"],
        "net_pct_positive": sum(1 for x in nets if x["net"] > 0) / n,
        "stock_side_dnet_mean": dnet["mean"], "stock_side_dnet_t": dnet["t"],
    }


def select(rows, tier, proxy, proxy_field="proxy_eligible"):
    if tier == "unknown":
        picked = [r for r in rows if r["dollar_vol"] is None]
    elif tier == "all":
        picked = list(rows)
    else:
        picked = [r for r in rows if tier in r["tiers"]]
    return [r for r in picked if r[proxy_field]] if proxy else picked


PROXY_SENSITIVITY_FIELDS = ("proxy_eligible_yahoo_basis",
                            "proxy_eligible_both_bases")


def proxy_basis_sensitivity(rows_by_set):
    """Verdict cell re-run with the $3.00 proxy on each alternative price
    basis (sensitivity only; the binding flag is v2's close[0]), plus which
    T5 records flip and how many records show a >20% basis disagreement."""
    out = {}
    for label, rows in rows_by_set.items():
        entry = {
            "basis_disagreement_records": sorted({
                r["ticker"] for r in rows
                if r["close0_yahoo_basis"] == "yahoo"
                and abs(math.log(r["close0_yahoo"] / r["close0"])) > 0.2}),
        }
        for field in PROXY_SENSITIVITY_FIELDS:
            flips = [r for r in rows if r["proxy_eligible"] != r[field]]
            sub = select(rows, "T5", True, field)
            entry[field] = {
                "flips_total": len(flips),
                "flips_in_T5": sorted({
                    f"{r['ticker']} {r['day0']}" for r in flips
                    if "T5" in r["tiers"]}),
                "T5_open1_primary": cell_stats(
                    sub, drift_key("open1", "primary"),
                    SPREAD_COMMITTED["T5"], PREMIUM_FRACTION),
                "T5_close0_primary": cell_stats(
                    sub, drift_key("close0", "primary"),
                    SPREAD_COMMITTED["T5"], PREMIUM_FRACTION),
            }
        out[label] = entry
    return out


def premium_floor_sensitivity(rows_by_set):
    """POST-HOC sensitivity (audit 2026-09-02), verdict cell only, cannot
    touch the verdict line: the pre-registered delta-only formula lets a
    long put 'lose' 0.5 x d without limit (LWLG +172% -> -89% of notional),
    but a bought put cannot lose more than premium plus costs. Per-event
    net floored at -(m + s*m + commission) = -13.4% of notional."""
    floor = -(PREMIUM_FRACTION + cost_on_notional(SPREAD_COMMITTED["T5"],
                                                  PREMIUM_FRACTION))
    out = {"floor_on_notional": floor}
    key = drift_key(VERDICT_CELL["anchor"], VERDICT_CELL["treatment"])
    for label, rows in rows_by_set.items():
        sub = [r for r in select(rows, VERDICT_CELL["tier"],
                                 VERDICT_CELL["proxy"]) if r[key] is not None]
        nets = [{"ticker": r["ticker"],
                 "net": max(floor, net_put_return(
                     r[key], SPREAD_COMMITTED["T5"], PREMIUM_FRACTION))}
                for r in sub]
        st = ds.group_stats(nets, "net")
        cl = ds.clustered_t(nets, "net")
        out[label] = {"n": st["n"], "net_mean": st["mean"],
                      "net_t_plain": st["t"],
                      "net_t_clustered": cl["t"] if cl else None,
                      "events_floored": sum(1 for x in nets
                                            if x["net"] == floor)}
    return out


def large_overnight_gaps(rows_by_set, limit=3.0):
    """Same-source overnight moves beyond 3x either way, for audit."""
    return {label: [{"ticker": r["ticker"], "day0": r["day0"],
                     "gap": r["overnight_gap"], "tiers": r["tiers"]}
                    for r in rows if r["overnight_gap"] is not None
                    and (r["overnight_gap"] >= limit
                         or r["overnight_gap"] <= 1 / limit)]
            for label, rows in rows_by_set.items()}


def spread_for(tier, variant):
    table = SPREAD_COMMITTED if variant == "committed" else SPREAD_RAW_MEDIAN
    return table.get(tier, SPREAD_COMMITTED["T1"])   # unknown/all: T1 floor


def build_grid(rows):
    grid = {}
    for tier in (*TIER_ORDER, "unknown", "all"):
        for proxy in (True, False):
            sub = select(rows, tier, proxy)
            for anchor in ("close0", "open1"):
                for treatment in ("primary", "secondary"):
                    key = drift_key(anchor, treatment)
                    for variant in ("committed", "raw_median"):
                        s = spread_for(tier, variant)
                        for m in (PREMIUM_FRACTION, *PREMIUM_SENSITIVITY):
                            name = (f"{tier}|proxy_{'on' if proxy else 'off'}"
                                    f"|{anchor}|{treatment}|s_{variant}"
                                    f"|m_{m:.2f}")
                            grid[name] = cell_stats(sub, key, s, m)
    return grid


def exclusions_by_tier(rows):
    out = {}
    for tier in (*TIER_ORDER, "unknown", "all"):
        for proxy in (True, False):
            sub = select(rows, tier, proxy)
            reasons = {}
            for r in sub:
                if r["open1_exclusion"]:
                    reasons[r["open1_exclusion"]] = \
                        reasons.get(r["open1_exclusion"], 0) + 1
            out[f"{tier}|proxy_{'on' if proxy else 'off'}"] = {
                "records": len(sub),
                "excluded_from_open1": sum(reasons.values()),
                "reasons": reasons,
                "tickers_excluded": sorted({
                    r["ticker"] for r in sub if r["open1_exclusion"]}),
            }
    return out


# ----------------------------------------------------------------- verdict

def cell_name(tier, proxy, anchor, treatment, variant="committed",
              m=PREMIUM_FRACTION):
    return (f"{tier}|proxy_{'on' if proxy else 'off'}|{anchor}|{treatment}"
            f"|s_{variant}|m_{m:.2f}")


def read_one_set(cell):
    """Apply section (6) to one set's verdict cell. True means no edge."""
    if cell.get("n", 0) < 2 or cell.get("net_t_plain") is None:
        return {"put_side_no_edge": True, "stock_side_no_edge": True,
                "agree": True, "no_edge": True,
                "literal_brief_no_edge": True, "reason": "n<2 or t undefined"}
    mu, t = cell["net_mean"], cell["net_t_plain"]
    mu_s, t_s = cell["stock_side_dnet_mean"], cell["stock_side_dnet_t"]
    put_side = (mu <= READ_PUT_MEAN) or (abs(t) < READ_T)
    stock_side = (mu_s > READ_STOCK_MEAN) or (abs(t_s) < READ_T)
    literal = (mu > -READ_PUT_MEAN) or (abs(t) < READ_T)
    agree = put_side == stock_side
    return {"put_side_no_edge": put_side, "stock_side_no_edge": stock_side,
            "agree": agree,
            "no_edge": (put_side if agree else True),
            "literal_brief_no_edge": literal,
            "net_mean": mu, "net_t": t,
            "stock_side_dnet_mean": mu_s, "stock_side_dnet_t": t_s}


def apply_read(grids):
    name = cell_name(VERDICT_CELL["tier"], VERDICT_CELL["proxy"],
                     VERDICT_CELL["anchor"], VERDICT_CELL["treatment"])
    reads = {label: read_one_set(grids[label][name])
             for label in ("in_sample", "confirmation")}
    no_edge_all = all(r["no_edge"] for r in reads.values())
    survives = [label for label, r in reads.items() if not r["no_edge"]]
    if no_edge_all:
        verdict = VERDICT_NO_EDGE
        kill_n = 40
    else:
        pretty = {"in_sample": "in-sample", "confirmation": "confirmation"}
        verdict = ("cost-adjusted drift survives in "
                   + " and ".join(pretty[s] for s in survives))
        kill_n = 80
    return {"cell": name, "per_set": reads, "verdict_line": verdict,
            "forward_ledger_kill_n": kill_n,
            "note": ("Read on T5 / open[+1] / PRIMARY / proxy on / s=0.33 / "
                     "m=0.10 / c=1 exactly as pre-registered; put-side and "
                     "stock-side conditions both evaluated, conservative "
                     "reading wins on disagreement.")}


# ------------------------------------------------------- calibration check

def calibration_dollar_vol():
    """Recompute each calibration ticker's dollar_vol with v2's definition
    (mean of close*volume over traded rows in the 30 calendar days before
    the as-of date). PREREG constants stand regardless; discrepancies are
    footnoted."""
    lo = (CALIBRATION_ASOF - dt.timedelta(days=ds.PRE_WINDOW_CAL_DAYS)) \
        .isoformat()
    hi = CALIBRATION_ASOF.isoformat()
    out = {}
    for tkr, band in CALIBRATION.items():
        series, why = load_open_series(tkr)
        if series is None:
            out[tkr] = {"prereg_band": band, "recomputed": None, "note": why}
            continue
        dvs = [row[1] * row[2] for d, row in series.items()
               if lo <= d < hi and row[1] and row[2]]
        dv = statistics.fmean(dvs) if dvs else None
        if dv is None:
            recomputed = None
        elif dv >= TIER_FLOORS["T20"]:
            recomputed = "T20"
        elif dv >= TIER_FLOORS["T5"]:
            recomputed = "T5"
        elif dv >= TIER_FLOORS["T1"]:
            recomputed = "T1"
        else:
            recomputed = "below_T1"
        out[tkr] = {"prereg_band": band, "dollar_vol_recomputed": dv,
                    "recomputed_band": recomputed,
                    "matches": recomputed == band}
    return out


# ------------------------------------------------------------- reporting

def pct(x):
    return "n/a" if x is None else f"{100 * x:+.1f}%"


def tstat(x):
    return "n/a" if x is None else f"{x:+.2f}"


def headline_table(grids):
    lines = [
        "| set | tier | anchor | treatment | n | mean abn 0->60 | t | "
        "clust t | median | % neg | s | net-of-cost mean | net t | net clust t |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    labels = (("in_sample", "IS 2019-25"), ("confirmation", "C 2026"))
    for label, short in labels:
        for tier in TIER_ORDER:
            for anchor, aname in (("close0", "close[0]"),
                                  ("open1", "open[+1]")):
                for treatment, tname in (("primary", "PRIMARY"),
                                         ("secondary", "SECONDARY")):
                    c = grids[label][cell_name(tier, True, anchor, treatment)]
                    if c["n"] == 0:
                        lines.append(f"| {short} | {tier} | {aname} | {tname} "
                                     "| 0 | | | | | | | | | |")
                        continue
                    lines.append(
                        f"| {short} | {tier} | {aname} | {tname} | {c['n']} | "
                        f"{pct(c['mean_abnormal'])} | {tstat(c['t_plain'])} | "
                        f"{tstat(c['t_clustered'])} | "
                        f"{pct(c['median_abnormal'])} | "
                        f"{100 * c['pct_negative']:.0f}% | "
                        f"{100 * c['spread']:.0f}% | {pct(c['net_mean'])} | "
                        f"{tstat(c['net_t_plain'])} | "
                        f"{tstat(c['net_t_clustered'])} |")
    return "\n".join(lines)


def write_markdown(results):
    grids = results["grids"]
    read = results["read"]
    ex = results["open1_exclusions"]
    cal = results["calibration_check"]
    v = VERDICT_CELL
    is_cell = grids["in_sample"][read["cell"]]
    c_cell = grids["confirmation"][read["cell"]]
    is_read = read["per_set"]["in_sample"]
    c_read = read["per_set"]["confirmation"]

    def sens_line(label):
        g = grids[label]
        parts = []
        for variant, m in (("committed", 0.05), ("committed", 0.20),
                           ("raw_median", 0.10)):
            c = g[cell_name("T5", True, "open1", "primary", variant, m)]
            parts.append(f"s={c['spread']:.2f}, m={m:.2f}: "
                         f"{pct(c['net_mean'])} (t {tstat(c['net_t_plain'])})")
        off = g[cell_name("T5", False, "open1", "primary")]
        parts.append(f"proxy off (n={off['n']}): {pct(off.get('net_mean'))} "
                     f"(t {tstat(off.get('net_t_plain'))})")
        return "; ".join(parts)

    def excl_line(label):
        e = ex[label]
        return ", ".join(
            f"{tier} {e[f'{tier}|proxy_on']['excluded_from_open1']}/"
            f"{e[f'{tier}|proxy_on']['records']}"
            for tier in TIER_ORDER)

    def excl_reasons(label):
        e = ex[label]["all|proxy_off"]
        return ", ".join(f"{k}: {n}" for k, n in sorted(e["reasons"].items()))

    cal_lines = []
    for tkr, c in cal.items():
        dv = c.get("dollar_vol_recomputed")
        cal_lines.append(
            f"{tkr} prereg {c['prereg_band']} / recomputed "
            f"{c.get('recomputed_band') or 'n/a'}"
            + (f" (${dv / 1e6:.1f}M/day)" if dv else ""))
    unknown_is = grids["in_sample"][cell_name("unknown", False, "close0",
                                              "primary")]
    unknown_c = grids["confirmation"][cell_name("unknown", False, "close0",
                                                "primary")]
    all_is = grids["in_sample"][cell_name("all", False, "open1", "primary")]
    all_c = grids["confirmation"][cell_name("all", False, "open1", "primary")]

    md = [
        "# EDGAR distress v2: tradeability re-test of the frozen sets (lane A)",
        "",
        f"Computed {results['computed_utc']} per tradeability_PREREG.md "
        "(commit 62d6a9d, registered before any cost-adjusted number was "
        "computed). This characterizes a signal that is DEAD for the "
        "long-only paper bot and defines a forward estimand for the distress "
        "log. It does not rescue v2's gate (results.md: GATE FAILED stands). "
        "No options, no shorting, no capital. Research output, not advice.",
        "",
        "## Headline table (options-eligibility proxy ON: close[0] >= $3.00)",
        "",
        "Abnormal drift = stock return anchor -> close[+60] minus the same-"
        "window IWM return, as in v2. Net-of-cost = -0.5 x drift - s x m - "
        "$1.30/$1,000, m = 0.10, c = 1, s = the pre-committed spread constant "
        "for the tier (T1 100% is untradeable by construction). All numbers "
        "are % of a $1,000 put notional; a positive net means the put made "
        "money in the delta-only model. Tiers are nested (T20 within T5 "
        "within T1).",
        "",
        headline_table(grids),
        "",
        "## Verdict (pre-registered read, section 6)",
        "",
        f"Cell: tier {v['tier']}, anchor open[+1], PRIMARY, proxy on, "
        f"s = {SPREAD_COMMITTED['T5']:.2f}, m = {PREMIUM_FRACTION:.2f}, "
        f"c = {CONTRACTS}.",
        "",
        f"- In-sample: n = {is_cell['n']}, net mean {pct(is_cell.get('net_mean'))}"
        f", t {tstat(is_cell.get('net_t_plain'))}; put-side no-edge = "
        f"{is_read['put_side_no_edge']}, stock-side no-edge = "
        f"{is_read['stock_side_no_edge']} (d_net mean "
        f"{pct(is_read.get('stock_side_dnet_mean'))}, t "
        f"{tstat(is_read.get('stock_side_dnet_t'))}); agree = "
        f"{is_read['agree']} -> no edge = {is_read['no_edge']}.",
        f"- Confirmation: n = {c_cell['n']}, net mean {pct(c_cell.get('net_mean'))}"
        f", t {tstat(c_cell.get('net_t_plain'))}; put-side no-edge = "
        f"{c_read['put_side_no_edge']}, stock-side no-edge = "
        f"{c_read['stock_side_no_edge']} (d_net mean "
        f"{pct(c_read.get('stock_side_dnet_mean'))}, t "
        f"{tstat(c_read.get('stock_side_dnet_t'))}); agree = "
        f"{c_read['agree']} -> no edge = {c_read['no_edge']}.",
        "",
        f"**VERDICT: {read['verdict_line']}** -> forward distress-log ledger "
        f"kill N = {read['forward_ledger_kill_n']}. Nothing else changes: no "
        "deployment, no options, no shorting; v2's gate verdict is untouched.",
        "",
        "## Data notes",
        "",
        f"- Sensitivities at the verdict cell, in-sample: {sens_line('in_sample')}.",
        f"- Sensitivities at the verdict cell, confirmation: "
        f"{sens_line('confirmation')}.",
        "- The literal brief wording (mean > -5% OR |t| < 2 on the put's net "
        "return) reads no-edge = "
        f"{is_read['literal_brief_no_edge']} (in-sample) / "
        f"{c_read['literal_brief_no_edge']} (confirmation); it is reported "
        "for transparency only, the pre-registered dual (put-side / "
        "stock-side) reading above is the one that binds.",
        f"- open[+1] exclusions (excluded/records, proxy on): in-sample "
        f"{excl_line('in_sample')}; confirmation {excl_line('confirmation')}. "
        f"Reasons across all records: in-sample {excl_reasons('in_sample')}; "
        f"confirmation {excl_reasons('confirmation')}. Excluded tickers are "
        "listed per tier in tradeability.json (open1_exclusions). Exclusion "
        "applies to the open[+1] anchor only; the close[0] anchor uses every "
        "record.",
        f"- 'unknown' dollar_vol bucket: in-sample n = {unknown_is['n']}, "
        f"confirmation n = {unknown_c['n']}; never included in any tier "
        "(numbers in tradeability.json).",
        f"- For continuity, the untiered 'all records' open[+1] PRIMARY cell: "
        f"in-sample n = {all_is['n']} mean abn {pct(all_is.get('mean_abnormal'))} "
        f"(t {tstat(all_is.get('t_plain'))}), confirmation n = {all_c['n']} "
        f"mean abn {pct(all_c.get('mean_abnormal'))} (t "
        f"{tstat(all_c.get('t_plain'))}); no spread constant is defined below "
        "T1 so its net-of-cost column uses the 100% floor and is not "
        "meaningful.",
        "- Opens: Yahoo v8 chart API (bare Mozilla/5.0 UA, 2.5 s pacing, "
        "query1/query2 fallback); day +1 = the next traded row after day 0 "
        "in the v2 close series (zero-volume placeholder rows on OTC names "
        "are not trading days; this only moves day +1 for untiered names, "
        "plus AEAE in T1). PRICE-BASIS DEFECT: the two close sources are "
        "restated for later reverse splits inconsistently. Nasdaq-sourced "
        "v2 series fetched after the split are restated (KIDZ $461.98 on "
        "2026-03-31 vs $30.80 traded; DBGI $72 vs $1.80; BYND $24.25 on "
        "2026-03-16 vs $0.81 traded), and Yahoo rows are restated for some "
        "splits (FEED $28.56 on 2026-03-31 vs $2.38 traded, its 1:12 of "
        "2026-09-01) but not others (BYND's 1:30 of 2026-08-14). Dividing "
        "a Yahoo open into a v2 close therefore produced phantom 10-50x "
        "overnight moves, so the overnight gap close[0] -> open[+1] is "
        "measured inside the Yahoo series (same basis on consecutive days) "
        "and chained onto v2's own 0->60 return; the IWM leg is treated "
        "identically (v1-cache and Yahoo IWM closes agree to 1e-7). A "
        "same-source gap >= 50x is excluded as an artifact (v2 audit-fix-D "
        "guard). dollar_vol is basis-invariant (both sources restate volume "
        "inversely) and is used verbatim.",
        "- $3.00 proxy basis (AUDIT FIX 2026-09-02): the first build "
        "evaluated the proxy on the Yahoo day-0 close, calling it raw; FEED "
        "shows that is false and that no mechanical rule recovers the "
        "traded price from these two sources. The binding flag is now the "
        "literal pre-registered rule, v2's close[0] >= $3.00 (PREREG "
        "sections 2 and 4; no amendment was ever filed for the Yahoo "
        "basis). Two alternative bases are reported as sensitivities: "
        "Yahoo day-0 close (the first build's rule) and both-bases "
        "(eligible only if v2 AND Yahoo show >= $3.00, robust to a reverse "
        "split restated in either source). Records whose flag flips vs the "
        "binding rule, and the verdict cell under each basis: "
        + " | ".join(
            f"{lab} {field.replace('proxy_eligible_', '')}: flips "
            f"{results['proxy_basis_sensitivity'][lab][field]['flips_total']}"
            " (T5: "
            + (", ".join(results['proxy_basis_sensitivity'][lab][field]
                         ['flips_in_T5']) or "none")
            + f"), T5/open[+1]/PRIMARY n="
            f"{results['proxy_basis_sensitivity'][lab][field]['T5_open1_primary'].get('n')} "
            f"net {pct(results['proxy_basis_sensitivity'][lab][field]['T5_open1_primary'].get('net_mean'))} "
            f"(t {tstat(results['proxy_basis_sensitivity'][lab][field]['T5_open1_primary'].get('net_t_plain'))})"
            for lab in ("in_sample", "confirmation")
            for field in PROXY_SENSITIVITY_FIELDS)
        + ". Records where the two sources disagree by more than 20% on "
        "the day-0 close: in-sample "
        + (", ".join(results['proxy_basis_sensitivity']['in_sample']
                     ['basis_disagreement_records']) or "none")
        + "; confirmation "
        + (", ".join(results['proxy_basis_sensitivity']['confirmation']
                     ['basis_disagreement_records']) or "none")
        + ". PAVM (in-sample T5) is restated in BOTH sources (1:15 of "
        "2023-12-07 and 1:30 of 2026-01-02 after the event) so every basis "
        "passes it; the proxy's survivor bias (PREREG section 2) is the "
        "governing caveat.",
        "- POST-HOC sensitivity (added by the 2026-09-02 audit, not in "
        "PREREG, cannot change the verdict line): the delta-only formula "
        "lets a long put 'lose' 0.5 x d without limit (LWLG +172% drift -> "
        "-89% of notional), while a bought put cannot lose more than "
        "premium plus costs. Flooring each event's net at "
        f"{pct(results['premium_floor_sensitivity_posthoc']['floor_on_notional'])}"
        " of notional in the verdict cell gives: "
        + "; ".join(
            f"{lab} n={results['premium_floor_sensitivity_posthoc'][lab]['n']} "
            f"net {pct(results['premium_floor_sensitivity_posthoc'][lab]['net_mean'])} "
            f"(t {tstat(results['premium_floor_sensitivity_posthoc'][lab]['net_t_plain'])}, "
            f"clust t {tstat(results['premium_floor_sensitivity_posthoc'][lab]['net_t_clustered'])}, "
            f"{results['premium_floor_sensitivity_posthoc'][lab]['events_floored']} events floored)"
            for lab in ("in_sample", "confirmation"))
        + ". Read against the same +5% / |t| 2 put-side rule the floored "
        "cell says no edge = "
        + " / ".join(
            str(results['premium_floor_sensitivity_posthoc'][lab]['net_mean']
                <= READ_PUT_MEAN
                or abs(results['premium_floor_sensitivity_posthoc'][lab]
                       ['net_t_plain'] or 0) < READ_T)
            for lab in ("in_sample", "confirmation"))
        + " (in-sample / confirmation); the omitted theta (60 days of decay "
        "on a 10% premium) works the other way and is not modeled.",
        "- Same-source overnight gaps beyond 3x either way (kept, listed for "
        "audit): "
        + "; ".join(
            f"{lab}: " + (", ".join(
                f"{g['ticker']} {g['day0']} x{g['gap']:.2f}"
                + (f" [{'/'.join(g['tiers'])}]" if g['tiers'] else "")
                for g in results['large_overnight_gaps_over_3x'][lab]) or "none")
            for lab in ("in_sample", "confirmation")) + ".",
        "- dollar_vol is v2's field verbatim. Note the v2 code computes the "
        "MEAN of close x volume over traded rows in the 30 calendar days "
        "before filing (driftstudy.compute_event uses statistics.fmean), "
        "while the PREREG text says 'median'; no recomputation was done, "
        "per PREREG (1).",
        "- Calibration-ticker band check (v2 definition as of 2026-09-01, "
        "Yahoo data): " + "; ".join(cal_lines) + ". Constants stand as "
        "pre-committed regardless.",
        "- Options-eligibility proxy (close[0] >= $3.00) is survivor-biased "
        "and cannot see whether a chain actually traded on day 0 (PREREG "
        "section 2). Spread constants are six 2026 quotes applied to "
        "2019-2026 events. Delta-only put model: no gamma, theta or vega. "
        "The v2 no-price attrition (upward bias) carries through unchanged; "
        "PRIMARY flat-carry biases toward zero.",
        "- Full grid (tiers x proxy on/off x anchor x treatment x spread "
        "variant x m) is in tradeability.json under grids.",
    ]
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    return headline_table(grids)


# -------------------------------------------------------------------- main

def main():
    in_sample = load_json(os.path.join(BASE, "results.json.gz"))["records"]
    confirmation = load_json(os.path.join(BASE, "results_2026.json"))["records"]
    iwm_map = load_json(os.path.join(V1_PRICES, "IWM.json"))["series"]
    iwm_dates = sorted(iwm_map)
    iwm_open, why = load_open_series("IWM")
    if iwm_open is None:
        print(f"IWM opens missing ({why}); run fetch_opens.py first",
              file=sys.stderr)
        return 1
    iwm_open_dates = sorted(iwm_open)

    rows = {
        "in_sample": [enrich(r, iwm_dates, iwm_map, iwm_open, iwm_open_dates)
                      for r in in_sample],
        "confirmation": [enrich(r, iwm_dates, iwm_map, iwm_open,
                                iwm_open_dates) for r in confirmation],
    }
    grids = {label: build_grid(rs) for label, rs in rows.items()}
    results = {
        "prereg": "tradeability_PREREG.md, commit 62d6a9d (frozen before "
                  "any cost-adjusted number was computed)",
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "constants": {
            "tier_floors": TIER_FLOORS, "spread_committed": SPREAD_COMMITTED,
            "spread_raw_median_sensitivity": SPREAD_RAW_MEDIAN,
            "premium_fraction": PREMIUM_FRACTION,
            "premium_sensitivity": PREMIUM_SENSITIVITY,
            "commission_round_trip_usd": COMMISSION_ROUND_TRIP,
            "contracts": CONTRACTS, "notional_usd": NOTIONAL,
            "put_delta": PUT_DELTA, "proxy_min_close": PROXY_MIN_CLOSE,
            "read": {"put_side_mean": READ_PUT_MEAN,
                     "stock_side_mean": READ_STOCK_MEAN, "t": READ_T},
            "verdict_cell": VERDICT_CELL,
        },
        "inputs": {"in_sample_records": len(in_sample),
                   "confirmation_records": len(confirmation)},
        "read": apply_read(grids),
        "open1_exclusions": {label: exclusions_by_tier(rs)
                             for label, rs in rows.items()},
        "calibration_check": calibration_dollar_vol(),
        "proxy_basis_sensitivity": proxy_basis_sensitivity(rows),
        "premium_floor_sensitivity_posthoc": premium_floor_sensitivity(rows),
        "large_overnight_gaps_over_3x": large_overnight_gaps(rows),
        "grids": grids,
        "records": rows,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=1, default=str)
    table = write_markdown(results)
    print(table)
    print()
    print(json.dumps(results["read"], indent=1))
    print("wrote tradeability.json and tradeability.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
