#!/usr/bin/env python3
"""Build historical CIK->ticker mapping from Wayback captures of
company_tickers.json (one capture per quarter, 2018Q4-2026Q3) plus the
live file. Output: mapping.json {cik: [{ticker, first_seen, last_seen}]}.

Pure stdlib. All fetches cached under cache/ so reruns never refetch.
"""

import json
import os
import time
import urllib.request

V2 = ("/private/tmp/claude-501/-Users-kadigari/"
      "b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal-v2")
CDX_FILE = f"{V2}/cache/cdx/company_tickers_cdx.json"
WB_DIR = f"{V2}/cache/wayback"
OUT = f"{V2}/mapping.json"
LIVE_URL = "https://www.sec.gov/files/company_tickers.json"
LIVE_CACHE = f"{WB_DIR}/live_20260901.json"
UA = "edgar-distress-v2/0.1 arkadigari@gmail.com"
WAYBACK_GAP_SECONDS = 1.5
TODAY_STAMP = "20260901"


def fetch(url, headers, cache_path, gap):
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 1000:
        with open(cache_path, "rb") as fh:
            return fh.read()
    for attempt in range(6):
        time.sleep(gap)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = resp.read()
            json.loads(body.decode("utf-8"))  # validate before caching
            with open(cache_path, "wb") as fh:
                fh.write(body)
            return body
        except Exception as exc:  # noqa: BLE001 - retry transient failures
            code = getattr(exc, "code", None)
            backoff = 3 * 2 ** attempt if code in (429, 503) else 2 + attempt
            print(f"  retry {attempt + 1} ({exc}) sleep {backoff}s: {url}")
            time.sleep(backoff)
    print(f"  GIVING UP on {url}")
    return None


def quarterly_timestamps():
    """First capture per (year, quarter), 2018Q4 through 2026."""
    with open(CDX_FILE) as fh:
        rows = json.load(fh)
    picked = {}
    for row in rows[1:]:
        stamp = row[1]
        year, month = int(stamp[:4]), int(stamp[4:6])
        quarter = (year, (month - 1) // 3 + 1)
        if quarter < (2018, 4):
            continue
        if quarter not in picked:
            picked[quarter] = stamp
    return [picked[q] for q in sorted(picked)]


def parse_rows(body):
    """Yield (cik, ticker) from a company_tickers.json body (dict or list)."""
    data = json.loads(body.decode("utf-8"))
    rows = data.values() if isinstance(data, dict) else data
    for row in rows:
        try:
            yield str(int(row["cik_str"])), row["ticker"].strip().upper()
        except (KeyError, TypeError, ValueError):
            continue


def main():
    stamps = quarterly_timestamps()
    print(f"quarterly capture picks: {len(stamps)}")

    links = {}  # (cik, ticker) -> [first_seen, last_seen] as YYYYMMDD
    captures_used = 0

    def absorb(body, day_stamp):
        nonlocal captures_used
        count = 0
        for cik, ticker in parse_rows(body):
            if not ticker:
                continue
            window = links.get((cik, ticker))
            if window is None:
                links[(cik, ticker)] = [day_stamp, day_stamp]
            else:
                window[0] = min(window[0], day_stamp)
                window[1] = max(window[1], day_stamp)
            count += 1
        captures_used += 1
        print(f"  {day_stamp}: {count} links")

    for stamp in stamps:
        url = f"https://web.archive.org/web/{stamp}id_/{LIVE_URL}"
        body = fetch(url, {"User-Agent": UA}, f"{WB_DIR}/{stamp}.json",
                     WAYBACK_GAP_SECONDS)
        if body is not None:
            absorb(body, stamp[:8])

    live = fetch(LIVE_URL, {"User-Agent": UA, "Accept": "application/json"},
                 LIVE_CACHE, 0.15)
    if live is None:
        raise RuntimeError("live company_tickers.json fetch failed")
    absorb(live, TODAY_STAMP)

    mapping = {}
    for (cik, ticker), (first, last) in sorted(links.items()):
        mapping.setdefault(cik, []).append(
            {"ticker": ticker, "first_seen": first, "last_seen": last})
    with open(OUT, "w") as fh:
        json.dump(mapping, fh)
    print(f"captures used: {captures_used}")
    print(f"ciks: {len(mapping)}  links: {len(links)}")
    with open(f"{V2}/mapping_meta.json", "w") as fh:
        json.dump({"captures_used": captures_used,
                   "stamps": stamps + [f"live_{TODAY_STAMP}"]}, fh, indent=2)


if __name__ == "__main__":
    main()
