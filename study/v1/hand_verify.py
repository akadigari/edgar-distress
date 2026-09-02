#!/usr/bin/env python3
"""Independent end-to-end verification of selected events.

Fetches (a) the company's EDGAR submissions JSON to confirm form/date/items,
(b) FRESH price data from the Nasdaq API (no cache reuse), and recomputes
y1/y2/gate exactly from the PREREG definitions with independent code.
"""
import json
import time
import datetime as dt
import urllib.request

SEC_UA = "edgar-distress-research/0.1 arkadigari@gmail.com"
NASDAQ_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
             "AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/126.0.0.0 Safari/537.36")

TARGETS = [
    # ticker, cik, filing_date, form, expected item
    ("PCG", 1004980, "2019-01-14", "8-K", "1.03"),
    ("ATLX", 1540684, "2020-11-16", "NT 10-Q", ""),
    ("CGC", 1737927, "2023-05-10", "8-K", "4.02"),
    ("KPRX", 1372514, "2022-05-17", "NT 10-Q", ""),
]


def get(url, ua, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": ua,
                                               "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def sec_filing(cik, filing_date, form):
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    sub = get(url, SEC_UA)
    hits = []
    files = [sub["filings"]["recent"]]
    for extra in sub["filings"].get("files", []):
        time.sleep(0.2)
        files.append(get("https://data.sec.gov/submissions/" + extra["name"],
                         SEC_UA))
    for rec in files:
        n = len(rec["form"])
        for i in range(n):
            if rec["filingDate"][i] == filing_date and rec["form"][i] == form:
                hits.append({
                    "adsh": rec["accessionNumber"][i],
                    "form": rec["form"][i],
                    "filingDate": rec["filingDate"][i],
                    "acceptance": rec["acceptanceDateTime"][i],
                    "items": rec.get("items", [""] * n)[i],
                })
    return sub.get("name"), hits


def nasdaq(symbol, fromdate, todate, assetclass="stocks"):
    url = (f"https://api.nasdaq.com/api/quote/{symbol}/historical"
           f"?assetclass={assetclass}&fromdate={fromdate}&todate={todate}"
           f"&limit=9999")
    payload = get(url, NASDAQ_UA)
    rows = (((payload or {}).get("data") or {}).get("tradesTable")
            or {}).get("rows") or []
    out = {}
    for r in rows:
        d = dt.datetime.strptime(r["date"], "%m/%d/%Y").date().isoformat()
        out[d] = float(r["close"].replace("$", "").replace(",", ""))
    return out


def leg(prices_map, sorted_dates, date_iso):
    """Close on date, else nearest prior."""
    if date_iso in prices_map:
        return prices_map[date_iso]
    prior = [d for d in sorted_dates if d < date_iso]
    return prices_map[prior[-1]] if prior else None


def main():
    results = json.load(open(
        "/private/tmp/claude-501/-Users-kadigari/"
        "b916cb25-0437-4dc6-b367-30904919492b/scratchpad/edgar-signal/"
        "results.json"))
    recs = {(r["ticker"], r["filing_date"]): r for r in results["records"]}

    iwm = nasdaq("IWM", "2018-12-01", "2026-08-31", assetclass="etf")
    iwm_dates = sorted(iwm)
    time.sleep(1.6)

    for ticker, cik, fdate, form, item in TARGETS:
        print("=" * 72)
        name, hits = sec_filing(cik, fdate, form)
        print(f"{ticker} ({name}) {form} filed {fdate}, expected item "
              f"[{item}]")
        for h in hits:
            print(f"  EDGAR: {h['adsh']} form={h['form']} "
                  f"filed={h['filingDate']} accepted={h['acceptance']} "
                  f"items=[{h['items']}]")
        time.sleep(1.6)
        f = dt.date.fromisoformat(fdate)
        # Nasdaq API quirk (independently confirmed): returns 0 rows when
        # todate is far in the past, so fetch through today.
        px = nasdaq(ticker, (f - dt.timedelta(days=10)).isoformat(),
                    dt.date.today().isoformat())
        time.sleep(1.6)
        ds = sorted(px)
        # day0 = first trading day on/after filing date
        on_after = [d for d in ds if d >= fdate]
        day0 = on_after[0]
        d5, d60 = on_after[5], on_after[60]
        prior = [d for d in ds if d < fdate]
        dm1 = prior[-1] if prior else None
        p0, p5, p60 = px[day0], px[d5], px[d60]
        m0 = leg(iwm, iwm_dates, day0)
        m5 = leg(iwm, iwm_dates, d5)
        m60 = leg(iwm, iwm_dates, d60)
        y1 = (p5 / p0 - 1) - (m5 / m0 - 1)
        y2 = (p60 / p5 - 1) - (m60 / m5 - 1)
        gate = (p60 / p0 - 1) - (m60 / m0 - 1)
        print(f"  fresh prices: day-1={dm1} close={px.get(dm1)}  "
              f"day0={day0} close={p0}  day5={d5} close={p5}  "
              f"day60={d60} close={p60}")
        print(f"  IWM: {m0} / {m5} / {m60}")
        print(f"  recomputed y1={y1:+.6f} y2={y2:+.6f} gate={gate:+.6f}")
        r = recs.get((ticker, fdate))
        if r:
            print(f"  results.json y1={r['y1']:+.6f} y2={r['y2']:+.6f} "
                  f"gate={r['gate']:+.6f}  "
                  f"dates {r['day0']}/{r['day5']}/{r['day60']}")
            ok = (abs(y1 - r["y1"]) < 1e-6 and abs(y2 - r["y2"]) < 1e-6
                  and abs(gate - r["gate"]) < 1e-6
                  and (day0, d5, d60) == (r["day0"], r["day5"], r["day60"]))
            print(f"  MATCH: {ok}")
        if dm1:
            gate_alt = (p60 / px[dm1] - 1) - (m60 / leg(iwm, iwm_dates, dm1) - 1)
            print(f"  close[-1]-anchored gate: {gate_alt:+.6f}")


if __name__ == "__main__":
    main()
