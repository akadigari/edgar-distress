#!/usr/bin/env python3
"""EDGAR distress forward ledger (lane B) daily job. Pure stdlib.

Implements PREREG.md step by step. Nothing here touches strategy.md,
portfolio.json, watchlist.md, or memory/*; every position is simulated
bookkeeping on public delayed quotes. Nothing this script writes is advice.

Usage:
    python3 forward_ledger.py                  # prior business day's filings
    python3 forward_ledger.py --date 2026-08-28 # that day's filings

Files (all under this directory):
    ledger.jsonl   append-only rows: event, entry, entry_open1, exit, error.
                   Every row carries prereg_commit. Rows are never edited;
                   a later row that replaces one carries `supersedes`.
    marks/<run-date>.json  every open row's stock close, IWM close, and put
                   bid as of the last completed session (PREREG step 5).
    quotes/<event>.json    day-0 put snapshot for gate-passing events.
    results.md     regenerated every run from the files above.
    cache/         raw responses, gitignored (hashes are stamped in rows),
                   partitioned by exchange-local date and session phase
                   (pre/post close) so partial bars are never replayed.

Run order is fixed (PREREG "Daily job"): events -> mapping -> gate ->
entry -> open[+1] leg -> marks -> exits -> report. A step that fails writes
an error row and the run continues. The process always exits 0.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
V2_DIR = os.path.join(os.path.dirname(HERE), "2026-09-02-edgar-distress-v2")
sys.path.insert(0, V2_DIR)

import fl_report  # noqa: E402
import fl_rules as R  # noqa: E402
from fl_fetch import NO_DATA, DeadlineExceeded, Fetcher  # noqa: E402
from map_events import wayback_lookup  # noqa: E402  (v2 time-aware map)

LEDGER = os.path.join(HERE, "ledger.jsonl")
MARKS_DIR = os.path.join(HERE, "marks")
QUOTES_DIR = os.path.join(HERE, "quotes")
RESULTS_MD = os.path.join(HERE, "results.md")
V2_MAPPING = os.path.join(V2_DIR, "mapping.json.gz")
# A session counts as complete once the closing print has had time to settle
# in Yahoo's daily bar (the GitHub job runs at 18:40 ET; this only matters for
# local runs).
SESSION_CLOSE_ET = dt.time(16, 20)
DEFAULT_DEADLINE_S = 40 * 60


def et_now(now_utc):
    try:
        from zoneinfo import ZoneInfo
        return now_utc.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # noqa: BLE001 - tzdata missing: fall back to UTC-4
        return now_utc.astimezone(dt.timezone(dt.timedelta(hours=-4)))


# --------------------------------------------------------------- ledger I/O

def load_ledger():
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append_rows(rows):
    with open(LEDGER, "a") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")


def row_id(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12]


def load_marks_history():
    """[{run_ts, mark_date, rows: [...]}] sorted by mark_date."""
    if not os.path.isdir(MARKS_DIR):
        return []
    out = []
    for name in sorted(os.listdir(MARKS_DIR)):
        if name.endswith(".json"):
            with open(os.path.join(MARKS_DIR, name)) as fh:
                out.append(json.load(fh))
    return sorted(out, key=lambda m: m["mark_date"])


# ------------------------------------------------------------------ context

class Run:
    """Mutable per-run state: fetcher, ledger view, rows to append."""

    def __init__(self, filing_date, deadline_s):
        self.now = dt.datetime.now(dt.timezone.utc)
        self.run_ts = self.now.isoformat(timespec="seconds")
        now_et = et_now(self.now)
        self.run_date = now_et.date()  # exchange-local date
        self.session_closed = now_et.time() >= SESSION_CLOSE_ET
        self.filing_date = filing_date
        self.backfill = filing_date < R.prior_business_day(self.run_date)
        # Cache partition carries the session phase so a pre-close run's
        # partial bars and intraday option quotes are never replayed as
        # closes by a post-close run on the same date.
        phase = "post" if self.session_closed else "pre"
        self.fetcher = Fetcher(f"{self.run_date.isoformat()}_{phase}", deadline_s)
        self.ledger = load_ledger()
        self.new_rows = []
        self.series_cache = {}
        self.cboe_cache = {}
        self.calendar = []      # scheduled sessions <= mark_date (ISO)
        self.iwm = {}           # date -> {close, open, carried}
        self.mark_date = None
        self.live_by_cik = {}
        self.live_by_ticker = {}
        self.v2_map = None

    def base_row(self, row_type, **fields):
        row = {"row_type": row_type, "run_ts": self.run_ts,
               "prereg_commit": R.PREREG_COMMIT, **fields}
        row["row_id"] = row_id(row_type, self.run_ts, fields.get("event_id"),
                               fields.get("filing_date"), fields.get("date"))
        return row

    def add(self, row):
        self.new_rows.append(row)
        self.ledger.append(row)
        return row

    def error(self, step, exc, **fields):
        msg = f"{type(exc).__name__}: {exc}"
        print(f"  ERROR [{step}] {msg}", flush=True)
        return self.add(self.base_row("error", step=step, message=msg,
                                      filing_date=R.iso(self.filing_date),
                                      **fields))

    # ---- rows by event -------------------------------------------------

    def rows_of(self, row_type):
        return [r for r in self.ledger if r["row_type"] == row_type]

    def latest_event_rows(self):
        """event_id -> latest event row (pending rows get superseded)."""
        latest = {}
        for r in self.rows_of("event"):
            latest[r["event_id"]] = r
        return latest

    def has_row(self, row_type, event_id):
        return any(r["event_id"] == event_id for r in self.rows_of(row_type))

    # ---- data helpers --------------------------------------------------

    def series(self, ticker):
        """Truncated Yahoo series for a ticker, memoised per run."""
        if ticker not in self.series_cache:
            raw, sha = self.fetcher.yahoo_history(ticker)
            if raw in (None, NO_DATA):
                self.series_cache[ticker] = (raw, sha)
            else:
                self.series_cache[ticker] = (truncate(raw, self.mark_date), sha)
        return self.series_cache[ticker]

    def cboe(self, ticker):
        if ticker not in self.cboe_cache:
            self.cboe_cache[ticker] = self.fetcher.cboe_quotes(ticker)
        return self.cboe_cache[ticker]

    def cboe_status(self, payload):
        """ok | stale | no_listed_options | transient for a cboe() payload."""
        if payload is None:
            return "transient"
        if payload == NO_DATA:
            return "no_listed_options"
        if R.cboe_is_stale(payload.get("timestamp"), self.mark_date):
            return "stale"
        return "ok"


def truncate(series, as_of):
    """Drop bars after the last completed session (partial intraday bars)."""
    if as_of is None:
        return series
    cutoff = R.iso(as_of)
    return {d: bar for d, bar in series.items() if d <= cutoff}


def last_completed_session(dates, now_utc):
    """Latest date in `dates` (ISO, sorted) whose session has closed."""
    now_et = et_now(now_utc)
    today_et = now_et.date().isoformat()
    closed_today = now_et.time() >= SESSION_CLOSE_ET
    ok = [d for d in dates if d < today_et or (d == today_et and closed_today)]
    return ok[-1] if ok else None


# ------------------------------------------------------- step 0: calendar

def step_calendar(run):
    """Trading calendar = scheduled NYSE sessions (weekdays minus holidays),
    unioned with any date IWM actually printed. The mark date is the latest
    completed session for which IWM has a real bar. IWM closes on calendar
    dates Yahoo served no bar for are carried from the prior session and
    flagged, never dropped (a dropped session shifts day 0 and every
    trading-day count)."""
    raw, _ = run.fetcher.yahoo_history(R.BENCHMARK)
    if raw in (None, NO_DATA):
        raise RuntimeError(f"{R.BENCHMARK} series unavailable ({raw})")
    observed = sorted(raw)
    scheduled = R.rule_trading_days(R.parse_iso(observed[0]), et_now(run.now).date())
    all_days = sorted(set(scheduled) | set(observed))
    closed_through = last_completed_session(all_days, run.now)
    printed = [d for d in observed if closed_through and d <= closed_through]
    if not printed:
        raise RuntimeError(f"no completed {R.BENCHMARK} session in series")
    run.mark_date = printed[-1]
    run.calendar = [d for d in all_days if d <= run.mark_date]
    iwm, last = {}, None
    for d in run.calendar:
        bar = raw.get(d)
        if bar:
            last = bar["close"]
            iwm[d] = {"close": last, "open": bar.get("open"), "carried": False}
        elif last is not None:
            iwm[d] = {"close": last, "open": None, "carried": True}
    run.iwm = iwm
    carried = sorted(d for d, b in iwm.items() if b["carried"])
    print(f"  calendar: {len(run.calendar)} sessions, mark date {run.mark_date}, "
          f"IWM bars carried: {carried or 'none'}")


# ---------------------------------------------------------- step 1: events

def form_label(form, items):
    if form.startswith("NT"):
        return form
    tagged = ";".join(sorted(i for i in items if i in R.DISTRESS_ITEMS))
    return f"{form} [{tagged}]"


def fetch_filings(run):
    """PREREG step 1: NT 10-K, NT 10-Q, and 8-K family with 4.02 or 1.03."""
    d = R.iso(run.filing_date)
    slices = [(d, d)]
    found = []
    for form in R.FORMS_NT:
        found += run.fetcher.sweep(form, slices, accept_forms={form})
    for rec in run.fetcher.sweep("8-K", slices, accept_forms=set(R.FORMS_8K)):
        if any(i in rec["items"] for i in R.DISTRESS_ITEMS):
            found.append(rec)
    return found


# --------------------------------------------------------- step 2: mapping

def load_live_map(run):
    rows = run.fetcher.company_tickers()
    by_cik, by_ticker = {}, {}
    for row in rows:
        cik = str(int(row["cik_str"]))
        ticker = str(row["ticker"]).strip().upper()
        by_cik.setdefault(cik, ticker)  # first listed = primary share class
        by_ticker.setdefault(ticker, set()).add(cik)
    run.live_by_cik, run.live_by_ticker = by_cik, by_ticker


def load_v2_map(run):
    if run.v2_map is None:
        import gzip
        with gzip.open(V2_MAPPING, "rt") as fh:
            run.v2_map = json.load(fh)
    return run.v2_map


def map_cik(run, cik, filing_date):
    """(ticker, source, status). status: mapped | unmapped |
    ticker_identity_conflict (v2 guard B)."""
    ticker, source = run.live_by_cik.get(cik), "live_company_tickers"
    if not ticker:
        ticker = wayback_lookup(load_v2_map(run), cik, filing_date)
        source = "v2_wayback_map" if ticker else None
    if not ticker:
        return None, None, "unmapped"
    live_ciks = run.live_by_ticker.get(ticker)
    if live_ciks is not None and cik not in live_ciks:
        return ticker, source, "ticker_identity_conflict"
    return ticker, source, "mapped"


# ------------------------------------------------- steps 3-4: gate + entry

def process_event(run, rec, supersedes=None, prev_pending_reason=None,
                  backfill=None):
    """Write the event row (and entry row if the gate passes).

    A pending event that is still pending for the same reason writes
    nothing (the earlier pending row stands until something changes). A
    row that supersedes an earlier one inherits that row's backfill tag.
    """
    event_id = f"{rec['adsh']}:{rec['cik']}"
    filing_date = R.parse_iso(rec["file_date"])
    base = dict(event_id=event_id, adsh=rec["adsh"], cik=rec["cik"],
                form=rec["form"], items=rec.get("items", []),
                form_label=form_label(rec["form"], rec.get("items", [])),
                filing_date=rec["file_date"],
                display_names=rec.get("display_names", []),
                backfill=run.backfill if backfill is None else backfill,
                supersedes=supersedes, filing_meta=rec)
    ticker, source, mstatus = map_cik(run, rec["cik"], filing_date)
    base.update(ticker=ticker, mapping_source=source, mapping_status=mstatus)

    def logged_only(status, **extra):
        reason = extra.get("pending_reason")
        still_pending = status == "pending" and reason == prev_pending_reason
        print(f"  {ticker or '-':6s} {base['form_label']:14s} {status} "
              f"{reason or ''}{' (unchanged, no row)' if still_pending else ''}")
        if still_pending:
            return None
        return run.add(run.base_row("event", status=status, day0=None,
                                    gate=None, **extra, **base))

    if mstatus != "mapped":
        return logged_only(mstatus)
    series, yhash = run.series(ticker)
    if series is None:
        return logged_only("pending", pending_reason="yahoo_transient")
    if series == NO_DATA:
        return logged_only("no_price_data", price_source="yahoo")
    day0, dstatus = R.resolve_day0(rec["file_date"], run.calendar, series)
    if dstatus == "pending":
        return logged_only("pending", pending_reason="day0_not_yet_traded")
    if dstatus == "expired":
        return logged_only("no_day0_within_5_sessions", price_source="yahoo")

    close0 = series[day0]["close"]
    med_dv, n_days = R.median_dollar_volume(day0, run.calendar, series)
    payload, chash = run.cboe(ticker)
    cboe_status = run.cboe_status(payload)
    puts = R.put_chain(payload) if cboe_status == "ok" else []
    gate = R.evaluate_gate(R.parse_iso(day0), close0, med_dv, puts, cboe_status)
    gate["lookback_sessions"] = n_days
    cboe_ts = payload.get("timestamp") if isinstance(payload, dict) else None
    row = run.add(run.base_row(
        "event", status="gate_pass" if gate["passed"] else "gate_fail",
        day0=day0, gate=gate, price_source="yahoo",
        raw_sha256={"yahoo": yhash, "cboe": chash}, cboe_timestamp=cboe_ts,
        cboe_quote_date_matches_day0=str(cboe_ts or "")[:10] == day0,
        **base))
    label = "PASS" if gate["passed"] else "fail " + ",".join(gate["reasons"])
    print(f"  {ticker:6s} {base['form_label']:14s} day0={day0} "
          f"close0={close0:.2f} mdv={_money(med_dv)} {label}")
    if gate["passed"]:
        write_entry(run, row, series, puts, payload, chash)
    return row


def _money(x):
    return "none" if x is None else f"${x / 1e6:.2f}M"


def write_entry(run, event_row, series, puts, payload, chash):
    """PREREG step 4 entry record for a gate-passing event."""
    day0 = event_row["day0"]
    close0 = series[day0]["close"]
    iwm0 = run.iwm[day0]["close"]
    put, reason = R.select_entry_put(puts, R.parse_iso(day0), close0)
    put_fields = None
    if put is not None:
        put_fields = {**put, "expiry": R.iso(put["expiry"]),
                      "trading_days_to_expiry": R.trading_days_ahead(
                          R.parse_iso(day0), put["expiry"])}
    entry = run.base_row(
        "entry", event_id=event_row["event_id"], ticker=event_row["ticker"],
        day0=day0, close0=close0, iwm_close0=iwm0,
        short_close0={"notional": R.STOCK_NOTIONAL,
                      "shares": R.STOCK_NOTIONAL / close0},
        put=put_fields, put_status=reason,
        put_unavailable_at_entry=(reason != "ok"),
        put_entry_cost=(R.put_entry_cost(put["ask"]) if reason == "ok" else None),
        commission_per_side=R.COMMISSION_PER_SIDE,
        cboe_timestamp=(payload or {}).get("timestamp"),
        cboe_quote_date_matches_day0=str((payload or {}).get("timestamp", ""))[:10] == day0,
        raw_sha256={"cboe": chash}, backfill=event_row["backfill"],
        tier_5m=event_row["gate"]["tier_5m"], tier_20m=event_row["gate"]["tier_20m"])
    run.add(entry)
    snapshot = {
        "event_id": event_row["event_id"], "ticker": event_row["ticker"],
        "day0": day0, "run_ts": run.run_ts, "prereg_commit": R.PREREG_COMMIT,
        "cboe_timestamp": (payload or {}).get("timestamp"),
        "cboe_sha256": chash, "underlying": {
            k: v for k, v in (payload.get("data") or {}).items() if k != "options"},
        "selected_put": put_fields,
        "puts_in_gate_window": [
            {**p, "expiry": R.iso(p["expiry"])}
            for p in R.gate_put_window(puts, R.parse_iso(day0))],
    }
    os.makedirs(QUOTES_DIR, exist_ok=True)
    with open(os.path.join(QUOTES_DIR, safe_name(event_row["event_id"]) + ".json"),
              "w") as fh:
        json.dump(snapshot, fh, indent=1, sort_keys=True, default=str)
    print(f"    ENTRY {event_row['ticker']} close0={close0:.2f} iwm0={iwm0:.2f} "
          f"put={put_fields['occ'] if put_fields else None} status={reason}")


def safe_name(event_id):
    return event_id.replace(":", "_").replace("/", "_")


def step_events(run):
    """New filings for the run's filing date plus previously pending events."""
    load_live_map(run)
    latest = run.latest_event_rows()
    pending = [(eid, r) for eid, r in latest.items() if r["status"] == "pending"]
    for eid, row in pending:
        try:
            process_event(run, row["filing_meta"], supersedes=row["row_id"],
                          prev_pending_reason=row.get("pending_reason"),
                          backfill=row.get("backfill"))
        except DeadlineExceeded:
            raise
        except Exception as exc:  # noqa: BLE001
            run.error("event_pending", exc, event_id=eid)
    filings = fetch_filings(run)
    print(f"  EFTS: {len(filings)} distress filings dated {run.filing_date}")
    seen = set(latest)
    for rec in filings:
        eid = f"{rec['adsh']}:{rec['cik']}"
        if eid in seen:
            continue
        seen.add(eid)
        try:
            process_event(run, rec)
        except DeadlineExceeded:
            raise
        except Exception as exc:  # noqa: BLE001
            run.error("event", exc, event_id=eid)


# ------------------------------------------------- step 4b: open[+1] legs

def step_open1_legs(run):
    for entry in run.rows_of("entry"):
        eid = entry["event_id"]
        if run.has_row("entry_open1", eid) or run.has_row("exit", eid):
            continue
        series, _ = run.series(entry["ticker"])
        if series in (None, NO_DATA):
            continue
        later = sorted(d for d in series if d > entry["day0"]
                       and series[d].get("open"))
        if not later:
            continue
        open1 = series[later[0]]["open"]
        next_session = R.trading_dates_after(run.calendar, entry["day0"], 1)
        run.add(run.base_row(
            "entry_open1", event_id=eid, ticker=entry["ticker"],
            day0=entry["day0"], date=later[0], open1=open1,
            is_next_session=bool(next_session and later[0] == next_session[0]),
            short_open1={"notional": R.STOCK_NOTIONAL,
                         "shares": R.STOCK_NOTIONAL / open1},
            price_source="yahoo"))
        print(f"  open[+1] {entry['ticker']} {later[0]} open={open1:.2f}")


# ------------------------------------------------------------ step 5: marks

def open_rows(run):
    """Event rows with a day 0 and no exit row, joined with their entry."""
    entries = {r["event_id"]: r for r in run.rows_of("entry")}
    exits = {r["event_id"] for r in run.rows_of("exit")}
    out = []
    for eid, ev in run.latest_event_rows().items():
        if ev.get("day0") and eid not in exits:
            out.append((ev, entries.get(eid)))
    return out


def last_put_bid(history, event_id):
    """Most recent non-null put bid for an event from marks history."""
    for snap in reversed(history):
        for m in snap["rows"]:
            if m["event_id"] == event_id and m.get("put_bid") is not None:
                return m["put_bid"], m["mark_date"]
    return None, None


def history_closes(history, event_id):
    """{mark_date: close} of real (not carried) stock closes already marked.
    This is the price record that survives a delisting once Yahoo stops
    serving the symbol (PREREG step 6: last observed close carried flat)."""
    out = {}
    for snap in history:
        for m in snap["rows"]:
            if m["event_id"] == event_id and m.get("close") is not None:
                out[m["mark_date"]] = m["close"]
    return out


CBOE_MARK_ERROR = {"transient": "cboe_unavailable", "no_listed_options": "cboe_no_chain",
                   "stale": "cboe_stale"}


def mark_row(run, ev, entry, history):
    series, _ = run.series(ev["ticker"])
    have_series = series not in (None, NO_DATA)
    bar = series.get(run.mark_date) if have_series else None
    last_close = None
    if have_series:
        seen = [d for d in series if d <= run.mark_date]
        last_close = series[seen[-1]]["close"] if seen else None
    else:
        past = history_closes(history, ev["event_id"])
        last_close = past[max(past)] if past else None
    m = {"event_id": ev["event_id"], "ticker": ev["ticker"], "day0": ev["day0"],
         "mark_date": run.mark_date, "status": ev["status"],
         "trading_days_elapsed": len([d for d in run.calendar
                                      if ev["day0"] < d <= run.mark_date]),
         "close": bar["close"] if bar else None,
         "close_carried": None if bar else last_close,
         "stock_mark_error": (None if have_series else
                              "yahoo_unavailable" if series is None else "yahoo_no_data"),
         "iwm_close": run.iwm[run.mark_date]["close"],
         "put_occ": None, "put_bid": None, "put_bid_carried": None,
         "put_mark_error": None, "cboe_timestamp": None}
    put = (entry or {}).get("put") if entry and not entry.get("put_unavailable_at_entry") else None
    if put:
        m["put_occ"] = put["occ"]
        payload, _ = run.cboe(ev["ticker"])
        status = run.cboe_status(payload)
        m["cboe_timestamp"] = payload.get("timestamp") if isinstance(payload, dict) else None
        if status != "ok":
            m["put_mark_error"] = CBOE_MARK_ERROR[status]
        else:
            quote = next((p for p in R.put_chain(payload) if p["occ"] == put["occ"]), None)
            if quote is None:
                m["put_mark_error"] = "contract_missing"
            else:
                m["put_bid"] = quote["bid"]  # bid, never mid
        if m["put_mark_error"]:
            m["put_bid_carried"], m["put_bid_carried_from"] = last_put_bid(history, ev["event_id"])
    return m


def step_marks(run):
    """Every open row, gate-passing rows first: their put bids exist only in
    these snapshots (Cboe keeps no history), while a missed stock mark is
    recoverable from the Yahoo series at exit. The snapshot is written even
    when the run deadline cuts the loop short."""
    history = load_marks_history()
    todo = sorted(open_rows(run), key=lambda pair: pair[1] is None)
    rows = []
    try:
        for ev, entry in todo:
            try:
                rows.append(mark_row(run, ev, entry, history))
            except DeadlineExceeded:
                raise
            except Exception as exc:  # noqa: BLE001
                run.error("mark", exc, event_id=ev["event_id"])
    except DeadlineExceeded as exc:
        run.error("marks", exc, marked=len(rows), unmarked=len(todo) - len(rows))
    os.makedirs(MARKS_DIR, exist_ok=True)
    snap = {"run_ts": run.run_ts, "mark_date": run.mark_date,
            "prereg_commit": R.PREREG_COMMIT, "rows": rows}
    with open(os.path.join(MARKS_DIR, f"{run.run_date.isoformat()}.json"), "w") as fh:
        json.dump(snap, fh, indent=1, sort_keys=True)
    errors = sum(1 for m in rows if m.get("put_mark_error"))
    print(f"  marks: {len(rows)} of {len(todo)} open rows as of {run.mark_date}, "
          f"{errors} put mark errors")
    return snap


# ------------------------------------------------------------ step 6: exits

def exit_closes(run, ev, history):
    """({date: close}, source) for the exit computation. Yahoo's series when
    it still serves the symbol (split-consistent with close[+60]); otherwise
    the closes already recorded in marks/ plus the day-0 close from the
    event row (a delisted name whose prices no free source still serves)."""
    series, _ = run.series(ev["ticker"])
    if series is None:
        raise RuntimeError("yahoo transient at exit; retried next run")
    if series != NO_DATA and ev["day0"] in series:
        return {d: b["close"] for d, b in series.items()}, "yahoo"
    closes = history_closes(history, ev["event_id"])
    closes.setdefault(ev["day0"], (ev.get("gate") or {}).get("close0"))
    if closes.get(ev["day0"]) is None:
        raise RuntimeError("no day-0 close available for exit")
    return closes, "marks_history"


def exit_row(run, ev, entry, exit_date, history):
    closes, source = exit_closes(run, ev, history)
    observed = sorted(d for d in closes if ev["day0"] <= d <= exit_date)
    last_obs = observed[-1]
    close_primary = closes[last_obs]
    carried = last_obs != exit_date
    missing_tail = len([d for d in run.calendar
                        if last_obs < d <= exit_date])
    delisted = missing_tail >= R.DELIST_PROXY_MISSING_DAYS
    close_secondary = (R.imputed_delist_close(close_primary) if delisted
                       else close_primary)
    close0, iwm0 = closes[ev["day0"]], run.iwm[ev["day0"]]["close"]
    iwm_exit = run.iwm[exit_date]["close"]
    row = dict(event_id=ev["event_id"], ticker=ev["ticker"], day0=ev["day0"],
               exit_date=exit_date, last_observed_close_date=last_obs,
               close0=close0, iwm_close0=iwm0, iwm_close_exit=iwm_exit,
               price_source=source,
               close_exit_primary=close_primary, close_carried_flat=carried,
               delisted_proxy=delisted, close_exit_secondary=close_secondary,
               abnormal_primary=R.abnormal_return(close0, close_primary, iwm0, iwm_exit),
               abnormal_secondary=R.abnormal_return(close0, close_secondary, iwm0, iwm_exit),
               gate_pass=ev["status"] == "gate_pass", backfill=ev.get("backfill"),
               tier_5m=(ev.get("gate") or {}).get("tier_5m"),
               tier_20m=(ev.get("gate") or {}).get("tier_20m"))
    if entry:
        row["short_close0_pnl_primary"] = R.short_pnl(close0, close_primary)
        row["short_close0_pnl_secondary"] = R.short_pnl(close0, close_secondary)
        open1 = next((r for r in run.rows_of("entry_open1")
                      if r["event_id"] == ev["event_id"]), None)
        row["open1"] = open1["open1"] if open1 else None
        row["short_open1_pnl_primary"] = (R.short_pnl(open1["open1"], close_primary)
                                          if open1 else None)
        row["abnormal_open1_primary"] = (
            R.abnormal_return(open1["open1"], close_primary,
                              run.iwm.get(open1["date"], run.iwm[ev["day0"]])["close"],
                              iwm_exit) if open1 else None)
        row.update(put_exit(run, ev, entry, exit_date, history))
    return run.base_row("exit", **row)


def put_exit(run, ev, entry, exit_date, history):
    if entry.get("put_unavailable_at_entry"):
        return {"put_status": "unavailable_at_entry", "put_pnl": None}
    occ = entry["put"]["occ"]
    bid, source = None, None
    if exit_date == run.mark_date:
        payload, _ = run.cboe(ev["ticker"])
        if run.cboe_status(payload) == "ok":
            q = next((p for p in R.put_chain(payload) if p["occ"] == occ), None)
            if q is not None:
                bid, source = q["bid"], f"cboe_live_{run.mark_date}"
    if bid is None:
        past = [m for snap in history if snap["mark_date"] <= exit_date
                for m in snap["rows"] if m["event_id"] == ev["event_id"]
                and m.get("put_bid") is not None]
        if past:
            bid, source = past[-1]["put_bid"], f"carried_from_{past[-1]['mark_date']}"
    if bid is None:
        return {"put_status": "no_bid_ever_observed", "put_pnl": None,
                "put_exit_bid": None, "put_exit_source": None}
    pnl = R.put_exit_proceeds(bid) - entry["put_entry_cost"]
    return {"put_status": "ok", "put_occ": occ, "put_exit_bid": bid,
            "put_exit_source": source, "put_pnl": pnl}


def step_exits(run):
    history = load_marks_history()
    for ev, entry in open_rows(run):
        after = R.trading_dates_after(run.calendar, ev["day0"], R.HOLDING_TRADING_DAYS)
        if len(after) < R.HOLDING_TRADING_DAYS:
            continue
        try:
            row = run.add(exit_row(run, ev, entry, after[-1], history))
            print(f"  EXIT {ev['ticker']} {after[-1]} abn={row['abnormal_primary']:+.3f}")
        except DeadlineExceeded:
            raise
        except Exception as exc:  # noqa: BLE001
            run.error("exit", exc, event_id=ev["event_id"])


# --------------------------------------------------------------------- main

def run_step(run, name, fn):
    print(f"[{name}]", flush=True)
    try:
        return fn(run)
    except Exception as exc:  # noqa: BLE001 - every step is fail-soft
        run.error(name, exc, traceback=traceback.format_exc()[-1500:])
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--date", help="filing date to process (YYYY-MM-DD); "
                    "default: prior business day")
    ap.add_argument("--deadline", type=int, default=DEFAULT_DEADLINE_S,
                    help="seconds after which no new network calls start")
    args = ap.parse_args(argv)
    today = et_now(dt.datetime.now(dt.timezone.utc)).date()
    filing_date = (R.parse_iso(args.date) if args.date
                   else R.prior_business_day(today))
    run = Run(filing_date, args.deadline)
    print(f"forward_ledger run {run.run_ts} filing_date={filing_date} "
          f"backfill={run.backfill} prereg={R.PREREG_COMMIT[:12]}")
    if not R.is_business_day(filing_date):
        print("  filing date is not a business day; nothing to query")

    run_step(run, "calendar", step_calendar)
    if run.calendar:
        if R.is_business_day(filing_date):
            run_step(run, "events", step_events)
        run_step(run, "open1_legs", step_open1_legs)
        run_step(run, "marks", step_marks)
        run_step(run, "exits", step_exits)
    if run.new_rows:
        append_rows(run.new_rows)
    run_step(run, "report", lambda r: fl_report.write_results(
        RESULTS_MD, r.ledger, load_marks_history(), r.run_ts))
    f = run.fetcher
    print(f"done: {len(run.new_rows)} rows appended; calls={f.calls} "
          f"cache_hits={f.cache_hits} elapsed={int(f.deadline_s - f.seconds_left())}s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - never fail the cron run
        traceback.print_exc()
        try:
            append_rows([{"row_type": "error", "step": "main",
                          "run_ts": dt.datetime.now(dt.timezone.utc).isoformat(
                              timespec="seconds"),
                          "prereg_commit": R.PREREG_COMMIT,
                          "message": traceback.format_exc()[-1500:]}])
        finally:
            sys.exit(0)
