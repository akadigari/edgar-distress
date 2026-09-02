#!/usr/bin/env python3
"""results.md generator for the forward ledger. Derived file only.

Reads ledger rows and marks history, writes plain markdown. The N counter,
success metric, and kill checks read only rows that are gate_pass, at the
$5M tier, not backfilled, with elapsed +60 windows, exactly as PREREG.md
defines them. Backfilled rows (a dry run over past filing dates whose
day-0 put quote could not be observed on day 0) are reported separately.
"""

import datetime as dt
import math
import statistics
from collections import Counter, defaultdict

import fl_rules as R


def _pct(x):
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def _usd(x):
    return "n/a" if x is None else f"${x:,.2f}"


def _t(x):
    return "n/a" if x is None else f"{x:+.2f}"


def plain_t(values):
    if len(values) < 2:
        return None
    sd = statistics.stdev(values)
    return None if sd == 0 else statistics.mean(values) / (sd / math.sqrt(len(values)))


def clustered_t(values, clusters):
    """t with one cluster per ticker (Liang-Zeger with demeaned sums)."""
    if len(values) < 2:
        return None
    mean = statistics.mean(values)
    sums = defaultdict(float)
    for v, c in zip(values, clusters):
        sums[c] += v - mean
    var = sum(s * s for s in sums.values())
    return None if var == 0 else mean / (math.sqrt(var) / len(values))


def latest_events(rows):
    latest = {}
    for r in rows:
        if r["row_type"] == "event":
            latest[r["event_id"]] = r
    return latest


def metric_block(exits, entries):
    """Success-metric numbers for a set of exit rows (already filtered)."""
    if not exits:
        return ["No gate-passing event has an elapsed +60 window yet."]
    abn = [e["abnormal_primary"] for e in exits]
    tick = [e["ticker"] for e in exits]
    lines = [f"- N (elapsed, $5M tier, live rows): **{len(exits)}** of {R.TARGET_N}",
             f"- mean abnormal close[0] to close[+60], PRIMARY: {_pct(statistics.mean(abn))}"
             f" (plain t {_t(plain_t(abn))}, ticker-clustered t {_t(clustered_t(abn, tick))})",
             f"- mean abnormal, SECONDARY (-55% on delist proxy): "
             f"{_pct(statistics.mean(e['abnormal_secondary'] for e in exits))}"]
    put_rows = [e for e in exits if e.get("put_pnl") is not None]
    unavailable = [e for e in exits if e.get("put_status") == "unavailable_at_entry"]
    if put_rows:
        total = sum(e["put_pnl"] for e in put_rows)
        wins = sum(1 for e in put_rows if e["put_pnl"] > 0)
        lines.append(f"- aggregate simulated put P&L: {_usd(total)} over {len(put_rows)} "
                     f"put-priced events, {wins / len(put_rows) * 100:.0f}% positive; "
                     f"put_unavailable_at_entry: {len(unavailable)}")
    else:
        lines.append(f"- put P&L: no put-priced exits yet "
                     f"(put_unavailable_at_entry: {len(unavailable)})")
    open1 = [e["abnormal_open1_primary"] for e in exits
             if e.get("abnormal_open1_primary") is not None]
    if open1:
        gap = statistics.mean(open1) - statistics.mean(abn)
        lines.append(f"- open[+1] anchor mean abnormal {_pct(statistics.mean(open1))}, "
                     f"gap to close[0] anchor {gap * 100:+.2f} pp (limit 3 pp)")
    tier20 = [e["abnormal_primary"] for e in exits if e.get("tier_20m")]
    if tier20:
        lines.append(f"- $20M tier (reported only): N={len(tier20)}, "
                     f"mean abnormal {_pct(statistics.mean(tier20))}")
    return lines


def monthly_flow(events):
    counts = Counter(e["day0"][:7] for e in events
                     if e["status"] == "gate_pass" and not e.get("backfill"))
    if not counts:
        return ["No live gate-passing events yet."]
    lines = ["| month | gate-passing events | meets 6/month |", "|---|---|---|"]
    for month in sorted(counts):
        ok = "yes" if counts[month] >= R.MIN_MONTHLY_FLOW else "NO"
        lines.append(f"| {month} | {counts[month]} | {ok} |")
    return lines


def event_table(events):
    if not events:
        return ["(none)"]
    lines = ["| filing | form | ticker | day 0 | close0 | median $vol 30d | status | gate reasons | backfill |",
             "|---|---|---|---|---|---|---|---|---|"]
    for e in sorted(events, key=lambda r: (r["filing_date"], r["event_id"])):
        g = e.get("gate") or {}
        mdv = g.get("median_dollar_volume_30d")
        close0 = g.get("close0")
        close0_txt = "-" if close0 is None else f"{close0:.2f}"
        mdv_txt = "-" if mdv is None else f"${mdv / 1e6:.2f}M"
        lines.append(
            f"| {e['filing_date']} | {e['form_label']} | {e.get('ticker') or '-'} | "
            f"{e.get('day0') or '-'} | {close0_txt} | {mdv_txt} | {e['status']} | "
            f"{', '.join(g.get('reasons') or []) or '-'} | {'yes' if e.get('backfill') else 'no'} |")
    return lines


def entry_table(entries, marks_latest):
    if not entries:
        return ["(none)"]
    lines = ["| ticker | day 0 | close0 | IWM0 | put | ask | bid | IV | OI | put status | latest close | latest put bid | days | backfill |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in sorted(entries, key=lambda r: r["day0"]):
        p = e.get("put") or {}
        m = marks_latest.get(e["event_id"], {})
        lines.append(
            f"| {e['ticker']} | {e['day0']} | {e['close0']:.2f} | {e['iwm_close0']:.2f} | "
            f"{p.get('occ') or '-'} | {p.get('ask', '-')} | {p.get('bid', '-')} | {p.get('iv', '-')} | "
            f"{p.get('open_interest', '-')} | {e['put_status']} | "
            f"{m.get('close') if m.get('close') is not None else m.get('close_carried', '-')} | "
            f"{m.get('put_bid') if m.get('put_bid') is not None else m.get('put_bid_carried', '-')} | "
            f"{m.get('trading_days_elapsed', '-')} | {'yes' if e.get('backfill') else 'no'} |")
    return lines


def exit_table(exits):
    if not exits:
        return ["(none)"]
    lines = ["| ticker | day 0 | exit | close0 | close+60 | abnormal | short P&L | put P&L | delist proxy | gate | backfill |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in sorted(exits, key=lambda r: r["exit_date"]):
        lines.append(
            f"| {e['ticker']} | {e['day0']} | {e['exit_date']} | {e['close0']:.2f} | "
            f"{e['close_exit_primary']:.2f} | {_pct(e['abnormal_primary'])} | "
            f"{_usd(e.get('short_close0_pnl_primary'))} | {_usd(e.get('put_pnl'))} | "
            f"{'yes' if e['delisted_proxy'] else 'no'} | {'pass' if e['gate_pass'] else 'logged-only'} | "
            f"{'yes' if e.get('backfill') else 'no'} |")
    return lines


def build(rows, marks_history, run_ts):
    events = list(latest_events(rows).values())
    entries = [r for r in rows if r["row_type"] == "entry"]
    exits = [r for r in rows if r["row_type"] == "exit"]
    errors = [r for r in rows if r["row_type"] == "error"]
    latest_marks = {m["event_id"]: m for m in (marks_history[-1]["rows"]
                                                if marks_history else [])}
    live_exits = [e for e in exits if e["gate_pass"] and e.get("tier_5m")
                  and not e.get("backfill")]
    backfill_exits = [e for e in exits if e["gate_pass"] and e.get("tier_5m")
                      and e.get("backfill")]
    status_counts = Counter(e["status"] for e in events)
    reason_counts = Counter(r.split("(")[0] for e in events
                            for r in (e.get("gate") or {}).get("reasons") or [])
    mark_errors = sum(1 for m in latest_marks.values() if m.get("put_mark_error"))

    out = [
        "# EDGAR distress forward ledger, results",
        "",
        f"Regenerated {run_ts} by forward_ledger.py from ledger.jsonl and marks/. "
        f"Pre-registration: PREREG.md at commit `{R.PREREG_COMMIT}`. "
        "Simulated bookkeeping on public delayed quotes; nothing here is advice.",
        "",
        "## Status",
        "",
        f"- events logged: {len(events)} ({', '.join(f'{k}: {v}' for k, v in sorted(status_counts.items())) or 'none'})",
        f"- gate-passing entries: {len(entries)} "
        f"(live {sum(1 for e in entries if not e.get('backfill'))}, "
        f"backfill {sum(1 for e in entries if e.get('backfill'))})",
        f"- exits written: {len(exits)}; latest mark date: "
        f"{marks_history[-1]['mark_date'] if marks_history else 'none'}; "
        f"open rows marked: {len(latest_marks)}; put mark errors at latest mark: {mark_errors}",
        f"- error rows: {len(errors)}",
        f"- entries whose day-0 put quote was observed after day 0 (Cboe keeps no "
        f"history; the job runs the evening after the filing date): "
        f"{sum(1 for e in entries if not e.get('cboe_quote_date_matches_day0'))} of {len(entries)}",
        f"- hard stop: {R.HARD_STOP.isoformat()} "
        f"({(R.HARD_STOP - dt.date.fromisoformat(run_ts[:10])).days} days away)",
        "",
        "## Success metric ($5M tier, live rows only)",
        "",
        *metric_block(live_exits, entries),
        "",
        "## Kill criterion (c): gate-passing flow per month",
        "",
        *monthly_flow(events),
        "",
        "## Gate failure reasons (all events)",
        "",
        *([f"- {k}: {v}" for k, v in reason_counts.most_common()] or ["(none yet)"]),
        "",
        "## Entries (gate-passing)",
        "",
        *entry_table(entries, latest_marks),
        "",
        "## Exits",
        "",
        *exit_table(exits),
        "",
    ]
    if backfill_exits:
        out += ["## Backfilled exits (reported, never counted)", "",
                *metric_block(backfill_exits, entries), ""]
    out += ["## All events", "", *event_table(events), ""]
    if errors:
        out += ["## Recent errors", ""]
        out += [f"- {e['run_ts']} [{e['step']}] {e.get('event_id', '')} {e['message'][:200]}"
                for e in errors[-15:]]
        out.append("")
    return "\n".join(out)


def write_results(path, rows, marks_history, run_ts):
    text = build(rows, marks_history, run_ts)
    with open(path, "w") as fh:
        fh.write(text)
    print(f"  wrote {path}")
