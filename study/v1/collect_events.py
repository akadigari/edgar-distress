#!/usr/bin/env python3
"""Collect in-sample EDGAR distress-filing events per PREREG.md.

Forms: NT 10-K, NT 10-Q (exact), 8-K family with Item 4.02 or 1.03.
Window: 2019-01-01 .. 2025-12-31. Pure stdlib.

FTS cache quirk (verified live 2026-09-01): efts.sec.gov caches results by
(q, forms, startdt, enddt, from, size) but NOT by the `items` param value, so
two queries differing only in items= return the first cached result. Defense:
the 4.02 sweep uses calendar-month slices and the 1.03 sweep uses half-month
slices (no (startdt, enddt) pair collides), and every hit is verified
client-side against its `items` array.
"""

import json
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

BASE = "https://efts.sec.gov/LATEST/search-index"
UA = "edgar-distress-research/0.1 arkadigari@gmail.com"
START_YEAR = 2019
END_YEAR = 2025
PAGE_SIZE = 100
MAX_FROM = 9900
REQUEST_GAP_SECONDS = 0.17
OUT_RAW = "/private/tmp/claude-501/-Users-kadigari/b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal/raw_filings.json"

_last_request_time = [0.0]


def fetch_json(url):
    """GET a URL with rate limiting, retries, and backoff."""
    for attempt in range(6):
        wait = REQUEST_GAP_SECONDS - (time.time() - _last_request_time[0])
        if wait > 0:
            time.sleep(wait)
        _last_request_time[0] = time.time()
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - retry any transient failure
            code = getattr(exc, "code", None)
            backoff = 2 ** attempt if code in (429, 503) else 1 + attempt
            print(f"  retry {attempt + 1} ({exc}) sleeping {backoff}s: {url}")
            time.sleep(backoff)
    raise RuntimeError(f"failed after retries: {url}")


def month_slices():
    """Yield (startdt, enddt) calendar-month pairs across the window."""
    for year in range(START_YEAR, END_YEAR + 1):
        for month in range(1, 13):
            first = date(year, month, 1)
            last = (date(year + (month == 12), month % 12 + 1, 1)
                    - timedelta(days=1))
            yield first.isoformat(), last.isoformat()


def half_month_slices():
    """Yield (startdt, enddt) half-month pairs (1-15, 16-end)."""
    for year in range(START_YEAR, END_YEAR + 1):
        for month in range(1, 13):
            mid = date(year, month, 15)
            last = (date(year + (month == 12), month % 12 + 1, 1)
                    - timedelta(days=1))
            yield date(year, month, 1).isoformat(), mid.isoformat()
            yield date(year, month, 16).isoformat(), last.isoformat()


def sweep(forms, slices, items=None, accept_forms=None, require_item=None):
    """Enumerate FTS hits for a form over date slices; dedupe by accession."""
    filings = {}
    for startdt, enddt in slices:
        offset = 0
        total = None
        while True:
            params = {"forms": forms, "dateRange": "custom",
                      "startdt": startdt, "enddt": enddt,
                      "from": offset, "size": PAGE_SIZE}
            if items:
                params["items"] = items
            url = BASE + "?" + urllib.parse.urlencode(params)
            data = fetch_json(url)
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
                        }
            offset += PAGE_SIZE
            if offset >= min(total, MAX_FROM) or not hits:
                break
        if total and total >= MAX_FROM:
            print(f"  WARNING: slice {startdt}..{enddt} hit 10k cap "
                  f"(total={total})")
    return list(filings.values())


def main():
    results = {}

    print("Sweep NT 10-K ...")
    results["NT 10-K"] = sweep(
        "NT 10-K", month_slices(), accept_forms={"NT 10-K"})
    print(f"  {len(results['NT 10-K'])} filings")

    print("Sweep NT 10-Q ...")
    results["NT 10-Q"] = sweep(
        "NT 10-Q", month_slices(), accept_forms={"NT 10-Q"})
    print(f"  {len(results['NT 10-Q'])} filings")

    print("Sweep 8-K item 4.02 (monthly slices) ...")
    results["8-K 4.02"] = sweep(
        "8-K", month_slices(), items="4.02", require_item="4.02")
    print(f"  {len(results['8-K 4.02'])} filings")

    print("Sweep 8-K item 1.03 (half-month slices) ...")
    results["8-K 1.03"] = sweep(
        "8-K", half_month_slices(), items="1.03", require_item="1.03")
    print(f"  {len(results['8-K 1.03'])} filings")

    with open(OUT_RAW, "w") as fh:
        json.dump(results, fh)
    print("wrote", OUT_RAW)


if __name__ == "__main__":
    main()
