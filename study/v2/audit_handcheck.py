#!/usr/bin/env python3
"""Independent hand recompute for the tradeability lane (audit, 2026-09-02).

Does NOT import tradeability.py or driftstudy.py. Reads the raw caches
directly and rebuilds, for a handful of events and then for the whole
pre-registered verdict cell, every quantity in tradeability_PREREG.md:
day 0 / day +1 / day +60, close[0], open[+1], close[+60], the IWM legs,
the abnormal drift on both anchors, the net-of-cost put return, the
stock-side d_net, plain and ticker-clustered t. Then compares against the
records and grid cell stored in tradeability.json. Pure stdlib.
"""
import bisect
import gzip
import json
import math
import os
import statistics
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get(
    "EDGAR_SCRATCH",
    "/private/tmp/claude-501/-Users-kadigari/"
    "b916cb25-0437-4dc6-b367-30904919492b/scratchpad")
V2 = os.path.join(SCRATCH, "edgar-signal-v2", "cache", "prices")
V1 = os.path.join(SCRATCH, "edgar-signal", "prices")
OPENS = os.path.join(SCRATCH, "edgar-signal-v2", "cache", "opens")

# PREREG constants, typed in again by hand rather than imported.
S_T5 = 0.33
M = 0.10
COMMISSION = 1.30 / 1000.0
DELTA = 0.5
COST = S_T5 * M + COMMISSION            # 0.0343
T5_FLOOR = 5_000_000.0
PROXY_FLOOR = 3.00
D60 = 60

HAND_EVENTS = (("in_sample", "IRTC", "2019-03-04"),
               ("in_sample", "PAVM", "2021-11-16"),
               ("confirmation", "HUBG", "2026-02-05"),
               ("confirmation", "LWLG", "2026-01-20"))


def fname(t):
    return t.replace("/", "_").replace(".", "_") + ".json"


def closes(ticker):
    for root in (V2, V1):
        p = os.path.join(root, fname(ticker))
        if os.path.exists(p):
            c = json.load(open(p))
            if c.get("series"):
                return c["series"]
    raise SystemExit(f"no close series for {ticker}")


def opens(ticker):
    p = os.path.join(OPENS, fname(ticker))
    return json.load(open(p))["series"] if os.path.exists(p) else None


def prior_or_same(series_dates, series, date, idx):
    """Value at date, else at the nearest earlier date (IWM convention)."""
    i = bisect.bisect_right(series_dates, date) - 1
    return series[series_dates[i]][idx] if i >= 0 else None


def rebuild(rec, iwm, iwm_dates, iwm_y, iwm_y_dates):
    """Everything from raw caches for one frozen record."""
    ser = closes(rec["ticker"])
    traded = sorted(d for d, v in ser.items() if v[1])
    i0 = traded.index(rec["day0"])
    avail = traded[i0:]
    out = {"ticker": rec["ticker"], "day0": rec["day0"]}
    # day +60: 60th traded row after day 0, else the IWM calendar (v2 rule)
    if len(avail) >= D60 + 1:
        day60 = avail[D60]
        c60 = ser[day60][0]
    else:
        j = bisect.bisect_right(iwm_dates, avail[-1])
        cal = list(avail) + iwm_dates[j:]
        day60 = cal[D60]
        c60 = ser[avail[-1]][0]           # PRIMARY: carried flat
    c0 = ser[rec["day0"]][0]
    m0 = prior_or_same(iwm_dates, iwm, rec["day0"], 0)
    m60 = prior_or_same(iwm_dates, iwm, day60, 0)
    out.update(day60=day60, close0=c0, close60=c60, iwm0=m0, iwm60=m60,
               d_close0=(c60 / c0 - 1) - (m60 / m0 - 1))
    # open[+1]: next traded row's Yahoo open; gap measured inside Yahoo
    day1 = avail[1] if len(avail) > 1 else None
    yo = opens(rec["ticker"])
    yc0 = yo.get(rec["day0"], [None, None])[1] if yo else None
    o1 = yo.get(day1, [None])[0] if (yo and day1) else None
    myc0 = iwm_y.get(rec["day0"], [None, None])[1]
    mo1 = prior_or_same(iwm_y_dates, iwm_y, day1, 0) if day1 else None
    out.update(day1=day1, yahoo_close0=yc0, open1=o1, iwm_yahoo_close0=myc0,
               iwm_open1=mo1, d_open1=None)
    if yc0 and o1 and myc0 and mo1:
        stock = (c60 / c0) / (o1 / yc0) - 1        # = close60/open1 - 1
        mkt = (m60 / m0) / (mo1 / myc0) - 1        # = iwm60/iwm_open1 - 1
        out["d_open1"] = stock - mkt
        out["stock_leg_open1"] = stock
        out["iwm_leg_open1"] = mkt
    for key in ("d_close0", "d_open1"):
        d = out[key]
        if d is not None:
            out[f"net_{key}"] = -DELTA * d - COST
            out[f"dnet_{key}"] = d + COST / DELTA
    return out


def clustered_t(pairs):
    n = len(pairs)
    mean = statistics.fmean(v for _, v in pairs)
    sums = {}
    for t, v in pairs:
        sums[t] = sums.get(t, 0.0) + (v - mean)
    se = math.sqrt(sum(s * s for s in sums.values())) / n
    return mean / se


def main():
    is_recs = json.load(gzip.open(os.path.join(BASE, "results.json.gz"),
                                  "rt"))["records"]
    c_recs = json.load(open(os.path.join(BASE, "results_2026.json")))["records"]
    sets = {"in_sample": is_recs, "confirmation": c_recs}
    built = json.load(open(os.path.join(BASE, "tradeability.json")))
    iwm = json.load(open(os.path.join(V1, "IWM.json")))["series"]
    iwm_dates = sorted(iwm)
    iwm_y = opens("IWM")
    iwm_y_dates = sorted(d for d in iwm_y if iwm_y[d][0])

    print("== hand events ==")
    worst = 0.0
    for label, tkr, day0 in HAND_EVENTS:
        rec = next(r for r in sets[label]
                   if r["ticker"] == tkr and r["day0"] == day0)
        mine = rebuild(rec, iwm, iwm_dates, iwm_y, iwm_y_dates)
        theirs = next(r for r in built["records"][label]
                      if r["ticker"] == tkr and r["day0"] == day0)
        print(f"\n{label} {tkr} {day0} (dollar_vol {rec['dollar_vol']:,.0f}; "
              f"T5={rec['dollar_vol'] >= T5_FLOOR}; proxy v2 close0 "
              f"{mine['close0']} >= 3 = {mine['close0'] >= PROXY_FLOOR})")
        print(f"  day60 {mine['day60']} (frozen {rec['day60']}); "
              f"day1 {mine['day1']} (built {theirs['day1']})")
        print(f"  close0 {mine['close0']}  close60 {mine['close60']}  "
              f"iwm0 {mine['iwm0']}  iwm60 {mine['iwm60']}")
        print(f"  yahoo close0 {mine['yahoo_close0']}  open1 {mine['open1']}"
              f"  iwm yahoo close0 {mine['iwm_yahoo_close0']}  "
              f"iwm open1 {mine['iwm_open1']}")
        print(f"  d_close0 {mine['d_close0']:+.6f}  frozen gate "
              f"{rec['gate']:+.6f}  built {theirs['d_close0_primary']:+.6f}")
        print(f"  d_open1  {mine['d_open1']:+.6f}  built "
              f"{theirs['d_open1_primary']:+.6f}   "
              f"(stock leg {mine['stock_leg_open1']:+.4f}, "
              f"iwm leg {mine['iwm_leg_open1']:+.4f})")
        print(f"  net put (open1) {mine['net_d_open1']:+.6f} = "
              f"-0.5*{mine['d_open1']:+.6f} - 0.033 - 0.0013;  "
              f"d_net {mine['dnet_d_open1']:+.6f}")
        for a, b in ((mine["d_close0"], rec["gate"]),
                     (mine["d_close0"], theirs["d_close0_primary"]),
                     (mine["d_open1"], theirs["d_open1_primary"]),
                     (mine["day1"], theirs["day1"]),
                     (mine["day60"], rec["day60"])):
            if isinstance(a, float):
                worst = max(worst, abs(a - b))
            elif a != b:
                worst = float("inf")
    print(f"\nmax abs discrepancy over hand events: {worst:.2e}")

    print("\n== whole verdict cell rebuilt from raw caches ==")
    cell = built["grids"]
    name = built["read"]["cell"]
    for label, recs in sets.items():
        pairs, n_excl, n_cell = [], 0, 0
        for rec in recs:
            dv = rec["dollar_vol"]
            if dv is None or dv < T5_FLOOR:
                continue
            ser0 = closes(rec["ticker"])[rec["day0"]][0]
            if ser0 < PROXY_FLOOR:
                continue
            n_cell += 1
            mine = rebuild(rec, iwm, iwm_dates, iwm_y, iwm_y_dates)
            if mine["d_open1"] is None:
                n_excl += 1
                continue
            yc0, o1 = mine["yahoo_close0"], mine["open1"]
            if o1 / yc0 >= 50 or o1 / yc0 <= 1 / 50:
                n_excl += 1
                continue
            pairs.append((rec["ticker"], mine["net_d_open1"]))
        vals = [v for _, v in pairs]
        n = len(vals)
        mean = statistics.fmean(vals)
        t = mean / (statistics.stdev(vals) / math.sqrt(n))
        tc = clustered_t(pairs)
        g = cell[label][name]
        print(f"{label}: records in cell {n_cell}, excluded from open[+1] "
              f"{n_excl}, n {n} (built {g['n']})")
        print(f"  net mean {mean:+.6f} (built {g['net_mean']:+.6f}), "
              f"t {t:+.4f} (built {g['net_t_plain']:+.4f}), clustered t "
              f"{tc:+.4f} (built {g['net_t_clustered']:+.4f})")
        put_no_edge = mean <= 0.05 or abs(t) < 2
        dnet = [-(v + COST) / DELTA + COST / DELTA for v in vals]
        dmean = statistics.fmean(dnet)
        dt_ = dmean / (statistics.stdev(dnet) / math.sqrt(n))
        stock_no_edge = dmean > -0.05 or abs(dt_) < 2
        print(f"  read: put-side no edge {put_no_edge}, stock-side no edge "
              f"{stock_no_edge} (d_net mean {dmean:+.4f}, t {dt_:+.3f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
