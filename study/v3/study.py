#!/usr/bin/env python3
"""PREREG.md v3 drift study: liquidity floor + median estimand.

Adapted from v2 driftstudy.py (edgar-signal-v2). v3 changes ONLY what
PREREG.md v3 names:
  1. Liquidity floor defines the population, applied at eligibility:
     from traded rows (volume > 0), an event qualifies only if
       - close[0] >= $1.00, and
       - median daily dollar volume (close x volume) over traded days in
         [filing_date - 30cd, day 0) >= $100,000, with >= 5 traded days
         in that window.
     Events with no price data cannot pass the floor: excluded as
     NON-POPULATION, with delisting-evidence tallies reported.
  2. No sampling, no top-ups: the ENTIRE floor-passing population
     2019-01-01..2025-12-31 is analyzed (v2 substitution machinery
     deleted).
  3. Median estimand with the registered gate:
       - n >= 300;
       - pooled median 0->+60 abnormal <= -5.0% with exact two-sided
         sign-test p < 0.05 (ties dropped, tie count documented) AND
         bootstrap 95% CI (10,000 resamples, percentile, seed 42)
         entirely below 0;
       - median negative in >= 5 of 7 in-sample years.
     Condition 4 (2026 confirmation) is evaluated by the auditor.
     Means, trimmed means, terciles, form families, years: diagnostics.

Everything else is verbatim v2: events (events_eligible_all.csv =
mapped + 30d-overlap-filtered), live-CIK identity guard (audit fix B),
traded-rows-only day indexing (fix A), >=50x step-artifact guard (fix D),
windows (day 0 = first TRADED day on/after filing; y1 0->+5; y2 +5->+60;
gate 0->+60), abnormal vs IWM, close[-1] sensitivity, PRIMARY
observed-terminal / SECONDARY -55%-imputed delisting treatments, price
chain and caches (v3 cache -> v2 cache -> v1 cache -> Nasdaq -> Yahoo).

Pure stdlib. Evaluates gate conditions 1-3 (in-sample) only.

AUDIT FIXES (2026-09-02, adversarial audit of the unaudited first run;
original outputs kept as results_unaudited_run1.*; see splitadj.py):
  E. NOMINAL FLOOR. Vendor closes are split-adjusted, so `close[0]`
     embedded post-day-0 reverse splits (which follow collapses): OZSC
     2020-11-16 passed the $1 floor at an adjusted $30.00 against a
     nominal ~$0.006. PREREG's floor is a tradability floor on the price
     as it stood on day 0 and must use only pre-day-0 information, so
     the $1 test now runs on the NOMINAL day-0 close (adjusted close
     divided by the split factors the vendor applied after day 0, from
     the fresh Yahoo split records). Dollar volume is split-invariant.
  F. SPLIT-AWARE ARTIFACT GUARD. v2's >=50x step guard (fix D, kept)
     missed a 1:50 reverse split on a -9% day (TTOO 2022-10-13, 45.5x,
     reported as a +1000% "return"). Inside [0,+60] we now also exclude
     a listed split the vendor left unadjusted/mis-adjusted and any
     unlisted >=4x one-day step whose volume moved opposite to price by
     a comparable factor (split signature); steps with volume surges are
     market events and are kept.
"""
import bisect
import csv
import datetime as dt
import json
import math
import os
import random
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request

import splitadj as sa

BASE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.dirname(BASE)
V2 = os.path.join(SCRATCH, "edgar-signal-v2")
V1 = os.path.join(SCRATCH, "edgar-signal")
V1_PRICES = os.path.join(V1, "prices")
V2_PRICES = os.path.join(V2, "cache", "prices")
V2_EDGAR = os.path.join(V2, "cache", "edgar")
ELIGIBLE_ALL_CSV = os.path.join(V2, "events_eligible_all.csv")
LIVE_TICKER_JSON = os.path.join(V2, "cache", "wayback", "live_20260901.json")
PRICE_CACHE = os.path.join(BASE, "cache", "prices")
EDGAR_CACHE = os.path.join(BASE, "cache", "edgar")
RESULTS_JSON = os.path.join(BASE, "results.json")
RESULTS_MD = os.path.join(BASE, "results.md")

BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0.0.0 Safari/537.36")
SEC_UA = "edgar-distress-v3/0.1 arkadigari@gmail.com"
YAHOO_UA = "Mozilla/5.0"  # bare UA: the full Chrome string gets 429'd
NASDAQ_SPACING_S = 1.5
YAHOO_SPACING_S = 3.0
SEC_SPACING_S = 0.15
MAX_RETRIES = 4
PRE_WINDOW_CAL_DAYS = 30
FETCH_PRE_BUFFER_D = 45
MAX_DAY0_LAG_CAL_DAYS = 5
D5, D60 = 5, 60
IN_SAMPLE_YEARS = list(range(2019, 2026))
DELIST_IMPUTED_RETURN = -0.55
STEP_ARTIFACT_RATIO = 50.0
DROP_EVIDENCE_GRACE_CAL_DAYS = 90

# v3 liquidity floor (PREREG.md v3 change 1)
FLOOR_MIN_CLOSE0 = 1.00
FLOOR_MIN_MEDIAN_DOLLAR_VOL = 100_000.0
FLOOR_MIN_PRE_TRADED_DAYS = 5

# v3 gate (PREREG.md v3 change 3)
GATE_MIN_N = 300
GATE_MEDIAN_THRESHOLD = -0.05
GATE_SIGN_P_THRESHOLD = 0.05
GATE_NEG_YEARS_MIN = 5
BOOT_RESAMPLES = 10_000
BOOT_SEED = 42

TODAY = dt.date.today().isoformat()
NO_DATA = "NO_DATA"
UNAUDITED_RESULTS = os.path.join(BASE, "results_unaudited_run1.json")
PIPELINE_NOTE = (
    "PREREG v3 pipeline: v2 guards (live-CIK identity, traded-rows-only "
    "indexing, >=50x step) + liquidity floor (close[0] >= $1 NOMINAL, "
    "median pre-30cd dollar volume >= $100k over >= 5 traded days) + "
    "audit fixes E (nominal floor: split factors after day 0 from Yahoo's "
    "list plus cross-vendor Nasdaq/Yahoo discovered splits, applied per "
    "the series in use) and F (split-aware artifact guard); "
    "PRIMARY observed-terminal; abnormal vs IWM")

_last_ts = {"nasdaq": 0.0, "yahoo": 0.0, "sec": 0.0}
_yahoo_host = ["query1"]


def _paced_get(url, headers, source, spacing):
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


_ticker_sources = {}
_series_memo = {}


def _load_cached(path, lo_iso):
    """Return (hit, series, source) for a cache file usable at lo_iso."""
    if not os.path.exists(path):
        return False, None, None
    with open(path) as fh:
        cached = json.load(fh)
    if cached["series"] is None or cached["fromdate"] <= lo_iso:
        return True, cached["series"], cached["source"]
    return False, None, None


def get_series(symbol, lo_iso, assetclass="stocks"):
    """Series via v3 cache -> v2 cache -> v1 cache -> Nasdaq -> Yahoo.

    Cached entries are reused only when complete for the window
    (fromdate <= lo_iso). Definitive no-data is cached as null;
    transient failures are never cached. Per-run memo per symbol
    (lo_iso is the per-ticker minimum, so the memo is safe).
    """
    if symbol in _series_memo:
        return _series_memo[symbol]

    name = cache_name(symbol)
    v3p = os.path.join(PRICE_CACHE, name)
    for path in (v3p, os.path.join(V2_PRICES, name)):
        hit, series, source = _load_cached(path, lo_iso)
        if hit:
            _ticker_sources[symbol] = source
            _series_memo[symbol] = series
            return series

    v1_null = False
    v1p = os.path.join(V1_PRICES, name)
    if os.path.exists(v1p):
        with open(v1p) as fh:
            v1c = json.load(fh)
        if v1c["series"] is not None and v1c["fromdate"] <= lo_iso:
            _store(v3p, symbol, v1c["fromdate"], "v1-nasdaq-cache",
                   v1c["series"])
            _series_memo[symbol] = v1c["series"]
            return v1c["series"]
        v1_null = v1c["series"] is None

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
            if yseries is None or (series is None and not v1_null):
                _ticker_sources[symbol] = "transient-failure"
                return None  # not memoized: retryable
            series, source = NO_DATA, "none"
    yahoo_lo = (dt.date.today() - dt.timedelta(days=3650)).isoformat()
    fromdate = yahoo_lo if source == "yahoo" else lo_iso
    _store(v3p, symbol, fromdate, source,
           None if series == NO_DATA else series)
    out = None if series == NO_DATA else series
    _series_memo[symbol] = out
    return out


def _store(path, symbol, fromdate, source, series):
    _ticker_sources[symbol] = source
    with open(path, "w") as fh:
        json.dump({"symbol": symbol, "fromdate": fromdate, "todate": TODAY,
                   "source": source, "series": series}, fh)


# ---------------------------------------------------------------- delisting

DELIST_FORM_RE = re.compile(r"^(25|15)(/A)?(-|$)|^15F")
_subs_memo = {}


def _submission_filings(cik, window_lo):
    """[(form, filing_date_iso, items_str)] covering window_lo..now."""
    memo = _subs_memo.get(cik)
    if memo is not None and memo[0] <= window_lo:
        return memo[1]

    def fetch(url, key):
        for d in (V2_EDGAR, EDGAR_CACHE):
            path = os.path.join(d, key)
            if os.path.exists(path):
                with open(path, "rb") as fh:
                    body = fh.read()
                return json.loads(body) if body else None
        path = os.path.join(EDGAR_CACHE, key)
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
    _subs_memo[cik] = (window_lo, out)
    return out


_artifact_detail = {}


def charter_8k_near(cik, date_iso):
    """First 8-K carrying Item 5.03 or 3.03 filed within
    [date - 15cd, date + 3cd] (how reverse splits are reported), or None."""
    d0 = dt.date.fromisoformat(date_iso)
    lo = (d0 - dt.timedelta(days=sa.CHARTER_8K_BEFORE_D)).isoformat()
    hi = (d0 + dt.timedelta(days=sa.CHARTER_8K_AFTER_D)).isoformat()
    hits = []
    for form, fdate, items in _submission_filings(cik, lo):
        if lo <= fdate <= hi and form.startswith("8-K") and \
                ("5.03" in (items or "") or "3.03" in (items or "")):
            hits.append({"form": form, "date": fdate, "items": items})
    return min(hits, key=lambda h: h["date"]) if hits else None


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


# ------------------------------------------------------------- computation

def iwm_leg_close(iwm_dates, iwm_map, date_iso):
    if date_iso in iwm_map:
        return iwm_map[date_iso][0]
    i = bisect.bisect_right(iwm_dates, date_iso) - 1
    return iwm_map[iwm_dates[i]][0] if i >= 0 else None


_traded_dates_memo = {}


def traded_dates(ticker, series):
    """Sorted traded-row dates (volume > 0) — audit fix A, memoized."""
    if ticker not in _traded_dates_memo:
        _traded_dates_memo[ticker] = sorted(
            d for d, v in series.items() if v[1])
    return _traded_dates_memo[ticker]


def compute_event(ev, series, iwm_dates, iwm_map):
    """(record, None) on success, (None, exclusion_reason) otherwise.

    Verbatim v2 logic (fixes A and D, truncation handling, both
    delisting treatments) with ONE v3 insertion: the liquidity floor,
    checked after the data-integrity guards and before returns.
    """
    dates = traded_dates(ev["ticker"], series)
    if not dates:
        return None, "no_traded_rows"
    f_iso = ev["date"].isoformat()
    i0 = bisect.bisect_left(dates, f_iso)
    if i0 >= len(dates):
        return None, "no_day0"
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
    # audit fix D: >=50x steps between consecutive traded closes
    obs_cal = calendar[:min(len(avail), D60 + 1)]
    for a, b in zip(obs_cal, obs_cal[1:]):
        pa, pb = series[a][0], series[b][0]
        if pa and pb and (pb / pa >= STEP_ARTIFACT_RATIO
                          or pb / pa <= 1 / STEP_ARTIFACT_RATIO):
            return None, "series_step_artifact"
    # ---- v3 LIQUIDITY FLOOR (population definition, at eligibility) ----
    fl = floor_check(ev, series, dates, i0, day0)
    if fl["fails"]:
        return None, "floor:" + "+".join(fl["fails"])
    close0 = fl["close0_adj"]
    median_dvol = fl["median_dollar_vol_pre"]
    pre_dvs = fl["pre_dvs"]

    # audit fix F (after the floor, so it only ever removes floor-
    # eligible events): a listed split left unadjusted inside the
    # window, or an unlisted >=4x step with a split volume signature
    # AND an 8-K Item 5.03/3.03 (charter amendment) within [-15d, +3d]
    split_art = sa.window_split_artifact(
        ev["ticker"], series, obs_cal,
        charter_8k_near=lambda d: charter_8k_near(ev["cik"], d))
    if split_art:
        _artifact_detail[ev["adsh"]] = split_art
        return None, "series_split_artifact"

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

    return {
        "ticker": ev["ticker"], "cik": ev["cik"], "adsh": ev["adsh"],
        "filing_date": f_iso, "form": ev["form"], "item": ev["item"],
        "family": ev["family"], "form_label": form_label(ev),
        "mapping_source": ev["mapping_source"], "year": ev["date"].year,
        "day0": day0, "day5": day5, "day60": day60,
        "truncated": truncated, "n_obs_days": n_obs,
        "last_obs": last_obs if truncated else None,
        "delist_evidence": evidence,
        "close0": close0, "close0_nominal": fl["close0_nominal"],
        "split_factor_after_day0": fl["split_factor_after_day0"],
        "splits_after_day0": fl["splits_after_day0"],
        "nominal_ambiguous": fl["nominal_ambiguous"],
        "fresh_splits_available": fl["fresh_splits_available"],
        "median_dollar_vol_pre": median_dvol,
        "n_pre_traded_days": len(pre_dvs),
        "y1": primary["y1"], "y2": primary["y2"], "gate": primary["gate"],
        "y1_imp": imputed["y1"], "y2_imp": imputed["y2"],
        "gate_imp": imputed["gate"],
        "gate_m1": gate_m1,
        "dollar_vol": statistics.fmean(pre_dvs) if pre_dvs else None,
        "price_source": _ticker_sources.get(ev["ticker"], "?"),
    }, None


def floor_check(ev, series, dates, i0, day0):
    """PREREG v3 liquidity floor at eligibility, using only day-0 and
    pre-day-0 information (audit fix E: the $1 test uses the NOMINAL
    day-0 close; dollar volume is split-invariant)."""
    close0_adj = series[day0][0]
    nominal, _, detail = sa.nominal_close(ev["ticker"], series, dates, day0)
    factor = (close0_adj / nominal) if nominal else 1.0
    pre_start = (ev["date"]
                 - dt.timedelta(days=PRE_WINDOW_CAL_DAYS)).isoformat()
    pre_days = dates[bisect.bisect_left(dates, pre_start):i0]
    pre_dvs = [series[d][0] * series[d][1] for d in pre_days]
    median_dvol = statistics.median(pre_dvs) if pre_dvs else None
    fails = []
    if len(pre_dvs) < FLOOR_MIN_PRE_TRADED_DAYS:
        fails.append("pre_traded_days_lt_5")
    if not nominal or nominal < FLOOR_MIN_CLOSE0:
        fails.append("close0_lt_1usd")
    if median_dvol is None or median_dvol < FLOOR_MIN_MEDIAN_DOLLAR_VOL:
        fails.append("median_dollar_vol_lt_100k")
    return {"fails": fails, "close0_adj": close0_adj,
            "close0_nominal": nominal, "split_factor_after_day0": factor,
            "splits_after_day0": detail,
            "nominal_ambiguous": any(d["how"] == "misadjusted" for d in detail),
            "fresh_splits_available": sa.fresh_available(ev["ticker"]),
            "median_dollar_vol_pre": median_dvol, "pre_dvs": pre_dvs,
            "n_pre_traded_days": len(pre_dvs), "day0": day0}


# ------------------------------------------------------------------- stats

def exclusion_category(reason):
    if reason in ("ticker_identity_conflict", "series_step_artifact",
                  "series_split_artifact"):
        return "data_integrity"
    if reason.startswith("floor:"):
        return "non_population_floor"
    if reason in ("no_data", "no_traded_rows", "no_day0"):
        return "non_population_no_price_data"
    return "measurement_failure"  # window_beyond_data, no_iwm, bad_prices


def sign_test_exact(vals):
    """Exact two-sided binomial sign test, H0: median 0; ties dropped."""
    neg = sum(1 for v in vals if v < 0)
    pos = sum(1 for v in vals if v > 0)
    ties = len(vals) - neg - pos
    n = neg + pos
    if n == 0:
        return {"n_nonzero": 0, "n_neg": neg, "n_pos": pos,
                "n_ties_dropped": ties, "p_two_sided": None}
    # cumulative binomial(n, 0.5) tails with exact big-int arithmetic
    c = 1
    cum = []
    total = 0
    for i in range(n + 1):
        total += c
        cum.append(total)
        c = c * (n - i) // (i + 1)
    denom = 1 << n
    p_le = cum[neg] / denom
    p_ge = (denom - (cum[neg - 1] if neg > 0 else 0)) / denom
    p = min(1.0, 2.0 * min(p_le, p_ge))
    return {"n_nonzero": n, "n_neg": neg, "n_pos": pos,
            "n_ties_dropped": ties, "p_two_sided": p}


def bootstrap_median_ci(vals, n_resamples=BOOT_RESAMPLES, seed=BOOT_SEED):
    """Percentile bootstrap 95% CI for the median, random.Random(seed)."""
    if not vals:
        return None
    rng = random.Random(seed)
    n = len(vals)
    boot = sorted(statistics.median(rng.choices(vals, k=n))
                  for _ in range(n_resamples))
    lo = boot[int(0.025 * n_resamples)]
    hi = boot[int(0.975 * n_resamples) - 1]
    return {"lo": lo, "hi": hi, "n_resamples": n_resamples, "seed": seed,
            "method": "percentile"}


def trimmed_mean_10(vals):
    if not vals:
        return None
    s = sorted(vals)
    k = int(0.10 * len(s))
    core = s[k:len(s) - k] if len(s) > 2 * k else s
    return statistics.fmean(core)


def median_block(records, key, with_boot=False):
    vals = [r[key] for r in records if r.get(key) is not None]
    n = len(vals)
    blk = {"n": n,
           "median": statistics.median(vals) if n else None,
           "mean": statistics.fmean(vals) if n else None,
           "trimmed_mean_10pct": trimmed_mean_10(vals),
           "sign_test": sign_test_exact(vals)}
    if with_boot:
        blk["bootstrap_median_ci95"] = bootstrap_median_ci(vals)
    return blk


def stats_block(records, suffix="", with_boot=False):
    return {m: median_block(records, m + suffix,
                            with_boot=(with_boot and m == "gate"))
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


def fmt_p(x):
    if x is None:
        return "n/a"
    return f"{x:.2e}" if x < 0.001 else f"{x:.4f}"


def md_table(title, groups):
    lines = [f"### {title}", "",
             "| group | n | 0→60 median | 0→60 mean | 0→60 trimmed mean "
             "(10%/tail) | sign p | y1 median | y2 median |",
             "|---|---|---|---|---|---|---|---|"]
    for name, blk in groups:
        g = blk["gate"]
        lines.append(
            f"| {name} | {g['n']} | {fmt_pct(g['median'])} | "
            f"{fmt_pct(g['mean'])} | {fmt_pct(g['trimmed_mean_10pct'])} | "
            f"{fmt_p(g['sign_test']['p_two_sided'])} | "
            f"{fmt_pct(blk['y1']['median'])} | "
            f"{fmt_pct(blk['y2']['median'])} |")
    lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------ audit block

def zero_vol_price_change_rows(series, lo_iso, hi_iso):
    """Rows in [lo, hi] with no volume but a changed close: real trading
    days whose split-adjusted volume rounded to zero (heavily split
    names), which fix A's traded-rows rule cannot see."""
    rows = sorted(series.items())
    keys = [k for k, _ in rows]
    lo = max(1, bisect.bisect_left(keys, lo_iso))
    hi = bisect.bisect_right(keys, hi_iso)
    return sum(1 for i in range(lo, hi)
               if not rows[i][1][1] and rows[i][1][0] != rows[i - 1][1][0])


def audit_diagnostics(records, exclusions, iwm_dates):
    """Before/after diff vs the unaudited first run plus sensitivities
    that the audit surfaced (reported, not gating)."""
    out = {"fixes": ["E: $1 floor on NOMINAL day-0 close (split factors "
                     "after day 0 divided out)",
                     "F: split-aware artifact guard inside [0,+60]"]}
    gate_vals = [r["gate"] for r in records]
    # sparse-window sensitivity: 60 traded days spanning > 63 IWM days
    spans = []
    for r in records:
        a = bisect.bisect_left(iwm_dates, r["day0"])
        b = bisect.bisect_left(iwm_dates, r["day60"])
        spans.append(b - a)
    cont = [r["gate"] for r, s in zip(records, spans) if s <= 63]
    out["window_span_iwm_days"] = {
        "n_span_60": sum(1 for s in spans if s == 60),
        "n_span_61_63": sum(1 for s in spans if 61 <= s <= 63),
        "n_span_gt_63": sum(1 for s in spans if s > 63),
        "max_span": max(spans) if spans else None,
        "median_gate_span_le_63": statistics.median(cont) if cont else None,
        "n_span_le_63": len(cont)}
    # zero-volume rounding sensitivity
    aff = []
    for r in records:
        series = _series_memo.get(r["ticker"])
        if not series:
            continue
        lo = (dt.date.fromisoformat(r["filing_date"])
              - dt.timedelta(days=PRE_WINDOW_CAL_DAYS)).isoformat()
        z = zero_vol_price_change_rows(series, lo, r["day60"])
        if z:
            aff.append((z, r))
    unaff = [r["gate"] for r in records
             if r["adsh"] not in {x["adsh"] for _, x in aff if _ >= 5}]
    out["zero_volume_rounding"] = {
        "n_events_any_rows": len(aff),
        "n_events_ge_5_rows": sum(1 for z, _ in aff if z >= 5),
        "tickers_ge_5_rows": sorted({r["ticker"] for z, r in aff if z >= 5}),
        "median_gate_excluding_ge_5_rows":
            statistics.median(unaff) if unaff else None,
        "n_excluding_ge_5_rows": len(unaff)}
    out["nominal_floor"] = {
        "n_population_with_splits_after_day0":
            sum(1 for r in records if r["splits_after_day0"]),
        "n_population_nominal_ambiguous":
            sum(1 for r in records if r["nominal_ambiguous"]),
        "n_population_without_fresh_split_records":
            sum(1 for r in records if not r["fresh_splits_available"]),
        "n_population_nominal_in_1_to_1p5":
            sum(1 for r in records if 1.0 <= r["close0_nominal"] < 1.5),
        "n_population_adjusted_close0_ge_1000":
            sum(1 for r in records if r["close0"] >= 1000),
        "n_population_nominal_close0_ge_1000":
            sum(1 for r in records if r["close0_nominal"] >= 1000),
        "max_nominal_close0": max((r["close0_nominal"] for r in records),
                                  default=None)}
    out["split_artifact_exclusions"] = sum(
        1 for x in exclusions if x["reason"] == "series_split_artifact")
    out["split_artifact_detail"] = [
        {"ticker": x["ticker"], "filing_date": x["filing_date"],
         **(x.get("split_artifact") or {})}
        for x in exclusions if x["reason"] == "series_split_artifact"]
    ident_path = os.path.join(BASE, "audit_identity.json")
    if os.path.exists(ident_path):
        with open(ident_path) as fh:
            ident = json.load(fh)
        pop_pairs = {(r["ticker"], r["cik"]) for r in records}
        rows = [x for x in ident if (x["ticker"], x["cik"]) in pop_pairs]
        out["identity_check"] = {
            "pairs_checked": len(rows),
            "name_match": sum(1 for x in rows if x["match"] is True),
            "name_mismatch": [{"ticker": x["ticker"], "cik": x["cik"],
                               "yahoo": x["yahoo"], "edgar": x["edgar"][:2]}
                              for x in rows if x["match"] is False],
            "unverifiable": sum(1 for x in rows if x["match"] is None),
            "tickers_not_in_live_map": sum(1 for x in rows if not x["in_live"]),
        }
    if os.path.exists(UNAUDITED_RESULTS):
        with open(UNAUDITED_RESULTS) as fh:
            prev = json.load(fh)
        prev_recs = {r["adsh"]: r for r in prev["records"]}
        now_ids = {r["adsh"] for r in records}
        removed = [r for a, r in prev_recs.items() if a not in now_ids]
        added = [r for r in records if r["adsh"] not in prev_recs]
        why = {}
        for x in exclusions:
            if x["adsh"] in prev_recs:
                why[x["reason"]] = why.get(x["reason"], 0) + 1
        rem_g = [r["gate"] for r in removed]
        out["vs_unaudited_run1"] = {
            "population_n_before": prev["population_n"],
            "population_n_after": len(records),
            "removed_by_new_reason": dict(sorted(why.items())),
            "removed_n": len(removed),
            "removed_median_gate": statistics.median(rem_g) if rem_g else None,
            "removed_sign": {"neg": sum(1 for g in rem_g if g < 0),
                             "pos": sum(1 for g in rem_g if g > 0)},
            "added_n": len(added),
            "median_before": prev["gate"]["pooled_median_0_60_primary"],
            "median_after": statistics.median(gate_vals) if gate_vals else None,
            "sign_p_before": prev["gate"]["sign_test"]["p_two_sided"],
            "ci_before": prev["gate"]["bootstrap_median_ci95"],
            "neg_years_before": prev["gate"]["negative_median_years_of_7"],
            "removed_examples": [
                {k: r[k] for k in ("ticker", "filing_date", "close0", "gate")}
                for r in sorted(removed, key=lambda r: r["gate"])[:8]],
        }
    return out


def audit_md_lines(a):
    v = a.get("vs_unaudited_run1")
    ws = a["window_span_iwm_days"]
    zr = a["zero_volume_rounding"]
    nf = a["nominal_floor"]
    lines = [
        "The unaudited first run (results_unaudited_run1.*) evaluated the "
        "$1 floor on SPLIT-ADJUSTED closes: a later 1:N reverse split "
        "multiplies every earlier close by N, so names that collapsed and "
        "reverse-split AFTER the filing entered the population at "
        "adjusted prices of $30 (OZSC, nominal ~$0.006), $6.4M (JAGX) — "
        "post-day-0 information selecting the collapse cases (bias toward "
        "the hypothesis). Fix E evaluates the floor on the NOMINAL day-0 "
        "close (adjusted close divided by the split factors the vendor "
        "applied after day 0; Yahoo split records with duplicates collapsed, "
        "PLUS splits Yahoo's list omits, discovered as permanent steps in "
        "the Nasdaq/Yahoo close ratio — e.g. COSM's 1:25 of 2022-12-16 — "
        "with application verified from the one-day jump in the series used). "
        "Fix F excludes split artifacts inside [0,+60] that the >=50x "
        "guard let through (TTOO 2022-08-16: unadjusted 1:50 on a -9% "
        "day = 45.5x, booked as +999.5%).",
        "",
    ]
    if v:
        lines += [
            f"- Population {v['population_n_before']} -> "
            f"**{v['population_n_after']}** ({v['removed_n']} removed: "
            + ", ".join(f"{k}: {n}" for k, n in v["removed_by_new_reason"].items())
            + f"; {v['added_n']} added). Removed events' median 0->60 = "
            f"{fmt_pct(v['removed_median_gate'])} "
            f"({v['removed_sign']['neg']} neg / {v['removed_sign']['pos']} pos) "
            "— the look-ahead channel was indeed selecting collapses.",
            f"- Pooled median 0->60: {fmt_pct(v['median_before'])} (unaudited) "
            f"-> **{fmt_pct(v['median_after'])}** (fixed).",
            f"- Unaudited CI [{fmt_pct(v['ci_before']['lo'])}, "
            f"{fmt_pct(v['ci_before']['hi'])}], sign p {fmt_p(v['sign_p_before'])}, "
            f"negative years {v['neg_years_before']}/7 — fixed values in the "
            "Gate section below.",
        ]
    lines += [
        f"- Nominal floor bookkeeping: {nf['n_population_with_splits_after_day0']} "
        "population events have >= 1 listed split after day 0; "
        f"{nf['n_population_nominal_ambiguous']} carry a mis-adjusted split "
        "pattern (nominal estimate uses the observed jump); "
        f"{nf['n_population_without_fresh_split_records']} lack fresh split "
        "records (nominal = adjusted assumed); "
        f"{nf['n_population_nominal_in_1_to_1p5']} sit in [$1.00, $1.50); "
        f"max nominal close0 ${nf['max_nominal_close0']:,.2f} "
        f"(vs {nf['n_population_adjusted_close0_ge_1000']} events with "
        f"adjusted close0 >= $1,000 before, {nf['n_population_nominal_close0_ge_1000']} after).",
        f"- Split-artifact exclusions (fix F): {a['split_artifact_exclusions']}.",
        f"- Sparse-window sensitivity (reported, not gating): 60 traded days "
        f"span exactly 60 IWM days for {ws['n_span_60']} events, 61-63 for "
        f"{ws['n_span_61_63']}, > 63 for {ws['n_span_gt_63']} (max "
        f"{ws['max_span']}); median 0->60 on span <= 63 only: "
        f"{fmt_pct(ws['median_gate_span_le_63'])} (n = {ws['n_span_le_63']}).",
        f"- Zero-volume rounding (heavily split names whose adjusted volume "
        f"rounds to 0 on real trading days; invisible to fix A): "
        f"{zr['n_events_any_rows']} events have such rows in [-30cd, +60], "
        f"{zr['n_events_ge_5_rows']} have >= 5 ({', '.join(zr['tickers_ge_5_rows'])}); "
        f"median excluding those: {fmt_pct(zr['median_gate_excluding_ge_5_rows'])} "
        f"(n = {zr['n_excluding_ge_5_rows']}).",
    ]
    ic = a.get("identity_check")
    if ic:
        lines.append(
            f"- Identity audit (fresh Yahoo longName vs EDGAR name/former "
            f"names for every population ticker-CIK pair): {ic['pairs_checked']} "
            f"pairs, {ic['name_match']} name-matched, "
            f"{len(ic['name_mismatch'])} mismatched"
            + (" (" + ", ".join(f"{m['ticker']}: Yahoo '{m['yahoo']}' vs EDGAR {m['edgar']}"
                                for m in ic["name_mismatch"]) + ")"
               if ic["name_mismatch"] else "")
            + f", {ic['unverifiable']} unverifiable (no Yahoo name); "
            f"{ic['tickers_not_in_live_map']} pairs have tickers absent from "
            "today's company_tickers.json (the live-CIK guard cannot see "
            "them) — all name-checked above.")
    lines.append(
        "- Ticker changes inside the window look like truncations: the one "
        "truncated population event (BCAC 2022-08-15) is the Brookline "
        "Capital -> Apexigen (APGN) SPAC ticker change on 2022-09-01, not a "
        "delisting; its last close is carried flat from 2022-08-31 "
        "(PRIMARY). One event; noted, not corrected.")
    return lines


# -------------------------------------------------------------------- main

def load_live_ticker_map():
    with open(LIVE_TICKER_JSON) as fh:
        rows = json.load(fh)
    out = {}
    for row in rows.values():
        out.setdefault(row["ticker"].strip().upper(), set()) \
            .add(str(int(row["cik_str"])))
    return out


def main():
    os.makedirs(PRICE_CACHE, exist_ok=True)
    os.makedirs(EDGAR_CACHE, exist_ok=True)

    events = load_event_rows(ELIGIBLE_ALL_CSV)
    events.sort(key=sort_key)
    print(f"loaded {len(events)} eligible events (FULL population, "
          "no sampling)", flush=True)

    with open(os.path.join(V1_PRICES, "IWM.json")) as fh:
        iwm = json.load(fh)["series"]
    iwm_dates = sorted(iwm.keys())
    print(f"IWM (v1 cache): {len(iwm_dates)} trading days "
          f"({iwm_dates[0]}..{iwm_dates[-1]})", flush=True)

    live_map = load_live_ticker_map()

    # per-ticker earliest fetch date so one series serves all its events
    ticker_lo = {}
    for ev in events:
        lo = (ev["date"] - dt.timedelta(days=FETCH_PRE_BUFFER_D)).isoformat()
        if ev["ticker"] not in ticker_lo or lo < ticker_lo[ev["ticker"]]:
            ticker_lo[ev["ticker"]] = lo

    records, exclusions = [], []
    for k, ev in enumerate(events):
        live_ciks = live_map.get(ev["ticker"])
        if live_ciks is not None and ev["cik"] not in live_ciks:
            rec, reason = None, "ticker_identity_conflict"
            _ticker_sources[ev["ticker"]] = "identity-conflict-skip"
        else:
            series = get_series(ev["ticker"], ticker_lo[ev["ticker"]])
            rec, reason = (compute_event(ev, series, iwm_dates, iwm)
                           if series else (None, "no_data"))
        if rec is not None:
            records.append(rec)
        else:
            hi = (ev["date"] + dt.timedelta(
                days=DROP_EVIDENCE_GRACE_CAL_DAYS)).isoformat()
            evidence = delist_evidence(ev["cik"], ev["date"].isoformat(), hi)
            exclusions.append({
                **{k2: v for k2, v in ev.items() if k2 != "date"},
                "filing_date": ev["date"].isoformat(),
                "form_label": form_label(ev), "year": ev["date"].year,
                "reason": reason, "category": exclusion_category(reason),
                "delist_evidence": evidence,
                "split_artifact": _artifact_detail.get(ev["adsh"]),
                "price_source": _ticker_sources.get(ev["ticker"], "none")})
        if (k + 1) % 500 == 0:
            print(f"  {k + 1}/{len(events)} processed "
                  f"({len(records)} in population, "
                  f"{len(exclusions)} excluded)", flush=True)
    print(f"population: {len(records)} floor-passing events; "
          f"{len(exclusions)} excluded", flush=True)

    records = assign_terciles(records)

    # ------------------------------------------------- exclusion tallies
    excl_by_reason, excl_by_cat = {}, {}
    ev_by_cat, ev_by_reason = {}, {}
    for x in exclusions:
        excl_by_reason[x["reason"]] = excl_by_reason.get(x["reason"], 0) + 1
        excl_by_cat[x["category"]] = excl_by_cat.get(x["category"], 0) + 1
        if x["delist_evidence"]:
            ev_by_cat[x["category"]] = ev_by_cat.get(x["category"], 0) + 1
            ev_by_reason[x["reason"]] = ev_by_reason.get(x["reason"], 0) + 1

    n_trunc = sum(1 for r in records if r["truncated"])
    n_trunc_ev = sum(1 for r in records
                     if r["truncated"] and r["delist_evidence"])

    # ------------------------------------------------------------- stats
    pooled = stats_block(records, with_boot=True)
    pooled_imp = stats_block(records, "_imp", with_boot=True)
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

    # close[-1] anchor sensitivity
    m1_recs = [{"gate": r["gate_m1"]} for r in records
               if r["gate_m1"] is not None]
    sens_m1 = median_block(m1_recs, "gate", with_boot=True) \
        if m1_recs else None

    # per-ticker-collapsed sensitivity: one obs per ticker = median of
    # its event gate returns
    by_ticker = {}
    for r in records:
        by_ticker.setdefault(r["ticker"], []).append(r["gate"])
    collapsed = [{"gate": statistics.median(v)} for v in by_ticker.values()]
    sens_ticker = median_block(collapsed, "gate", with_boot=True)
    sens_ticker["n_tickers"] = len(collapsed)

    source_counts = {}
    for r in records:
        source_counts[r["price_source"]] = \
            source_counts.get(r["price_source"], 0) + 1

    # ------------------------------------------ audit diagnostics (E/F)
    audit = audit_diagnostics(records, exclusions, iwm_dates)

    # -------------------------------------------------------------- gate
    g = pooled["gate"]
    gi = pooled_imp["gate"]
    ci = g["bootstrap_median_ci95"]
    neg_years = sum(1 for _, blk in by_year
                    if blk["gate"]["n"] > 0 and blk["gate"]["median"] is not None
                    and blk["gate"]["median"] < 0)
    cond1 = len(records) >= GATE_MIN_N
    cond2 = (g["median"] is not None
             and g["median"] <= GATE_MEDIAN_THRESHOLD
             and g["sign_test"]["p_two_sided"] is not None
             and g["sign_test"]["p_two_sided"] < GATE_SIGN_P_THRESHOLD
             and ci is not None and ci["hi"] < 0)
    cond3 = neg_years >= GATE_NEG_YEARS_MIN
    passed = cond1 and cond2 and cond3

    results = {
        "prereg": "PREREG.md v3 — registered 2026-09-02 BEFORE analysis; "
                  "liquidity floor + median estimand; carries the "
                  "seen-data asterisk (v2 diagnostics were seen)",
        "computed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "population_definition": {
            "base": "events_eligible_all.csv (v2): all mapped + 30d-"
                    "overlap-filtered NT 10-K/10-Q and 8-K 4.02/1.03 "
                    "events 2019-01-01..2025-12-31; NO sampling, NO "
                    "top-ups",
            "data_integrity_guards": [
                "live-CIK ticker-identity guard (v2 fix B)",
                "traded-rows-only day indexing, volume>0 (v2 fix A)",
                ">=50x consecutive-close step-artifact guard (v2 fix D)"],
            "liquidity_floor": {
                "close0_min_usd": FLOOR_MIN_CLOSE0,
                "median_daily_dollar_volume_min_usd":
                    FLOOR_MIN_MEDIAN_DOLLAR_VOL,
                "window": "[filing_date - 30cd, day 0), traded rows only",
                "min_traded_days_in_window": FLOOR_MIN_PRE_TRADED_DAYS},
        },
        "events_eligible_total": len(events),
        "population_n": len(records),
        "exclusions_total": len(exclusions),
        "exclusions_by_reason": dict(sorted(excl_by_reason.items())),
        "exclusions_by_category": dict(sorted(excl_by_cat.items())),
        "delist_evidence_among_exclusions_by_category":
            dict(sorted(ev_by_cat.items())),
        "delist_evidence_among_exclusions_by_reason":
            dict(sorted(ev_by_reason.items())),
        "truncated_kept": n_trunc,
        "truncated_with_delist_evidence": n_trunc_ev,
        "price_source_counts_population": source_counts,
        "audit": audit,
        "pooled_primary": pooled,
        "pooled_imputed": pooled_imp,
        "by_family_primary": dict(by_family),
        "by_family_imputed": dict(by_family_imp),
        "by_form_primary": dict(by_form),
        "by_dollar_volume_tercile_primary": dict(by_terc),
        "by_year_primary": dict(by_year),
        "by_year_imputed": dict(by_year_imp),
        "sensitivity_close_minus1_anchor": sens_m1,
        "sensitivity_per_ticker_collapsed": sens_ticker,
        "gate": {
            "definition": (
                "PRIMARY (observed-terminal): (1) n >= 300; (2) pooled "
                "median 0->+60 abnormal <= -5.0% AND exact two-sided "
                "sign-test p < 0.05 (ties dropped) AND bootstrap 95% CI "
                "(10,000 percentile resamples, seed 42) entirely below "
                "0; (3) median negative in >= 5 of 7 in-sample years. "
                "Condition 4 (2026 confirmation, median <= -5.0%) is "
                "the auditor's."),
            "n_floor_population": len(records),
            "pooled_median_0_60_primary": g["median"],
            "sign_test": g["sign_test"],
            "bootstrap_median_ci95": ci,
            "pooled_median_0_60_imputed": gi["median"],
            "negative_median_years_of_7": neg_years,
            "cond1_n_ge_300": cond1,
            "cond2_median_sign_ci": cond2,
            "cond3_neg_years_ge_5": cond3,
            "gate_in_sample_passed": passed,
        },
        "records": records,
        "exclusion_log": exclusions,
    }
    with open(RESULTS_JSON, "w") as fh:
        json.dump(results, fh, indent=1, default=str)

    n_npd = excl_by_cat.get("non_population_no_price_data", 0)
    ev_npd = ev_by_cat.get("non_population_no_price_data", 0)
    n_floor = excl_by_cat.get("non_population_floor", 0)
    ev_floor = ev_by_cat.get("non_population_floor", 0)
    md = [
        "# EDGAR distress drift study v3 — liquidity floor + median "
        "estimand (in-sample)",
        "",
        f"Computed {results['computed_utc']} per PREREG.md v3 (registered "
        "2026-09-02 before analysis). Abnormal returns vs IWM; day 0 = "
        "first TRADED day on/after filing; offsets in trading days.",
        "",
        "## POPULATION DEFINITION AND ATTRITION — read first",
        "",
        "**Population:** every mapped, 30-day-overlap-filtered NT 10-K/"
        "10-Q or 8-K Item 4.02/1.03 event 2019-01-01..2025-12-31 "
        f"({len(events)} events; no sampling, no top-ups) that survives "
        "the v2 data-integrity guards (live-CIK identity, traded-rows "
        "day indexing, >=50x step artifact) and passes the liquidity "
        "floor AT ELIGIBILITY: close[0] >= $1.00 AND median daily "
        "dollar volume (close x volume) >= $100,000 over traded days in "
        "[filing_date - 30cd, day 0) with >= 5 traded days in that "
        "window.",
        "",
        f"**Attrition:** {len(events)} eligible -> "
        f"**{len(records)} floor-passing population** "
        f"({len(exclusions)} excluded: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(excl_by_cat.items()))
        + "). Reasons: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(excl_by_reason.items()))
        + ".",
        "",
        f"**Delisting evidence among exclusions:** {n_npd} events had no "
        f"usable price data (non-population by construction); {ev_npd} of "
        "them carry delisting evidence (Form 25/15 or Item 1.03 within "
        f"filing_date + {DROP_EVIDENCE_GRACE_CAL_DAYS}cd). These are the "
        "names vendors purged — the PREREG-known residual UPWARD bias "
        "channel: a floor-eligible name that delisted fast enough to "
        f"lose its history is invisible here. Of the {n_floor} "
        f"floor-failing exclusions, {ev_floor} carry delisting evidence "
        "(these are legitimately outside the tradable population).",
        "",
        f"**Delisting tail inside the population:** {n_trunc} of "
        f"{len(records)} events have series ending inside [0,+60td]; "
        f"{n_trunc_ev} carry delisting evidence within the window. "
        "PRIMARY treatment carries the last close flat to +60 (biases "
        "toward zero; gates). SECONDARY appends a one-time -55% at the "
        "last close when evidence exists (never gates).",
        "",
        "## AUDIT FIXES APPLIED (2026-09-02) — before/after",
        "",
        *audit_md_lines(audit),
        "",
        "## SEEN-DATA ASTERISK (PREREG honesty disclosure)",
        "",
        "v2's diagnostics were SEEN before v3 was registered: in-sample "
        "pooled median -17.0%, 2026 confirmation median -29.7%, "
        "liquid-tercile mean -11.8% (t -4.4). The v3 estimand and floor "
        "were chosen KNOWING those numbers, so an in-sample pass here "
        "carries a seen-data asterisk and can never carry the evidential "
        "weight of a first registration. The genuinely clean tests are "
        "(a) thresholds set well inside the seen values and (b) future "
        "confirmation windows (2027+). If the gate fails: archive, "
        "nothing deploys, no v4 re-registration against this history.",
        "",
        "## Gate (conditions 1-3 in-sample; PRIMARY observed-terminal)",
        "",
        f"- Condition 1 — population n = {len(records)} >= {GATE_MIN_N}: "
        f"{'MET' if cond1 else 'NOT MET'}",
        f"- Condition 2 — pooled median 0->+60 = **{fmt_pct(g['median'])}"
        f"** <= -5.00%; sign test p = "
        f"{fmt_p(g['sign_test']['p_two_sided'])} < 0.05 "
        f"({g['sign_test']['n_neg']} neg / {g['sign_test']['n_pos']} pos, "
        f"{g['sign_test']['n_ties_dropped']} ties dropped); bootstrap "
        f"95% CI [{fmt_pct(ci['lo'] if ci else None)}, "
        f"{fmt_pct(ci['hi'] if ci else None)}] entirely below 0: "
        f"{'MET' if cond2 else 'NOT MET'}",
        f"- Condition 3 — median negative in {neg_years} of 7 years "
        f"(need >= {GATE_NEG_YEARS_MIN}): {'MET' if cond3 else 'NOT MET'}",
        f"- **In-sample gate (1-3): {'PASSED' if passed else 'FAILED'}** "
        "— condition 4 (2026 confirmation, same pipeline + floor, "
        "median <= -5.0%) is the auditor's job; 2026 is seen twice and "
        "can confirm, not prove.",
        "",
        "## Both treatments side by side (pooled 0->60)",
        "",
        "| treatment | n | median | mean | trimmed mean (10%/tail) | "
        "sign p | bootstrap 95% CI (median) |",
        "|---|---|---|---|---|---|---|",
        f"| PRIMARY observed-terminal (gates) | {g['n']} | "
        f"**{fmt_pct(g['median'])}** | {fmt_pct(g['mean'])} | "
        f"{fmt_pct(g['trimmed_mean_10pct'])} | "
        f"{fmt_p(g['sign_test']['p_two_sided'])} | "
        f"[{fmt_pct(ci['lo']) if ci else 'n/a'}, "
        f"{fmt_pct(ci['hi']) if ci else 'n/a'}] |",
        f"| SECONDARY -55% imputed (reported) | {gi['n']} | "
        f"{fmt_pct(gi['median'])} | {fmt_pct(gi['mean'])} | "
        f"{fmt_pct(gi['trimmed_mean_10pct'])} | "
        f"{fmt_p(gi['sign_test']['p_two_sided'])} | "
        + (lambda c: f"[{fmt_pct(c['lo'])}, {fmt_pct(c['hi'])}] |"
           )(gi["bootstrap_median_ci95"]),
        "",
        "## Sensitivities",
        "",
        (f"- close[-1] anchor: median "
         f"{fmt_pct(sens_m1['median']) if sens_m1 else 'n/a'} "
         f"(n = {sens_m1['n'] if sens_m1 else 0}, sign p = "
         f"{fmt_p(sens_m1['sign_test']['p_two_sided']) if sens_m1 else 'n/a'}"
         f", CI [{fmt_pct(sens_m1['bootstrap_median_ci95']['lo']) if sens_m1 else 'n/a'}, "
         f"{fmt_pct(sens_m1['bootstrap_median_ci95']['hi']) if sens_m1 else 'n/a'}]). "
         "Gate uses close[0] only."),
        (f"- Per-ticker collapsed (one obs per ticker = median of its "
         f"event returns; addresses clustering): median "
         f"{fmt_pct(sens_ticker['median'])} across "
         f"{sens_ticker['n_tickers']} tickers, sign p = "
         f"{fmt_p(sens_ticker['sign_test']['p_two_sided'])}, CI "
         f"[{fmt_pct(sens_ticker['bootstrap_median_ci95']['lo'])}, "
         f"{fmt_pct(sens_ticker['bootstrap_median_ci95']['hi'])}]."),
        f"- Truncated-in-window: {n_trunc} events "
        f"({100 * n_trunc / max(len(records), 1):.1f}% of population), "
        f"{n_trunc_ev} with delisting evidence; PRIMARY carries last "
        "close flat (toward zero), SECONDARY imputes -55% on evidence.",
        "",
        "## Results — PRIMARY (observed-terminal); medians gate, "
        "means/trimmed means are diagnostics",
        "",
        md_table("Pooled", [("all events", pooled)]),
        md_table("By form family", by_family),
        md_table("By exact form", by_form),
        md_table("By dollar-volume tercile WITHIN the floored population "
                 "(mean close x volume, days -30..-1)", by_terc),
        md_table("By year", by_year),
        "## Results — SECONDARY (-55% imputed at delisting)",
        "",
        md_table("Pooled (imputed)", [("all events", pooled_imp)]),
        md_table("By form family (imputed)", by_family_imp),
        md_table("By year (imputed)", by_year_imp),
        "## Notes",
        "",
        "- y1 = close[0]->close[+5]; y2 = close[+5]->close[+60]; gate = "
        "close[0]->close[+60]; all minus the same-window IWM return. "
        "Truncated tails use the IWM calendar.",
        "- Sign test: exact two-sided binomial, H0 median 0, ties "
        "(gate == 0 exactly) dropped and counted; p = 2 x min(tail), "
        "capped at 1.",
        "- Bootstrap: 10,000 resamples with replacement of the event "
        "returns, percentile method, random.Random(42).",
        "- Trimmed mean drops floor(10% x n) observations from EACH tail.",
        "- Price chain per ticker: v3 cache -> v2 cache -> v1 Nasdaq "
        "cache -> Nasdaq API -> Yahoo v8 (bare-UA).",
        "- Delisting evidence = Form 25/25A / 15/15A / 8-K Item 1.03 in "
        "the filer's EDGAR submissions JSON (within [day0, day60] for "
        "population events; within filing_date + "
        f"{DROP_EVIDENCE_GRACE_CAL_DAYS}cd for exclusions).",
        "- The -55% imputation is a literature convention (Shumway-"
        "style), not measured; it never gates.",
        "- Deployment if all four gate conditions pass (pre-committed, "
        "long-only): GUARD RULE (sell held names on distress filing) + "
        "weekly DISTRESS LOG. No shorts, no options, regardless.",
        "- Residual limitations (PREREG): liquid names with purged "
        "vendor histories quantified above (delisting evidence among "
        "no-price exclusions) — residual UPWARD bias; unadjusted splits "
        "< 50x undetectable by the step guard on sub-penny names are "
        "largely mooted by the $1 floor; sign test assumes "
        "exchangeability — per-ticker-collapsed sensitivity reported.",
    ]
    with open(RESULTS_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("wrote results.json and results.md", flush=True)
    print(json.dumps({"gate": results["gate"],
                      "population_n": len(records),
                      "exclusions_by_category": excl_by_cat}, indent=1),
          flush=True)


if __name__ == "__main__":
    main()
