#!/usr/bin/env python3
"""Map v1 raw filing events to tickers with the v2 time-aware mapping and
draw the v2 sample per PREREG.md.

Mapping priority per event (PREREG fix #1):
  1. wayback  — a (cik, ticker) link from mapping.json is valid if the
     filing date falls in [first_seen - 180d, last_seen + 180d]. When a CIK
     has several valid links, prefer (a) links whose raw [first_seen,
     last_seen] window contains the filing date over tolerance-extended
     ones, then (b) smallest days-outside-window, then (c) shortest ticker
     (primary share class proxy), then (d) alphabetical. Deterministic.
  2. ixbrl    — dei:TradingSymbol from the event filing's inline XBRL
     (via the filing index on EDGAR Archives), or for NT forms (no iXBRL)
     the filer's nearest iXBRL filing within +/-1 year via the submissions
     JSON. Capped at the 400 highest-value unmapped events: item 1.03
     first, then 4.02, then NT; in-sample before 2026; chronological
     within each stratum.
  3. current  — first-listed ticker per CIK in the live
     company_tickers.json (v1's method).

Order of operations (v1-audit convention, deviation documented in the run
report): mapping -> 30-day same-ticker+form-family overlap filter ->
chronological sort -> random.Random(42).sample(kept, 800) -> re-sort.
Price eligibility is deferred to the Build step, which prices the sampled
800 and tops up deterministically from events_eligible_all.csv: for each
sampled event dropped for zero price data, take the unsampled eligible
event in the same form-type stratum (form + item label) with the smallest
filing_date >= the dropped event's date (ties broken by the chronological
sort key); if none later exists, the nearest earlier one. Repeat until 800
priced events or the stratum exhausts (then fall back to any-stratum
nearest-later).

Pure stdlib. All EDGAR fetches cached under cache/edgar/.
"""

import csv
import json
import os
import random
import re
import time
import urllib.request
from datetime import date, timedelta

V1 = ("/private/tmp/claude-501/-Users-kadigari/"
      "b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal")
V2 = ("/private/tmp/claude-501/-Users-kadigari/"
      "b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal-v2")
UA = "edgar-distress-v2/0.1 arkadigari@gmail.com"
REQUEST_GAP_SECONDS = 0.15
TOLERANCE_DAYS = 180
OVERLAP_DAYS = 30
CAP = 800
SEED = 42
IXBRL_BUDGET = 400
DISTRESS_ITEMS = ("1.03", "4.02")
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
BAD_SYMBOLS = {"N/A", "NA", "NONE", "NOT APPLICABLE"}
IXBRL_FORMS = {"8-K", "8-K/A", "10-K", "10-Q", "10-K/A", "10-Q/A"}

_last_request_time = [0.0]


def fetch_bytes(url, cache_key):
    """GET with rate limit + backoff; disk-cached (empty file = known 404)."""
    path = f"{V2}/cache/edgar/{cache_key}"
    if os.path.exists(path):
        with open(path, "rb") as fh:
            return fh.read() or None
    for attempt in range(5):
        wait = REQUEST_GAP_SECONDS - (time.time() - _last_request_time[0])
        if wait > 0:
            time.sleep(wait)
        _last_request_time[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
            with open(path, "wb") as fh:
                fh.write(body)
            return body
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                with open(path, "wb") as fh:
                    fh.write(b"")
                return None
            time.sleep(3 * 2 ** attempt if exc.code in (429, 503)
                       else 1 + attempt)
        except Exception:  # noqa: BLE001
            time.sleep(1 + attempt)
    return None


def to_date(stamp):
    return date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))


def load_events(raw_path):
    """Merge form sweeps, dedupe by (adsh, cik), v1-style item strings."""
    with open(raw_path) as fh:
        raw = json.load(fh)
    merged = {}
    for records in raw.values():
        for rec in records:
            merged.setdefault((rec["adsh"], rec["cik"]), rec)
    events = []
    for rec in merged.values():
        is_8k = not rec["form"].startswith("NT")
        item = ";".join(sorted(i for i in rec["items"]
                               if i in DISTRESS_ITEMS)) if is_8k else ""
        events.append({
            "filing_date": rec["file_date"].replace("-", ""),
            "form": rec["form"], "item": item,
            "cik": rec["cik"], "adsh": rec["adsh"],
        })
    return events


def wayback_lookup(mapping, cik, filing_date):
    """Best valid wayback link for a CIK at a date, or None."""
    best = None
    for link in mapping.get(cik, ()):
        first, last = to_date(link["first_seen"]), to_date(link["last_seen"])
        if not (first - timedelta(days=TOLERANCE_DAYS) <= filing_date
                <= last + timedelta(days=TOLERANCE_DAYS)):
            continue
        days_out = max((first - filing_date).days, 0) \
            + max((filing_date - last).days, 0)
        key = (0 if days_out == 0 else 1, days_out,
               len(link["ticker"]), link["ticker"])
        if best is None or key < best[0]:
            best = (key, link["ticker"])
    return best[1] if best else None


def extract_trading_symbol(body):
    """dei:TradingSymbol from an iXBRL htm or extracted-instance xml."""
    text = body.decode("utf-8", "replace")
    symbols = []
    for match in re.finditer(
            r'name="dei:TradingSymbol"[^>]*>(.*?)</', text, re.S):
        symbols.append(match.group(1))
    for match in re.finditer(
            r"<dei:TradingSymbol[^>]*>(.*?)</dei:TradingSymbol>", text, re.S):
        symbols.append(match.group(1))
    for sym in symbols:
        sym = re.sub(r"<[^>]+>", "", sym).strip().upper()
        if sym and sym.upper() not in BAD_SYMBOLS and TICKER_RE.match(sym):
            return sym
    return None


def symbol_from_filing(cik, adsh):
    """dei:TradingSymbol from one filing's iXBRL documents."""
    nodash = adsh.replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{nodash}"
    body = fetch_bytes(f"{base}/index.json", f"idx_{nodash}.json")
    if body is None:
        return None
    try:
        items = json.load(
            open(f"{V2}/cache/edgar/idx_{nodash}.json"))["directory"]["item"]
    except Exception:  # noqa: BLE001
        return None
    names = [it["name"] for it in items]
    # Prefer the extracted XBRL instance, then iXBRL htm documents.
    candidates = [n for n in names if n.endswith("_htm.xml")]
    candidates += [n for n in names
                   if n.endswith(".htm") and not n.startswith(nodash)
                   and "ex" not in n.lower()[:8]]
    candidates += [n for n in names
                   if n.endswith(".htm") and n not in candidates]
    for name in candidates[:4]:
        doc = fetch_bytes(f"{base}/{name}", f"doc_{nodash}_{name}")
        if doc is None:
            continue
        sym = extract_trading_symbol(doc)
        if sym:
            return sym
    return None


def ixbrl_lookup(event):
    """Fallback 2: event filing's iXBRL, else nearest iXBRL filing +/-1yr."""
    if not event["form"].startswith("NT"):
        sym = symbol_from_filing(event["cik"], event["adsh"])
        if sym:
            return sym
    cik = event["cik"]
    body = fetch_bytes(
        f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json",
        f"sub_{cik}.json")
    if body is None:
        return None
    try:
        recent = json.loads(body)["filings"]["recent"]
    except Exception:  # noqa: BLE001
        return None
    event_day = to_date(event["filing_date"])
    rows = sorted(
        (abs((date.fromisoformat(fd) - event_day).days), acc)
        for form, fd, acc, inline in zip(
            recent.get("form", []), recent.get("filingDate", []),
            recent.get("accessionNumber", []),
            recent.get("isInlineXBRL", []))
        if form in IXBRL_FORMS and inline == 1
        and abs((date.fromisoformat(fd) - event_day).days) <= 366)
    for _, acc in rows[:3]:
        sym = symbol_from_filing(cik, acc)
        if sym:
            return sym
    return None


def form_family(form):
    return "NT" if form.startswith("NT") else "8K"


def sort_key(ev):
    return (ev["filing_date"], ev["ticker"], ev["form"], ev["adsh"])


def overlap_filter(events):
    """Drop events within 30d of the last KEPT same ticker+family event."""
    events = sorted(events, key=sort_key)
    last_kept, kept = {}, []
    for ev in events:
        key = (ev["ticker"], form_family(ev["form"]))
        day = to_date(ev["filing_date"])
        prev = last_kept.get(key)
        if prev is not None and (day - prev).days <= OVERLAP_DAYS:
            continue
        last_kept[key] = day
        kept.append(ev)
    return kept


def breakdown(events):
    counts = {}
    for ev in events:
        label = ev["form"] if not ev["item"] else \
            f"{ev['form']} [{ev['item']}]"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items()))


def coverage(events, mapped):
    """Mapped share by coarse form bucket (1.03 / 4.02 / NT)."""
    def bucket(ev):
        if ev["form"].startswith("NT"):
            return "NT"
        return "1.03" if "1.03" in ev["item"] else "4.02"
    total, hit = {}, {}
    for ev in events:
        b = bucket(ev)
        total[b] = total.get(b, 0) + 1
        if ev.get("ticker"):
            hit[b] = hit.get(b, 0) + 1
    return {b: {"total": total[b], "mapped": hit.get(b, 0),
                "share": round(hit.get(b, 0) / total[b], 3)}
            for b in sorted(total)}


def main():
    os.makedirs(f"{V2}/cache/edgar", exist_ok=True)
    with open(f"{V2}/mapping.json") as fh:
        mapping = json.load(fh)

    # Current-file fallback: first-listed ticker per CIK (v1's method).
    with open(f"{V2}/cache/wayback/live_20260901.json") as fh:
        live_rows = json.load(fh)
    current_map = {}
    for row in live_rows.values():
        cik = str(int(row["cik_str"]))
        current_map.setdefault(cik, row["ticker"].strip().upper())

    insample = load_events(f"{V1}/raw_filings.json")
    confirm = load_events(f"{V1}/raw_filings_2026.json")
    print(f"in-sample raw deduped: {len(insample)}  2026: {len(confirm)}")

    # Pass 1: wayback.
    for ev in insample + confirm:
        sym = wayback_lookup(mapping, ev["cik"], to_date(ev["filing_date"]))
        if sym:
            ev["ticker"], ev["mapping_source"] = sym, "wayback"

    # Pass 2: iXBRL for the 400 highest-value unmapped events.
    def priority(pair):
        origin, ev = pair
        item_rank = (0 if "1.03" in ev["item"]
                     else 1 if "4.02" in ev["item"] else 2)
        return (item_rank, origin, ev["filing_date"], ev["adsh"])

    unmapped = [(0, ev) for ev in insample if "ticker" not in ev]
    unmapped += [(1, ev) for ev in confirm if "ticker" not in ev]
    unmapped.sort(key=priority)
    ixbrl_attempted = ixbrl_hits = 0
    for _, ev in unmapped[:IXBRL_BUDGET]:
        ixbrl_attempted += 1
        sym = ixbrl_lookup(ev)
        if sym:
            ev["ticker"], ev["mapping_source"] = sym, "ixbrl"
            ixbrl_hits += 1
        if ixbrl_attempted % 50 == 0:
            print(f"  ixbrl {ixbrl_attempted}/{min(len(unmapped), IXBRL_BUDGET)}"
                  f" hits={ixbrl_hits}", flush=True)

    # Pass 3: current file (v1's method).
    for ev in insample + confirm:
        if "ticker" not in ev and ev["cik"] in current_map:
            ev["ticker"] = current_map[ev["cik"]]
            ev["mapping_source"] = "current"

    cov_insample = coverage(insample, None)
    cov_confirm = coverage(confirm, None)

    mapped_in = [ev for ev in insample if ev.get("ticker")]
    mapped_26 = [ev for ev in confirm if ev.get("ticker")]

    eligible = overlap_filter(mapped_in)
    eligible_26 = overlap_filter(mapped_26)

    if len(eligible) > CAP:
        sampled = random.Random(SEED).sample(eligible, CAP)
        sampled.sort(key=sort_key)
    else:
        sampled = eligible

    fields = ["filing_date", "form", "item", "cik", "ticker",
              "mapping_source", "adsh"]

    def write(path, rows):
        with open(path, "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields,
                                    extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    write(f"{V2}/events_eligible_all.csv", eligible)
    write(f"{V2}/events.csv", sampled)
    write(f"{V2}/events_2026.csv", eligible_26)

    by_source = {}
    for ev in mapped_in + mapped_26:
        by_source[ev["mapping_source"]] = \
            by_source.get(ev["mapping_source"], 0) + 1

    summary = {
        "raw_insample": len(insample), "raw_2026": len(confirm),
        "mapped_insample": len(mapped_in), "mapped_2026": len(mapped_26),
        "coverage_insample": cov_insample, "coverage_2026": cov_confirm,
        "mapping_source_counts": by_source,
        "ixbrl_attempted": ixbrl_attempted, "ixbrl_hits": ixbrl_hits,
        "eligible_after_overlap": len(eligible),
        "eligible_2026_after_overlap": len(eligible_26),
        "sampled": len(sampled),
        "by_form_eligible": breakdown(eligible),
        "by_form_sampled": breakdown(sampled),
        "by_form_2026": breakdown(eligible_26),
        "tickers_sampled": len({e["ticker"] for e in sampled}),
    }
    with open(f"{V2}/map_summary.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
