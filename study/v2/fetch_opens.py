#!/usr/bin/env python3
"""Pull daily OPENS for the tradeability lane (tradeability_PREREG.md).

The v2 price caches hold closes only. open[+1] (next trading day's open)
is the primary tradeability anchor, so opens are re-pulled from the Yahoo
v8 chart API (bare "Mozilla/5.0" UA, paced, query1/query2 fallback) and
cached under <scratchpad>/edgar-signal-v2/cache/opens/<TICKER>.json as
{"symbol", "fetched", "source", "series": {iso_date: [open, close, volume]}}
or "series": null when Yahoo definitively has no such symbol.

Read-only with respect to every other cache. Pure stdlib.
"""
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get(
    "EDGAR_SCRATCH",
    "/private/tmp/claude-501/-Users-kadigari/"
    "b916cb25-0437-4dc6-b367-30904919492b/scratchpad")
OPENS_CACHE = os.path.join(SCRATCH, "edgar-signal-v2", "cache", "opens")
YAHOO_UA = "Mozilla/5.0"
SPACING_S = 2.5
MAX_RETRIES = 4
CALIBRATION_TICKERS = ("HIMS", "RILY", "HLIT", "VERI", "HUBG", "BALY")
TIER1_DOLLAR_VOL = 1_000_000.0
NO_DATA = "NO_DATA"

_host = ["query1"]
_last = [0.0]


def cache_name(symbol):
    return symbol.replace("/", "_").replace(".", "_") + ".json"


def _get(url):
    wait = SPACING_S - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": YAHOO_UA})
    _last[0] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except Exception:  # noqa: BLE001
        return -1, None


def yahoo_ohlc(symbol):
    """{iso_date: [open, close, volume]} | NO_DATA | None (transient)."""
    ysym = urllib.parse.quote(symbol.replace(".", "-"), safe="")
    for attempt in range(MAX_RETRIES):
        url = (f"https://{_host[0]}.finance.yahoo.com/v8/finance/chart/"
               f"{ysym}?range=10y&interval=1d")
        status, body = _get(url)
        if status == 200 and body is not None:
            try:
                payload = json.loads(body.decode("utf-8", "replace"))
                result = payload["chart"]["result"][0]
                stamps = result["timestamp"]
                quote = result["indicators"]["quote"][0]
            except (ValueError, KeyError, TypeError, IndexError):
                return NO_DATA
            out = {}
            for ts, o, c, v in zip(stamps, quote.get("open", []),
                                   quote.get("close", []),
                                   quote.get("volume", [])):
                if o is None and c is None:
                    continue
                d = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()
                out[d.isoformat()] = [o, c, v]
            return out if out else NO_DATA
        if status in (400, 404):
            return NO_DATA
        if status in (429, 403):
            time.sleep(30 * (attempt + 1))
            _host[0] = "query2" if _host[0] == "query1" else "query1"
        else:
            time.sleep(3 * (attempt + 1))
    return None


def load_records():
    with gzip.open(os.path.join(BASE, "results.json.gz")) as fh:
        in_sample = json.load(fh)["records"]
    with open(os.path.join(BASE, "results_2026.json")) as fh:
        confirmation = json.load(fh)["records"]
    return in_sample, confirmation


def ordered_tickers(in_sample, confirmation):
    """Tier-1 names first so the verdict cell is covered even if Yahoo
    starts throttling; then everything else; IWM and calibration names
    up front because they are cheap and load-bearing."""
    tiered, rest = [], []
    for rec in in_sample + confirmation:
        dv = rec["dollar_vol"]
        bucket = tiered if dv is not None and dv >= TIER1_DOLLAR_VOL else rest
        if rec["ticker"] not in bucket:
            bucket.append(rec["ticker"])
    seen, out = set(), []
    for t in ["IWM", *CALIBRATION_TICKERS, *tiered, *rest]:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def main():
    os.makedirs(OPENS_CACHE, exist_ok=True)
    in_sample, confirmation = load_records()
    tickers = ordered_tickers(in_sample, confirmation)
    print(f"{len(tickers)} tickers to fetch opens for", flush=True)
    n_ok = n_null = n_transient = n_cached = 0
    for k, sym in enumerate(tickers):
        path = os.path.join(OPENS_CACHE, cache_name(sym))
        if os.path.exists(path):
            n_cached += 1
            continue
        series = yahoo_ohlc(sym)
        if series is None:
            n_transient += 1
            print(f"  transient failure: {sym} (not cached)", flush=True)
            continue
        with open(path, "w") as fh:
            json.dump({"symbol": sym,
                       "fetched": dt.datetime.now(dt.timezone.utc).isoformat(),
                       "source": "yahoo-v8-chart",
                       "series": None if series == NO_DATA else series}, fh)
        if series == NO_DATA:
            n_null += 1
        else:
            n_ok += 1
        if (k + 1) % 25 == 0:
            print(f"  {k + 1}/{len(tickers)} ok={n_ok} null={n_null} "
                  f"transient={n_transient} cached={n_cached}", flush=True)
    print(f"done: ok={n_ok} null={n_null} transient={n_transient} "
          f"cached={n_cached}", flush=True)
    return 0 if n_transient == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
