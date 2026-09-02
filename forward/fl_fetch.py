#!/usr/bin/env python3
"""External data access for the forward ledger. Pure stdlib.

Every call is paced per source and cached on disk under cache/ so a re-run
on the same day never hits a source twice. Sources and conventions:

  EFTS   efts.sec.gov full-text search, declared email UA, 0.17s spacing.
         The sweep() function is v2's collect_events.sweep() with a disk
         cache added (collect_events.py lives outside the repo, so it is
         copied, not imported). Cache-quirk defense: EFTS caches results by
         (q, forms, startdt, enddt, from, size) but NOT by `items`, so this
         module never issues two queries that differ only in items=. The
         8-K sweep runs once without items= and filters client-side.
  SEC    company_tickers.json, declared email UA, same spacing.
  Yahoo  v8 chart API, bare "Mozilla/5.0" UA (the full Chrome UA gets 429),
         2.5s spacing, query1 then query2 on 429/403.
  Cboe   delayed quotes JSON, keyless, 1.0s spacing.

Return conventions: NO_DATA for a definitive miss (400/404 or an empty
payload), None for a transient failure. Transient failures are never
cached. A wall-clock deadline stops new network calls late in a run so the
GitHub job never exceeds its 15 minute budget.
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")

SEC_UA = "edgar-distress-forward/0.1 arkadigari@gmail.com"
YAHOO_UA = "Mozilla/5.0"
CBOE_UA = "Mozilla/5.0"

EFTS_BASE = "https://efts.sec.gov/LATEST/search-index"
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
CBOE_URL = "https://cdn.cboe.com/api/global/delayed_quotes/options/{sym}.json"

SPACING_S = {"efts": 0.17, "sec": 0.17, "yahoo": 2.5, "cboe": 1.0}
MAX_RETRIES = 3
RATE_LIMIT_SLEEP_S = 20
TRANSIENT_SLEEP_S = 3
# Statuses that mean "this source has nothing for that symbol". Cboe's CDN
# answers 403 (S3 AccessDenied) for a root with no listed options
# (verified 2026-09-02: KARX, SGMOQ), while Yahoo's 403 is a rate limit.
DEFINITIVE_STATUS = {"efts": {400, 404}, "sec": {400, 404},
                     "yahoo": {400, 404}, "cboe": {400, 403, 404}}
PAGE_SIZE = 100
MAX_FROM = 9900
DEFAULT_DEADLINE_S = 11 * 60

NO_DATA = "NO_DATA"


class DeadlineExceeded(RuntimeError):
    """Raised when a network call is requested after the run deadline."""


class Fetcher:
    """Paced, cached GET client. One instance per run."""

    def __init__(self, run_stamp, deadline_s=DEFAULT_DEADLINE_S):
        self.run_stamp = run_stamp  # ISO date used to partition day caches
        self.started = time.time()
        self.deadline_s = deadline_s
        self._last = {k: 0.0 for k in SPACING_S}
        self._yahoo_host = "query1"
        self.calls = {k: 0 for k in SPACING_S}
        self.cache_hits = 0

    # ------------------------------------------------------------ plumbing

    def seconds_left(self):
        return self.deadline_s - (time.time() - self.started)

    def _cache_path(self, *parts):
        path = os.path.join(CACHE, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def _paced_get(self, url, source, headers):
        wait = SPACING_S[source] - (time.time() - self._last[source])
        if wait > 0:
            time.sleep(wait)
        self._last[source] = time.time()
        self.calls[source] += 1
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except Exception:  # noqa: BLE001 - network errors are transient here
            return -1, None

    def _get_bytes(self, url, source, headers, cache_path):
        """Cached GET. Empty cache file = known NO_DATA."""
        if os.path.exists(cache_path):
            self.cache_hits += 1
            with open(cache_path, "rb") as fh:
                body = fh.read()
            return body if body else NO_DATA
        if self.seconds_left() <= 0:
            raise DeadlineExceeded(f"deadline hit before {url}")
        for attempt in range(MAX_RETRIES):
            status, body = self._paced_get(url, source, headers)
            if status == 200 and body is not None:
                with open(cache_path, "wb") as fh:
                    fh.write(body)
                return body
            if status in DEFINITIVE_STATUS[source]:
                with open(cache_path, "wb") as fh:
                    fh.write(b"")
                return NO_DATA
            if status in (429, 403):
                if source == "yahoo":
                    self._yahoo_host = ("query2" if self._yahoo_host == "query1"
                                        else "query1")
                time.sleep(RATE_LIMIT_SLEEP_S * (attempt + 1))
            else:
                time.sleep(TRANSIENT_SLEEP_S * (attempt + 1))
        return None

    @staticmethod
    def _decode(body):
        if body in (None, NO_DATA):
            return body
        try:
            return json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            return None

    @staticmethod
    def sha256(body):
        return hashlib.sha256(body).hexdigest() if body not in (None, NO_DATA) \
            else None

    # ---------------------------------------------------------------- EFTS

    def efts_page(self, forms, startdt, enddt, offset, items=None):
        params = {"forms": forms, "dateRange": "custom", "startdt": startdt,
                  "enddt": enddt, "from": offset, "size": PAGE_SIZE}
        if items:
            params["items"] = items
        url = EFTS_BASE + "?" + urllib.parse.urlencode(params)
        key = f"{forms.replace(' ', '_')}_{startdt}_{enddt}_{items or 'all'}_{offset}.json"
        body = self._get_bytes(url, "efts", {"User-Agent": SEC_UA,
                                              "Accept": "application/json"},
                               self._cache_path("efts", key))
        data = self._decode(body)
        if data in (None, NO_DATA):
            raise RuntimeError(f"EFTS unavailable: {url}")
        return data

    def sweep(self, forms, slices, items=None, accept_forms=None,
              require_item=None):
        """collect_events.sweep(), verbatim logic, cached page fetches.

        Enumerates FTS hits for a form over date slices; dedupes by
        (accession, cik); verifies form and items client-side.
        """
        filings = {}
        for startdt, enddt in slices:
            offset = 0
            total = None
            while True:
                data = self.efts_page(forms, startdt, enddt, offset, items)
                hits = data["hits"]["hits"]
                total = data["hits"]["total"]["value"]
                for hit in hits:
                    src = hit["_source"]
                    form = src.get("form", "")
                    if accept_forms and form not in accept_forms:
                        continue
                    hit_items = src.get("items") or []
                    if require_item and require_item not in hit_items:
                        continue
                    adsh = src["adsh"]
                    for cik in src.get("ciks", []):
                        key = (adsh, cik)
                        if key not in filings:
                            filings[key] = {
                                "adsh": adsh,
                                "cik": str(int(cik)),
                                "form": form,
                                "file_date": src["file_date"],
                                "items": hit_items,
                                "display_names": src.get("display_names") or [],
                            }
                offset += PAGE_SIZE
                if offset >= min(total, MAX_FROM) or not hits:
                    break
        return list(filings.values())

    # ----------------------------------------------------------------- SEC

    def company_tickers(self):
        """Live company_tickers.json rows (list of dicts), cached per day."""
        body = self._get_bytes(SEC_TICKERS_URL, "sec", {"User-Agent": SEC_UA},
                               self._cache_path(
                                   "sec", f"company_tickers_{self.run_stamp}.json"))
        data = self._decode(body)
        if not isinstance(data, dict):
            raise RuntimeError("company_tickers.json unavailable")
        return list(data.values())

    # --------------------------------------------------------------- Yahoo

    def yahoo_history(self, symbol, rng="1y"):
        """{iso_date: {open, close, volume}} | NO_DATA | None. Cached per day.

        Also returns the raw sha256 via the second tuple slot so day-0 rows
        can stamp the exact response they were priced from.
        """
        ysym = urllib.parse.quote(symbol.replace(".", "-"), safe="")
        cache_path = self._cache_path("yahoo", self.run_stamp, f"{ysym}_{rng}.json")
        url = (f"https://{self._yahoo_host}.finance.yahoo.com/v8/finance/chart/"
               f"{ysym}?range={rng}&interval=1d")
        body = self._get_bytes(url, "yahoo", {"User-Agent": YAHOO_UA}, cache_path)
        payload = self._decode(body)
        if payload in (None, NO_DATA):
            return payload, None
        try:
            result = payload["chart"]["result"][0]
            stamps = result["timestamp"]
            quote = result["indicators"]["quote"][0]
            tz = result.get("meta", {}).get("exchangeTimezoneName", "America/New_York")
        except (KeyError, TypeError, IndexError):
            return NO_DATA, self.sha256(body)
        series = _yahoo_series(stamps, quote, tz)
        return (series if series else NO_DATA), self.sha256(body)

    # ---------------------------------------------------------------- Cboe

    def cboe_quotes(self, symbol):
        """(payload | NO_DATA | None, sha256). Cached per day."""
        csym = symbol.replace(".", "")  # Cboe roots carry no dots
        url = CBOE_URL.format(sym=urllib.parse.quote(csym, safe=""))
        cache_path = self._cache_path("cboe", self.run_stamp, f"{csym}.json")
        body = self._get_bytes(url, "cboe", {"User-Agent": CBOE_UA,
                                              "Accept": "application/json"},
                               cache_path)
        payload = self._decode(body)
        if payload in (None, NO_DATA):
            return payload, None
        if not isinstance(payload, dict) or "data" not in payload:
            return NO_DATA, self.sha256(body)
        return payload, self.sha256(body)


def _yahoo_series(stamps, quote, tz_name):
    """Build the per-date dict from a v8 chart quote block."""
    import datetime as dt
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001 - tzdata missing: fall back to UTC-4
        tz = dt.timezone(dt.timedelta(hours=-4))
    opens = quote.get("open") or []
    closes = quote.get("close") or []
    vols = quote.get("volume") or []
    out = {}
    for ts, o, c, v in zip(stamps, opens, closes, vols):
        if c is None:
            continue
        d = dt.datetime.fromtimestamp(ts, tz).date().isoformat()
        out[d] = {"open": float(o) if o is not None else None,
                  "close": float(c),
                  "volume": float(v) if v else 0.0}
    return out
