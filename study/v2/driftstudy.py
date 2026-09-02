#!/usr/bin/env python3
"""PREREG.md v2 drift study: abnormal returns after EDGAR distress filings.

v2 changes vs v1 (per PREREG — data fixes only, thresholds identical):
  1. Events come pre-mapped with the time-aware CIK->ticker mapping
     (events.csv, 800 sampled from events_eligible_all.csv by map_events.py).
  2. Delisting-aware prices: chain Nasdaq -> Yahoo v8; a series that ENDS
     inside [0,+60td] is no longer dropped —
       PRIMARY  "observed-terminal": last close carried flat to +60
                (biases toward zero; gates the study);
       SECONDARY "imputed": one-time -55% at the last close when delisting
                evidence (Form 25 / Form 15 / Item 1.03 in the filer's
                submissions JSON) exists inside the window (never gates).
     Zero-price drops are topped up deterministically from
     events_eligible_all.csv (same form-type stratum, nearest later filing
     date; see map_events.py docstring); every substitution is documented.

Windows/benchmark/gate identical to v1: y1 = close[0]->close[+5],
y2 = close[+5]->close[+60], gate = close[0]->close[+60], abnormal vs IWM;
day 0 = first trading day on/after filing. close[-1] anchor reported as
sensitivity. Plain t primary, ticker-clustered t reported.

Pure stdlib. Evaluates the IN-SAMPLE gate only (2026 confirmation set is
the auditor's job).

AUDIT FIXES (2026-09-02, applied after adversarial audit; mechanical and
symmetric, thresholds untouched):
  A. Traded-day calendar: rows with no/zero volume are dropped from each
     event's price series before day-offset computation. Yahoo/Nasdaq
     forward-fill OTC no-trade days (Expert-Market placeholder quotes,
     e.g. AURX $0.0001 rows with null volume); treating those fills as
     "trading days" anchored returns at untradeable placeholder prices
     (booked +749,900% on one event). "Day 0 = first trading day on/after
     filing" now means a day the stock actually traded.
  B. Ticker-identity guard: every price source keys on the CURRENT holder
     of a symbol. If the live company_tickers.json maps the event's ticker
     to a DIFFERENT CIK, the fetched series belongs to another company
     (verified: AMR 2019 event = Alta Mesa filing, series = Alpha
     Metallurgical at $32; SPWR 2024 = SunPower filing, series = Complete
     Solaria) — such joins are dropped as ticker_identity_conflict.
  C. DELIST_FORM_RE also matches 25/A and 15/A amendments (evidence
     labeling only; never gates).
  D. Step-artifact guard: if any two CONSECUTIVE traded closes inside
     [day0, day60] differ by >= 50x (either direction), the event is
     dropped as series_step_artifact. Verified cause: Yahoo raw closes
     are NOT retro-adjusted across reverse splits on OTC names (NICH
     stepped $0.0023 -> $111.00 = 48,261x at 2024-01-02; Yahoo's own
     events record a 1:60000 split, misdated 2024-06-10), booking a
     phantom +3.6M% return. Symmetric and mechanical; genuine >=50x
     single-print moves are essentially only dust-tick pathologies.
     Residual limitation: unadjusted splits SMALLER than 50x cannot be
     detected this way and remain a (reported) upward-bias risk on
     sub-penny names.
"""
import bisect
import csv
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.join(os.path.dirname(BASE), "edgar-signal")
V1_PRICES = os.path.join(V1, "prices")
EVENTS_CSV = os.path.join(BASE, "events.csv")
ELIGIBLE_ALL_CSV = os.path.join(BASE, "events_eligible_all.csv")
PRICE_CACHE = os.path.join(BASE, "cache", "prices")
EDGAR_CACHE = os.path.join(BASE, "cache", "edgar")
RESULTS_JSON = os.path.join(BASE, "results.json")
RESULTS_MD = os.path.join(BASE, "results.md")

BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0.0.0 Safari/537.36")
SEC_UA = "edgar-distress-v2/0.1 arkadigari@gmail.com"
# Yahoo 429s the full Chrome UA string but serves a bare browser UA
# (verified live 2026-09-02, 3x stable); Nasdaq needs the full one.
YAHOO_UA = "Mozilla/5.0"
NASDAQ_SPACING_S = 1.5
YAHOO_SPACING_S = 6.0  # raised from 2.5 mid-audit: sustained 429s at 2.5s
SEC_SPACING_S = 0.15
MAX_RETRIES = 4
PRE_WINDOW_CAL_DAYS = 30
FETCH_PRE_BUFFER_D = 45
MAX_DAY0_LAG_CAL_DAYS = 5
D5, D60 = 5, 60
GATE_MEAN_THRESHOLD = -0.03
GATE_T_THRESHOLD = 2.0
GATE_NEG_YEARS_MIN = 5
IN_SAMPLE_YEARS = list(range(2019, 2026))
TARGET_N = 800
DELIST_IMPUTED_RETURN = -0.55
STEP_ARTIFACT_RATIO = 50.0  # audit fix D: unadjusted-corporate-action guard
DROP_EVIDENCE_GRACE_CAL_DAYS = 90  # evidence window for full drops (no day0)

TODAY = dt.date.today().isoformat()

NO_DATA = "NO_DATA"  # definitive: source has no such symbol / no rows

_last_ts = {"nasdaq": 0.0, "yahoo": 0.0, "sec": 0.0}
_yahoo_host = ["query1"]


def _paced_get(url, headers, source, spacing):
    """One rate-limited GET. Returns (status, body|None)."""
    wait = spacing - (time.time() - _last_ts[source])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers=headers)
    _last_ts[source] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except Exception:  # noqa: BLE001
        return -1, None


def fetch_json(url, source, spacing, headers):
    """Retrying JSON GET. NO_DATA on definitive 400/404; None on transient."""
    for attempt in range(MAX_RETRIES):
        status, body = _paced_get(url, headers, source, spacing)
        if status == 200 and body is not None:
            try:
                return json.loads(body.decode("utf-8", "replace"))
            except ValueError:
                return None
        if status in (400, 404):
            return NO_DATA
        if status in (429, 403):
            time.sleep(30 * (attempt + 1))
            if source == "yahoo":
                _yahoo_host[0] = ("query2" if _yahoo_host[0] == "query1"
                                  else "query1")
        else:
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


def nasdaq_history(symbol, fromdate, assetclass="stocks"):
    """{iso_date: (close, volume)} | NO_DATA | None (transient)."""
    q = urllib.parse.quote(symbol, safe="")
    url = (f"https://api.nasdaq.com/api/quote/{q}/historical"
           f"?assetclass={assetclass}&fromdate={fromdate}&todate={TODAY}"
           f"&limit=9999")
    payload = fetch_json(url, "nasdaq", NASDAQ_SPACING_S, {
        "User-Agent": BROWSER_UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
    })
    if payload is None:
        return None
    if payload == NO_DATA:
        return NO_DATA
    rows = ((payload.get("data") or {}).get("tradesTable") or {}) \
        .get("rows") or []
    out = {}
    for r in rows:
        try:
            d = dt.datetime.strptime(r.get("date", ""), "%m/%d/%Y").date()
        except ValueError:
            continue
        close = parse_money(r.get("close"))
        if close is not None:
            out[d.isoformat()] = (close, parse_volume(r.get("volume")))
    return out if out else NO_DATA


def yahoo_history(symbol):
    """{iso_date: (close, volume)} | NO_DATA | None (transient)."""
    ysym = urllib.parse.quote(symbol.replace(".", "-"), safe="")
    url = (f"https://{_yahoo_host[0]}.finance.yahoo.com/v8/finance/chart/"
           f"{ysym}?range=10y&interval=1d")
    payload = fetch_json(url, "yahoo", YAHOO_SPACING_S,
                         {"User-Agent": YAHOO_UA})
    if payload is None:
        return None
    if payload == NO_DATA:
        return NO_DATA
    try:
        result = payload["chart"]["result"][0]
        stamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        closes, vols = quote["close"], quote["volume"]
    except (KeyError, TypeError, IndexError):
        return NO_DATA
    out = {}
    for ts, close, vol in zip(stamps, closes, vols):
        if close is None:
            continue
        d = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()
        out[d.isoformat()] = (float(close), float(vol) if vol else None)
    return out if out else NO_DATA


def cache_name(symbol):
    return symbol.replace("/", "_").replace(".", "_") + ".json"


_ticker_sources = {}  # ticker -> source label, for data notes


def get_series(symbol, lo_iso, assetclass="stocks"):
    """Price series via v2 cache -> v1 cache -> Nasdaq -> Yahoo -> None.

    A cached entry is reused only if it was requested from a date <= lo_iso
    ("complete for the window"). Definitive no-data is cached as null;
    transient failures are never cached.
    """
    v2p = os.path.join(PRICE_CACHE, cache_name(symbol))
    if os.path.exists(v2p):
        with open(v2p) as fh:
            cached = json.load(fh)
        if cached["series"] is None or cached["fromdate"] <= lo_iso:
            _ticker_sources[symbol] = cached["source"]
            return cached["series"]

    v1_null = False
    v1p = os.path.join(V1_PRICES, cache_name(symbol))
    if os.path.exists(v1p):
        with open(v1p) as fh:
            v1c = json.load(fh)
        if v1c["series"] is not None and v1c["fromdate"] <= lo_iso:
            _store(v2p, symbol, v1c["fromdate"], "v1-nasdaq-cache",
                   v1c["series"])
            return v1c["series"]
        v1_null = v1c["series"] is None  # Nasdaq definitively lacked it

    series, source = None, None
    if not v1_null:
        series = nasdaq_history(symbol, lo_iso, assetclass)
        source = "nasdaq"
    if series in (None, NO_DATA) or v1_null:
        nasdaq_definitive = v1_null or series == NO_DATA
        yseries = yahoo_history(symbol)
        if yseries not in (None, NO_DATA):
            series, source = yseries, "yahoo"
        elif yseries == NO_DATA and nasdaq_definitive:
            series, source = NO_DATA, "none"
        elif series is None or series == NO_DATA:
            # transient somewhere along the chain: do not poison the cache
            if yseries is None or (series is None and not v1_null):
                _ticker_sources[symbol] = "transient-failure"
                return None
            series, source = NO_DATA, "none"
    yahoo_lo = (dt.date.today() - dt.timedelta(days=3650)).isoformat()
    fromdate = yahoo_lo if source == "yahoo" else lo_iso
    _store(v2p, symbol, fromdate, source,
           None if series == NO_DATA else series)
    return None if series == NO_DATA else series


def _store(path, symbol, fromdate, source, series):
    _ticker_sources[symbol] = source
    with open(path, "w") as fh:
        json.dump({"symbol": symbol, "fromdate": fromdate, "todate": TODAY,
                   "source": source, "series": series}, fh)


# ---------------------------------------------------------------- delisting

DELIST_FORM_RE = re.compile(r"^(25|15)(/A)?(-|$)|^15F")


def _submission_filings(cik, window_lo):
    """[(form, filing_date_iso, items_str)] covering window_lo..now."""
    def fetch(url, key):
        path = os.path.join(EDGAR_CACHE, key)
        if os.path.exists(path):
            with open(path, "rb") as fh:
                body = fh.read()
            return json.loads(body) if body else None
        payload = fetch_json(url, "sec", SEC_SPACING_S, {"User-Agent": SEC_UA})
        if payload is None:
            return None
        if payload == NO_DATA:
            with open(path, "wb") as fh:
                fh.write(b"")
            return None
        with open(path, "w") as fh:
            json.dump(payload, fh)
        return payload

    main = fetch(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json",
                 f"sub_{cik}.json")
    if main is None:
        return []
    out = []

    def add(block):
        forms = block.get("form", [])
        dates = block.get("filingDate", [])
        items = block.get("items", [""] * len(forms))
        out.extend(zip(forms, dates, items))

    recent = (main.get("filings") or {}).get("recent") or {}
    add(recent)
    earliest = min(recent.get("filingDate") or ["9999-99-99"])
    if earliest > window_lo:
        for extra in (main.get("filings") or {}).get("files") or []:
            if extra.get("filingDateTo", "0") < window_lo:
                continue
            page = fetch("https://data.sec.gov/submissions/" + extra["name"],
                         f"sub_{cik}_{extra['name']}")
            if page:
                add(page)
    return out


def delist_evidence(cik, lo_iso, hi_iso):
    """First Form 25 / Form 15 / Item-1.03 filing in [lo, hi], or None."""
    hits = []
    for form, fdate, items in _submission_filings(cik, lo_iso):
        if not (lo_iso <= fdate <= hi_iso):
            continue
        is_delist_form = bool(DELIST_FORM_RE.match(form))
        is_103 = form.startswith("8-K") and "1.03" in (items or "")
        if is_delist_form or is_103:
            hits.append((fdate, form))
    if not hits:
        return None
    fdate, form = min(hits)
    return {"form": form, "date": fdate}


# ------------------------------------------------------------------ events

def family(form, item):
    if form.startswith("NT"):
        return "NT"
    if "1.03" in item:
        return "1.03"
    return "4.02"


def form_label(ev):
    return ev["form"] if not ev["item"] else f"{ev['form']} [{ev['item']}]"


def load_event_rows(path):
    with open(path) as fh:
        rows = list(csv.DictReader(fh))
    events = []
    for r in rows:
        d = dt.datetime.strptime(r["filing_date"], "%Y%m%d").date()
        events.append({
            "date": d, "form": r["form"], "item": r["item"],
            "ticker": r["ticker"], "cik": r["cik"],
            "mapping_source": r["mapping_source"], "adsh": r["adsh"],
            "family": family(r["form"], r["item"]),
        })
    return events


def sort_key(ev):
    return (ev["date"].isoformat(), ev["ticker"], ev["form"], ev["adsh"])


def event_id(ev):
    return (ev["adsh"], ev["cik"])


# ------------------------------------------------------------- computation

def iwm_leg_close(iwm_dates, iwm_map, date_iso):
    if date_iso in iwm_map:
        return iwm_map[date_iso][0]
    i = bisect.bisect_right(iwm_dates, date_iso) - 1
    return iwm_map[iwm_dates[i]][0] if i >= 0 else None


def compute_event(ev, series, iwm_dates, iwm_map):
    """(record, None) on success, (None, drop_reason) otherwise.

    Truncated series (ends inside [0,+60td]) are NOT dropped: the window
    calendar is extended with IWM trading days and the last close is
    carried flat (PRIMARY) or stepped -55% once when delisting evidence
    exists (SECONDARY).
    """
    # AUDIT FIX A: traded rows only — no/zero-volume rows are source
    # forward-fills (placeholder quotes), not trading days.
    dates = sorted(d for d, v in series.items() if v[1])
    if not dates:
        return None, "no_traded_rows"
    f_iso = ev["date"].isoformat()
    i0 = bisect.bisect_left(dates, f_iso)
    if i0 >= len(dates):
        return None, "no_day0"  # series ends before the filing date
    day0 = dates[i0]
    if (dt.date.fromisoformat(day0) - ev["date"]).days > MAX_DAY0_LAG_CAL_DAYS:
        return None, "no_day0"

    avail = dates[i0:]
    truncated = len(avail) < D60 + 1
    calendar = list(avail[:D60 + 1])
    if truncated:
        j = bisect.bisect_right(iwm_dates, avail[-1])
        while len(calendar) < D60 + 1 and j < len(iwm_dates):
            calendar.append(iwm_dates[j])
            j += 1
        if len(calendar) < D60 + 1:
            return None, "window_beyond_data"
    # AUDIT FIX D: unadjusted corporate actions leave >=50x steps between
    # consecutive traded closes (Yahoo does not retro-adjust OTC reverse
    # splits); such a series cannot yield a meaningful return.
    obs_cal = calendar[:min(len(avail), D60 + 1)]
    for a, b in zip(obs_cal, obs_cal[1:]):
        pa, pb = series[a][0], series[b][0]
        if pa and pb and (pb / pa >= STEP_ARTIFACT_RATIO
                          or pb / pa <= 1 / STEP_ARTIFACT_RATIO):
            return None, "series_step_artifact"

    day5, day60 = calendar[D5], calendar[D60]
    last_obs = avail[-1]
    last_close = series[last_obs][0]
    n_obs = len(avail)

    evidence = None
    if truncated:
        evidence = delist_evidence(ev["cik"], day0, day60)

    def px(offset, imputed):
        if offset < n_obs:
            p = series[calendar[offset]][0]
            return p if p else None
        return last_close * (1 + DELIST_IMPUTED_RETURN) if imputed \
            else last_close

    m0 = iwm_leg_close(iwm_dates, iwm_map, day0)
    m5 = iwm_leg_close(iwm_dates, iwm_map, day5)
    m60 = iwm_leg_close(iwm_dates, iwm_map, day60)
    if not m0 or not m5 or not m60:
        return None, "no_iwm"

    def legs(imputed):
        p0, p5, p60 = px(0, False), px(D5, imputed), px(D60, imputed)
        if not p0 or not p5 or not p60:
            return None
        return {"y1": (p5 / p0 - 1) - (m5 / m0 - 1),
                "y2": (p60 / p5 - 1) - (m60 / m5 - 1),
                "gate": (p60 / p0 - 1) - (m60 / m0 - 1)}

    primary = legs(False)
    if primary is None:
        return None, "bad_prices"
    imputed = legs(bool(evidence and truncated)) or primary

    gate_m1 = None
    if i0 > 0:
        dm1 = dates[i0 - 1]
        pm1 = series[dm1][0]
        mm1 = iwm_leg_close(iwm_dates, iwm_map, dm1)
        p60 = px(D60, False)
        if pm1 and mm1 and p60:
            gate_m1 = (p60 / pm1 - 1) - (m60 / mm1 - 1)

    pre_start = (ev["date"]
                 - dt.timedelta(days=PRE_WINDOW_CAL_DAYS)).isoformat()
    dvs = [series[d][0] * series[d][1]
           for d in dates[bisect.bisect_left(dates, pre_start):i0]
           if series[d][1] is not None]
    return {
        "ticker": ev["ticker"], "cik": ev["cik"], "adsh": ev["adsh"],
        "filing_date": f_iso, "form": ev["form"], "item": ev["item"],
        "family": ev["family"], "form_label": form_label(ev),
        "mapping_source": ev["mapping_source"], "year": ev["date"].year,
        "day0": day0, "day5": day5, "day60": day60,
        "truncated": truncated, "n_obs_days": n_obs,
        "last_obs": last_obs if truncated else None,
        "delist_evidence": evidence,
        "y1": primary["y1"], "y2": primary["y2"], "gate": primary["gate"],
        "y1_imp": imputed["y1"], "y2_imp": imputed["y2"],
        "gate_imp": imputed["gate"],
        "gate_m1": gate_m1,
        "dollar_vol": statistics.fmean(dvs) if dvs else None,
        "price_source": _ticker_sources.get(ev["ticker"], "?"),
    }, None


# ------------------------------------------------------------------ top-up

def pick_replacement(dropped, pool):
    """Deterministic top-up per map_events.py docstring; mutates pool."""
    d_iso = dropped["date"].isoformat()
    label = form_label(dropped)

    def later(cands):
        cands = sorted((c for c in cands if c["date"].isoformat() >= d_iso),
                       key=sort_key)
        return cands[0] if cands else None

    def earlier(cands):
        cands = [c for c in cands if c["date"].isoformat() < d_iso]
        if not cands:
            return None
        maxd = max(c["date"] for c in cands)
        tied = sorted((c for c in cands if c["date"] == maxd), key=sort_key)
        return tied[0]

    same = [c for c in pool if form_label(c) == label]
    choice = (later(same) or earlier(same) or later(pool) or earlier(pool))
    if choice:
        pool.remove(choice)
    return choice


# ------------------------------------------------------------------- stats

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


def clustered_t(records, key):
    """Ticker-clustered t: SE^2 = sum_g (sum_i (x_i - mean))^2 / n^2."""
    vals = [(r["ticker"], r[key]) for r in records]
    n = len(vals)
    if n < 2:
        return None
    mean = statistics.fmean(v for _, v in vals)
    sums = {}
    for tkr, v in vals:
        sums[tkr] = sums.get(tkr, 0.0) + (v - mean)
    se2 = sum(s * s for s in sums.values()) / (n * n)
    if se2 <= 0:
        return None
    return {"t": mean / math.sqrt(se2), "n_clusters": len(sums)}


def stats_block(records, suffix=""):
    return {m: group_stats(records, m + suffix)
            for m in ("y1", "y2", "gate")}


def assign_terciles(records):
    with_dv = sorted((r for r in records if r["dollar_vol"] is not None),
                     key=lambda r: (r["dollar_vol"], r["ticker"], r["adsh"]))
    n = len(with_dv)
    labeled = [{**r, "tercile": ("T1_small", "T2_mid", "T3_large")
                [min(3 * i // n, 2)]} for i, r in enumerate(with_dv)]
    labeled.extend({**r, "tercile": "NA"} for r in records
                   if r["dollar_vol"] is None)
    labeled.sort(key=lambda r: (r["filing_date"], r["ticker"], r["adsh"]))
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


# -------------------------------------------------------------------- main

def load_live_ticker_map():
    """AUDIT FIX B: ticker -> {cik,...} from the live company_tickers.json."""
    path = os.path.join(BASE, "cache", "wayback", "live_20260901.json")
    with open(path) as fh:
        rows = json.load(fh)
    out = {}
    for row in rows.values():
        out.setdefault(row["ticker"].strip().upper(), set()) \
            .add(str(int(row["cik_str"])))
    return out


def price_events(queue, iwm_dates, iwm, pool, live_map):
    """Price every event, topping up zero-price drops from the pool."""
    records, dropped, substitutions = [], [], []
    round_no = 0
    while queue:
        round_no += 1
        queue.sort(key=sort_key)
        next_queue = []
        for k, ev in enumerate(queue):
            live_ciks = live_map.get(ev["ticker"])
            identity_conflict = (live_ciks is not None
                                 and ev["cik"] not in live_ciks)
            if identity_conflict:
                series, rec, reason = None, None, "ticker_identity_conflict"
                _ticker_sources[ev["ticker"]] = "identity-conflict-skip"
            else:
                lo = (ev["date"]
                      - dt.timedelta(days=FETCH_PRE_BUFFER_D)).isoformat()
                series = get_series(ev["ticker"], lo)
                rec, reason = (compute_event(ev, series, iwm_dates, iwm)
                               if series else (None, "no_data"))
            if rec is not None:
                records.append(rec)
                continue
            hi = (ev["date"] + dt.timedelta(
                days=DROP_EVIDENCE_GRACE_CAL_DAYS)).isoformat()
            evidence = delist_evidence(ev["cik"], ev["date"].isoformat(), hi)
            dropped.append({**{k2: v for k2, v in ev.items() if k2 != "date"},
                            "filing_date": ev["date"].isoformat(),
                            "form_label": form_label(ev),
                            "drop_reason": reason,
                            "delist_evidence": evidence,
                            "price_source": _ticker_sources.get(
                                ev["ticker"], "none")})
            repl = pick_replacement(ev, pool)
            if repl is not None:
                substitutions.append({
                    "dropped_adsh": ev["adsh"], "dropped_ticker": ev["ticker"],
                    "dropped_date": ev["date"].isoformat(),
                    "dropped_form": form_label(ev), "drop_reason": reason,
                    "replacement_adsh": repl["adsh"],
                    "replacement_ticker": repl["ticker"],
                    "replacement_date": repl["date"].isoformat(),
                    "replacement_form": form_label(repl),
                    "same_stratum": form_label(repl) == form_label(ev),
                })
                next_queue.append(repl)
            if (k + 1) % 50 == 0:
                print(f"  round {round_no}: {k + 1}/{len(queue)} "
                      f"({len(records)} priced)", flush=True)
        print(f"round {round_no} done: {len(records)} priced, "
              f"{len(dropped)} dropped so far, "
              f"{len(next_queue)} replacements queued", flush=True)
        queue = next_queue
    return records, dropped, substitutions


def main():
    os.makedirs(PRICE_CACHE, exist_ok=True)
    os.makedirs(EDGAR_CACHE, exist_ok=True)

    sampled = load_event_rows(EVENTS_CSV)
    eligible_all = load_event_rows(ELIGIBLE_ALL_CSV)
    sampled_ids = {event_id(e) for e in sampled}
    pool = [e for e in eligible_all if event_id(e) not in sampled_ids]
    print(f"loaded {len(sampled)} sampled events; "
          f"top-up pool {len(pool)}", flush=True)

    with open(os.path.join(V1_PRICES, "IWM.json")) as fh:
        iwm = json.load(fh)["series"]
    iwm_dates = sorted(iwm.keys())
    print(f"IWM (v1 cache): {len(iwm_dates)} trading days "
          f"({iwm_dates[0]}..{iwm_dates[-1]})", flush=True)

    live_map = load_live_ticker_map()
    records, dropped, substitutions = price_events(
        list(sampled), iwm_dates, iwm, pool, live_map)
    records = assign_terciles(records)
    print(f"analysis sample: {len(records)} priced "
          f"({len(dropped)} dropped, {len(substitutions)} substitutions)",
          flush=True)

    n_trunc = sum(1 for r in records if r["truncated"])
    n_trunc_ev = sum(1 for r in records
                     if r["truncated"] and r["delist_evidence"])

    # Attrition table by form type, with delisting evidence counts.
    attrition = {}
    for ev in sampled:
        attrition.setdefault(form_label(ev), {
            "sampled": 0, "dropped_no_price": 0, "dropped_with_evidence": 0,
            "truncated_kept": 0, "truncated_with_evidence": 0,
            "analyzed_incl_topups": 0})["sampled"] += 1
    for d in dropped:
        a = attrition.setdefault(d["form_label"], {
            "sampled": 0, "dropped_no_price": 0, "dropped_with_evidence": 0,
            "truncated_kept": 0, "truncated_with_evidence": 0,
            "analyzed_incl_topups": 0})
        a["dropped_no_price"] += 1
        if d["delist_evidence"]:
            a["dropped_with_evidence"] += 1
    for r in records:
        a = attrition.setdefault(r["form_label"], {
            "sampled": 0, "dropped_no_price": 0, "dropped_with_evidence": 0,
            "truncated_kept": 0, "truncated_with_evidence": 0,
            "analyzed_incl_topups": 0})
        a["analyzed_incl_topups"] += 1
        if r["truncated"]:
            a["truncated_kept"] += 1
            if r["delist_evidence"]:
                a["truncated_with_evidence"] += 1

    drop_reasons = {}
    for d in dropped:
        drop_reasons[d["drop_reason"]] = \
            drop_reasons.get(d["drop_reason"], 0) + 1

    pooled = stats_block(records)
    pooled_imp = stats_block(records, "_imp")
    clus = clustered_t(records, "gate")
    clus_imp = clustered_t(records, "gate_imp")
    by_family = [(fam, stats_block(
        [r for r in records if r["family"] == fam]))
        for fam in ("NT", "4.02", "1.03")]
    by_family_imp = [(fam, stats_block(
        [r for r in records if r["family"] == fam], "_imp"))
        for fam in ("NT", "4.02", "1.03")]
    by_form = [(fm, stats_block([r for r in records if r["form_label"] == fm]))
               for fm in sorted({r["form_label"] for r in records})]
    by_terc = [(tc, stats_block([r for r in records if r["tercile"] == tc]))
               for tc in ("T1_small", "T2_mid", "T3_large", "NA")
               if any(r["tercile"] == tc for r in records)]
    by_year = [(str(y), stats_block([r for r in records if r["year"] == y]))
               for y in IN_SAMPLE_YEARS]
    by_year_imp = [(str(y), stats_block(
        [r for r in records if r["year"] == y], "_imp"))
        for y in IN_SAMPLE_YEARS]

    neg_years = sum(1 for _, blk in by_year
                    if blk["gate"]["n"] > 0 and blk["gate"]["mean"] < 0)
    g = pooled["gate"]
    gi = pooled_imp["gate"]
    passed = (g["mean"] is not None and g["mean"] <= GATE_MEAN_THRESHOLD
              and g["t"] is not None and abs(g["t"]) >= GATE_T_THRESHOLD
              and g["mean"] < 0 and neg_years >= GATE_NEG_YEARS_MIN)

    m1_vals = [r["gate_m1"] for r in records if r["gate_m1"] is not None]
    sens = group_stats([{"g": v} for v in m1_vals], "g") if m1_vals else None

    source_counts = {}
    for r in records:
        source_counts[r["price_source"]] = \
            source_counts.get(r["price_source"], 0) + 1

    n_attempted = len(sampled) + len(substitutions)
    attrition_pct = 100.0 * len(dropped) / n_attempted if n_attempted else 0.0

    results = {
        "prereg": "PREREG.md v2 — thresholds fixed 2026-09-01, before "
                  "analysis; identical to v1",
        "audit_fixes_2026_09_02": [
            "A traded-day calendar: no/zero-volume forward-fill rows "
            "removed from event series (placeholder quotes are not "
            "trading days)",
            "B ticker-identity guard: joins where the live SEC ticker "
            "file assigns the symbol to a different CIK are dropped "
            "(recycled symbols return the wrong company's prices)",
            "C DELIST_FORM_RE also matches 25/A and 15/A",
            "D step-artifact guard: >=50x steps between consecutive "
            "traded closes inside [day0,day60] drop the event "
            "(unadjusted OTC reverse splits in vendor data, e.g. NICH "
            "1:60000; smaller unadjusted splits remain a reported risk)",
        ],
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "events_sampled": len(sampled),
        "events_attempted_incl_topups": n_attempted,
        "events_analyzed": len(records),
        "events_dropped_no_price": len(dropped),
        "price_attrition_pct_of_attempted": round(attrition_pct, 2),
        "drop_reasons": drop_reasons,
        "substitutions_count": len(substitutions),
        "truncated_kept": n_trunc,
        "truncated_with_delist_evidence": n_trunc_ev,
        "price_source_counts_analyzed": source_counts,
        "attrition_by_form": attrition,
        "attrition_bias_note": (
            "v2 keeps the delisting tail: series ending inside [0,+60td] "
            "are measured to the last observed close and carried flat "
            "(PRIMARY, biases toward zero — against the hypothesis). "
            "Remaining attrition is events with no usable price data from "
            "Nasdaq or Yahoo; those are topped up deterministically from "
            "the same form stratum, and the dropped originals are listed "
            "with delisting evidence, so residual bias from unpriceable "
            "(mostly OTC/deregistered) names remains UPWARD on the "
            "primary treatment."),
        "pooled_primary": pooled,
        "pooled_imputed": pooled_imp,
        "pooled_gate_clustered_t": clus,
        "pooled_gate_imputed_clustered_t": clus_imp,
        "by_family_primary": dict(by_family),
        "by_family_imputed": dict(by_family_imp),
        "by_form_primary": dict(by_form),
        "by_dollar_volume_tercile_primary": dict(by_terc),
        "by_year_primary": dict(by_year),
        "by_year_imputed": dict(by_year_imp),
        "day0_sensitivity_close_minus1": sens,
        "gate": {
            "definition": ("PRIMARY (observed-terminal) pooled mean abnormal "
                           "close[0]->close[+60] <= -3% AND |t| >= 2 (plain "
                           "t) AND negative mean in >= 5 of 7 in-sample "
                           "years; 2026 confirmation set is evaluated "
                           "separately by the auditor"),
            "pooled_mean_0_60_primary": g["mean"],
            "pooled_t_0_60_primary": g["t"],
            "pooled_t_0_60_primary_clustered": clus["t"] if clus else None,
            "pooled_mean_0_60_imputed": gi["mean"],
            "pooled_t_0_60_imputed": gi["t"],
            "negative_years_of_7": neg_years,
            "in_sample_passed": passed,
        },
        "substitutions": substitutions,
        "dropped_events": dropped,
        "records": records,
    }
    with open(RESULTS_JSON, "w") as fh:
        json.dump(results, fh, indent=1, default=str)

    trunc_by_form = {}
    for r in records:
        if r["truncated"]:
            k = r["form_label"]
            trunc_by_form[k] = trunc_by_form.get(k, 0) + 1

    md = [
        "# EDGAR distress-filing drift study v2 — in-sample results",
        "",
        f"Computed {results['computed_utc']} per PREREG.md v2 "
        "(pre-registered 2026-09-01; thresholds identical to v1). Abnormal "
        "returns vs IWM; day 0 = first trading day on/after filing; "
        "offsets in trading days.",
        "",
        "## ATTRITION AND BIAS DIRECTION — read first",
        "",
        f"**Pipeline:** {len(eligible_all)} mapped+overlap-filtered "
        f"eligible events → "
        f"{len(sampled)} sampled (seed 42) → {n_attempted} attempted "
        f"(incl. {len(substitutions)} deterministic same-stratum top-up "
        f"substitutions for zero-price drops) → **{len(records)} analyzed**. "
        f"{len(dropped)} events had no usable price data from Nasdaq or "
        f"Yahoo ({attrition_pct:.1f}% of attempted; reasons: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(drop_reasons.items()))
        + "). Of the dropped, "
        + str(sum(1 for d in dropped if d["delist_evidence"]))
        + " have delisting evidence (Form 25/15 or Item 1.03) near the "
        "event — these are the names v2 still cannot price.",
        "",
        f"**Delisting tail kept (v1 dropped it):** {n_trunc} analyzed "
        f"events ({100 * n_trunc / max(len(records), 1):.1f}%) have price "
        f"series ending inside [0,+60td]; {n_trunc_ev} of them have "
        "delisting evidence within the window. PRIMARY treatment carries "
        "the last close flat to +60 — this biases the measured drift "
        "TOWARD ZERO (against the hypothesis; conservative). SECONDARY "
        "imputed treatment appends a one-time -55% at the last close when "
        "evidence exists (literature convention; never gates).",
        "",
        "**Residual bias direction:** the remaining "
        f"{len(dropped)}-event no-price attrition (mostly OTC/deregistered "
        "names) still removes bad outcomes, so the PRIMARY numbers below "
        "remain biased UPWARD (toward zero/positive) for the full filing "
        "population; the flat-carry treatment adds a second, independent "
        "toward-zero bias. The imputed treatment bounds the delisting "
        "correction from below.",
        "",
        "### Attrition by form type",
        "",
        "| form | sampled | dropped (no price) | dropped w/ delist "
        "evidence | truncated kept | truncated w/ evidence | analyzed "
        "(incl. top-ups) |",
        "|---|---|---|---|---|---|---|",
    ]
    for fm in sorted(attrition):
        a = attrition[fm]
        md.append(f"| {fm} | {a['sampled']} | {a['dropped_no_price']} | "
                  f"{a['dropped_with_evidence']} | {a['truncated_kept']} | "
                  f"{a['truncated_with_evidence']} | "
                  f"{a['analyzed_incl_topups']} |")
    md += [
        "",
        f"Price sources (analyzed events): "
        + ", ".join(f"{k}: {v}" for k, v in sorted(source_counts.items()))
        + f". Substitutions are listed one-by-one in results.json "
          f"(`substitutions`, n={len(substitutions)}; "
        + str(sum(1 for s in substitutions if s["same_stratum"]))
        + " same-stratum).",
        "",
        "## Deployment gate (in-sample only, PRIMARY treatment)",
        "",
        f"- Pooled mean abnormal close[0]→close[+60]: **{fmt_pct(g['mean'])}"
        f"** (plain t = {fmt_t(g['t'])}, ticker-clustered t = "
        f"{fmt_t(clus['t']) if clus else 'n/a'} across "
        f"{clus['n_clusters'] if clus else 0} tickers, n = {g['n']})",
        f"- Requirement: ≤ −3.00% with |t| ≥ 2 (plain) → "
        f"{'MET' if g['mean'] is not None and g['mean'] <= GATE_MEAN_THRESHOLD and g['t'] is not None and abs(g['t']) >= GATE_T_THRESHOLD else 'NOT MET'}",
        f"- Negative-mean years: {neg_years} of 7 (need ≥ 5) → "
        f"{'MET' if neg_years >= GATE_NEG_YEARS_MIN else 'NOT MET'}",
        f"- **In-sample gate: {'PASSED' if passed else 'FAILED'}** "
        "(2026 confirmation set — already seen in v1, stated in PREREG — "
        "is the auditor's job)",
        "",
        "## Both treatments side by side (pooled 0→60)",
        "",
        "| treatment | n | mean | plain t | clustered t | median |",
        "|---|---|---|---|---|---|",
        f"| PRIMARY observed-terminal (gates) | {g['n']} | "
        f"{fmt_pct(g['mean'])} | {fmt_t(g['t'])} | "
        f"{fmt_t(clus['t']) if clus else 'n/a'} | {fmt_pct(g['median'])} |",
        f"| SECONDARY -55% imputed (reported) | {gi['n']} | "
        f"{fmt_pct(gi['mean'])} | {fmt_t(gi['t'])} | "
        f"{fmt_t(clus_imp['t']) if clus_imp else 'n/a'} | "
        f"{fmt_pct(gi['median'])} |",
        "",
        "## Day-0 convention sensitivity (v1 audit convention)",
        "",
        (f"- PREREG anchor close[0]: mean {fmt_pct(g['mean'])} "
         f"(t = {fmt_t(g['t'])}, n = {g['n']})."),
        (f"- Alternative anchor close[-1]: mean "
         f"{fmt_pct(sens['mean']) if sens else 'n/a'} "
         f"(t = {fmt_t(sens['t']) if sens else 'n/a'}, "
         f"n = {sens['n'] if sens else 0}, median "
         f"{fmt_pct(sens['median']) if sens else 'n/a'}). The gate is "
         "evaluated on the close[0] anchor only."),
        "",
        "## Results — PRIMARY (observed-terminal)",
        "",
        md_table("Pooled", [("all events", pooled)]),
        md_table("By form family", by_family),
        md_table("By exact form", by_form),
        md_table("By dollar-volume tercile (close×volume, days −30..−1)",
                 by_terc),
        md_table("By year", by_year),
        "## Results — SECONDARY (−55% imputed at delisting)",
        "",
        md_table("Pooled (imputed)", [("all events", pooled_imp)]),
        md_table("By form family (imputed)", by_family_imp),
        md_table("By year (imputed)", by_year_imp),
        "## Notes",
        "",
        "- y1 = close[0]→close[+5]; y2 = close[+5]→close[+60]; gate = "
        "close[0]→close[+60]; all minus the same-window IWM return. For "
        "truncated series the missing tail dates come from the IWM "
        "calendar.",
        "- Delisting evidence = Form 25 / Form 15 / 8-K Item 1.03 in the "
        "filer's EDGAR submissions JSON within [day0, day60] (for dropped "
        "events: within filing_date + "
        f"{DROP_EVIDENCE_GRACE_CAL_DAYS} calendar days).",
        "- The −55% imputation is a literature convention (Shumway-style), "
        "not measured; it never gates.",
        "- Price chain per ticker: v1 Nasdaq cache (where complete for the "
        "window) → Nasdaq API → Yahoo v8 chart API → dropped+topped-up.",
        "- Portfolio realism (per PREREG): the paper bot is long-only; if "
        "the gate passes the deployment shape is the pre-committed GUARD "
        "RULE (sell on distress filing) + DISTRESS LOG. No short "
        "exposure, no options, regardless of results.",
        "- Medians reported alongside means; small-cap abnormal returns "
        "are heavy-tailed.",
        "- AUDIT FIXES (2026-09-02): (A) traded-day calendar — "
        "no/zero-volume forward-fill rows (Expert-Market placeholder "
        "quotes like AURX's $0.0001 null-volume run) are removed before "
        "day-offset computation, so day 0 is a day the stock actually "
        "traded; (B) ticker-identity guard — events whose symbol maps to "
        "a DIFFERENT CIK in the live SEC ticker file are dropped "
        "(recycled symbols return the wrong company's prices; verified "
        "on AMR/SPWR/ACIC/DFNS); (C) Form 25/A and 15/A now count as "
        "delisting evidence; (D) step-artifact guard — a >=50x step "
        "between consecutive traded closes inside [day0,day60] drops "
        "the event (Yahoo raw closes are not retro-adjusted across OTC "
        "reverse splits; verified on NICH's 1:60000 split booking a "
        "phantom +3.6M%; unadjusted splits <50x remain a reported "
        "upward-bias risk on sub-penny names). Thresholds and "
        "treatments untouched.",
        "- OUTLIER STRUCTURE (reported, not adjusted — PREREG fixes the "
        "mean-based gate): sub-penny OTC dust trades remain in sample "
        "when genuinely traded (e.g. USAE, a real $0.000002 print into a "
        "$0.003 print, books +149,900% on an $8 notional trade). Such "
        "events dominate the pooled MEAN while the MEDIAN stays "
        "negative. Both are reported; the pre-registered gate uses the "
        "mean and is evaluated as written. Thin OTC names also stretch "
        "60 traded-day windows across many calendar months.",
        "- SURVIVORSHIP CHANNEL MOVED, NOT CLOSED: v1 erased distressed "
        "filers at the mapping stage; v2 maps them (94% of 1.03) but "
        "Nasdaq AND Yahoo purge delisted/deregistered price histories, so "
        "the same names now exit as no-price attrition (e.g. every "
        "dropped 1.03 event carries delisting evidence). The headline "
        "remains biased UPWARD for the full filing population.",
    ]
    with open(RESULTS_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("wrote results.json and results.md", flush=True)
    print(json.dumps({"gate": results["gate"],
                      "attrition_pct": round(attrition_pct, 2),
                      "n": len(records)}, indent=1), flush=True)


if __name__ == "__main__":
    main()
