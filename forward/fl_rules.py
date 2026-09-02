#!/usr/bin/env python3
"""Pre-registered rules for the forward ledger, as pure functions.

Every constant here is copied from the "Fixed constants" table in
PREREG.md. Nothing in this file talks to the network, so all of it is unit
testable (see test_fl_rules.py). Changing a value here after the first
event row exists voids the ledger (PREREG kill criterion e).
"""

import datetime as dt
import re
import statistics

PREREG_COMMIT = "6921ef308f3adae084d67d9cd803e75f73610d11"

FORMS_NT = ("NT 10-K", "NT 10-Q")
FORMS_8K = ("8-K", "8-K/A")
DISTRESS_ITEMS = ("4.02", "1.03")

DOLLAR_VOL_LOOKBACK_DAYS = 30
TIER_5M = 5_000_000.0
TIER_20M = 20_000_000.0
MIN_DAY0_CLOSE = 3.0
GATE_PUT_DTE_MIN = 45
GATE_PUT_DTE_MAX = 120
ENTRY_PUT_MIN_TRADING_DAYS = 60
COMMISSION_PER_SIDE = 0.65
CONTRACT_MULTIPLIER = 100
STOCK_NOTIONAL = 1000.0
BENCHMARK = "IWM"
HOLDING_TRADING_DAYS = 60
DELIST_IMPUTED_RETURN = -0.55
TARGET_N = 40
HARD_STOP = dt.date(2027, 3, 2)
MIN_MONTHLY_FLOW = 6
MAX_DAY0_LAG_TRADING_DAYS = 5
DELIST_PROXY_MISSING_DAYS = 5  # no stock bar for this many sessions = delisted
# A Cboe delayed-quotes snapshot whose timestamp is older than this many
# calendar days before the mark date is a frozen snapshot (Cboe's CDN keeps
# serving the last state of a root whose options were delisted; BTAI on
# 2026-09-02 came back stamped 2026-01-20). Stale = no usable quote.
CBOE_MAX_STALE_DAYS = 5

# NYSE full-day closures. The trading calendar is weekdays minus this set
# (infra fix 2026-09-02: Yahoo served a null IWM bar for 2026-08-28, a real
# session, so the calendar can no longer be read off the IWM series).
NYSE_HOLIDAYS = {
    dt.date(2025, 1, 1), dt.date(2025, 1, 9), dt.date(2025, 1, 20),
    dt.date(2025, 2, 17), dt.date(2025, 4, 18), dt.date(2025, 5, 26),
    dt.date(2025, 6, 19), dt.date(2025, 7, 4), dt.date(2025, 9, 1),
    dt.date(2025, 11, 27), dt.date(2025, 12, 25),
    dt.date(2026, 1, 1), dt.date(2026, 1, 19), dt.date(2026, 2, 16),
    dt.date(2026, 4, 3), dt.date(2026, 5, 25), dt.date(2026, 6, 19),
    dt.date(2026, 7, 3), dt.date(2026, 9, 7), dt.date(2026, 11, 26),
    dt.date(2026, 12, 25),
    dt.date(2027, 1, 1), dt.date(2027, 1, 18), dt.date(2027, 2, 15),
    dt.date(2027, 3, 26), dt.date(2027, 5, 31), dt.date(2027, 6, 18),
    dt.date(2027, 7, 5), dt.date(2027, 9, 6), dt.date(2027, 11, 25),
    dt.date(2027, 12, 24),
}

OCC_RE = re.compile(r"^(?P<root>[A-Z][A-Z0-9.]*?)(?P<ymd>\d{6})(?P<cp>[CP])"
                    r"(?P<strike>\d{8})$")


# ------------------------------------------------------------- calendar

def iso(d):
    return d.isoformat() if isinstance(d, dt.date) else d


def parse_iso(s):
    return dt.date.fromisoformat(s)


def is_business_day(d):
    return d.weekday() < 5


def prior_business_day(d):
    cur = d - dt.timedelta(days=1)
    while not is_business_day(cur):
        cur -= dt.timedelta(days=1)
    return cur


def is_trading_day_forward(d):
    return is_business_day(d) and d not in NYSE_HOLIDAYS


def trading_days_ahead(start, target):
    """Count forward trading days strictly after start up to target."""
    n, cur = 0, start
    while cur < target:
        cur += dt.timedelta(days=1)
        if is_trading_day_forward(cur):
            n += 1
    return n


def rule_trading_days(start, end):
    """ISO dates of scheduled NYSE sessions in [start, end], inclusive."""
    out, cur = [], start
    while cur <= end:
        if is_trading_day_forward(cur):
            out.append(cur.isoformat())
        cur += dt.timedelta(days=1)
    return out


def trading_dates_after(calendar_dates, day0, count):
    """The `count` trading dates after day0 (from the run calendar)."""
    later = [d for d in calendar_dates if d > day0]
    return later[:count]


# ---------------------------------------------------------------- day 0

def resolve_day0(filing_date, calendar_dates, stock_series):
    """First trading day on or after the filing date where the stock traded.

    Returns (day0_iso, status) with status one of resolved | pending |
    expired. `pending` means fewer than MAX_DAY0_LAG_TRADING_DAYS calendar
    sessions have elapsed and the stock has not printed yet.
    """
    candidates = [d for d in calendar_dates if d >= filing_date]
    for k, d in enumerate(candidates):
        bar = stock_series.get(d)
        if bar and bar.get("close") and (bar.get("volume") or 0) > 0:
            return d, "resolved"
        if k + 1 >= MAX_DAY0_LAG_TRADING_DAYS:
            return None, "expired"
    return None, "pending"


# ----------------------------------------------------------------- gate

def median_dollar_volume(day0, calendar_dates, stock_series):
    """Median close x volume over the 30 trading days before day 0.

    Sessions where the stock has no bar count as zero dollar volume, so a
    thin name is measured against the exchange calendar, not its own.
    """
    prior = [d for d in calendar_dates if d < day0][-DOLLAR_VOL_LOOKBACK_DAYS:]
    if not prior:
        return None, 0
    vals = []
    for d in prior:
        bar = stock_series.get(d)
        vals.append((bar["close"] * (bar.get("volume") or 0.0)) if bar else 0.0)
    return statistics.median(vals), len(prior)


def parse_occ(symbol):
    m = OCC_RE.match(symbol or "")
    if not m:
        return None
    ymd = m.group("ymd")
    try:
        expiry = dt.date(2000 + int(ymd[:2]), int(ymd[2:4]), int(ymd[4:6]))
    except ValueError:
        return None
    return {"root": m.group("root"), "expiry": expiry,
            "cp": m.group("cp"), "strike": int(m.group("strike")) / 1000.0}


def put_chain(cboe_payload):
    """Puts from a Cboe delayed-quotes payload as plain dicts."""
    options = ((cboe_payload or {}).get("data") or {}).get("options") or []
    puts = []
    for opt in options:
        meta = parse_occ(opt.get("option"))
        if not meta or meta["cp"] != "P":
            continue
        puts.append({
            "occ": opt["option"], "expiry": meta["expiry"],
            "strike": meta["strike"],
            "bid": float(opt.get("bid") or 0.0),
            "ask": float(opt.get("ask") or 0.0),
            "iv": opt.get("iv"), "open_interest": opt.get("open_interest"),
        })
    return puts


def cboe_is_stale(timestamp, mark_date):
    """True when a Cboe payload's timestamp is a frozen snapshot (see
    CBOE_MAX_STALE_DAYS) or unparseable, relative to the ISO mark date."""
    try:
        ts_date = parse_iso(str(timestamp)[:10])
    except (TypeError, ValueError):
        return True
    return (parse_iso(mark_date) - ts_date).days > CBOE_MAX_STALE_DAYS


def gate_put_window(puts, day0):
    """Puts with 45..120 calendar DTE from day 0 and bid > 0."""
    return [p for p in puts
            if GATE_PUT_DTE_MIN <= (p["expiry"] - day0).days <= GATE_PUT_DTE_MAX
            and p["bid"] > 0]


def evaluate_gate(day0, close0, med_dv, puts, cboe_status):
    """Apply PREREG step 3. Returns a dict with passed, reasons, tiers."""
    reasons = []
    if med_dv is None or med_dv < TIER_5M:
        reasons.append(f"dollar_volume_below_5m({_fmt(med_dv)})")
    if close0 is None or close0 < MIN_DAY0_CLOSE:
        reasons.append(f"close0_below_3({_fmt(close0)})")
    if cboe_status != "ok":
        reasons.append(f"cboe_{cboe_status}")
        window = []
    else:
        window = gate_put_window(puts, day0)
        if not window:
            reasons.append("no_put_45_120dte_with_bid")
    return {
        "passed": not reasons,
        "reasons": reasons,
        "median_dollar_volume_30d": med_dv,
        "close0": close0,
        "puts_in_gate_window": len(window),
        "tier_5m": bool(med_dv is not None and med_dv >= TIER_5M),
        "tier_20m": bool(med_dv is not None and med_dv >= TIER_20M),
    }


def _fmt(x):
    return "none" if x is None else f"{x:.2f}"


# ---------------------------------------------------------------- entry

def select_entry_put(puts, day0, close0):
    """PREREG step 4: highest strike <= close0 at the nearest expiry that is
    >= 60 trading days out. Returns (put | None, reason)."""
    expiries = sorted({p["expiry"] for p in puts
                       if trading_days_ahead(day0, p["expiry"])
                       >= ENTRY_PUT_MIN_TRADING_DAYS})
    if not expiries:
        return None, "no_expiry_ge_60_trading_days"
    target = expiries[0]
    candidates = [p for p in puts if p["expiry"] == target
                  and p["strike"] <= close0]
    if not candidates:
        return None, f"no_strike_le_close0_at_{target.isoformat()}"
    chosen = max(candidates, key=lambda p: p["strike"])
    if chosen["bid"] <= 0:
        return chosen, "selected_put_bid_zero"
    if chosen["ask"] <= 0:
        return chosen, "selected_put_ask_zero"
    return chosen, "ok"


def put_entry_cost(ask):
    return ask * CONTRACT_MULTIPLIER + COMMISSION_PER_SIDE


def put_exit_proceeds(bid):
    return bid * CONTRACT_MULTIPLIER - COMMISSION_PER_SIDE


def short_pnl(entry_px, exit_px):
    """P&L of a $1,000 short opened at entry_px and covered at exit_px."""
    return -STOCK_NOTIONAL * (exit_px / entry_px - 1.0)


def abnormal_return(close0, close_exit, iwm0, iwm_exit):
    return (close_exit / close0 - 1.0) - (iwm_exit / iwm0 - 1.0)


def imputed_delist_close(last_close):
    return last_close * (1.0 + DELIST_IMPUTED_RETURN)
