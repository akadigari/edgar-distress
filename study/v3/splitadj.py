#!/usr/bin/env python3
"""Split-awareness helpers for the v3 audit fix (pure stdlib).

Vendor closes (Yahoo v8 `close`, Nasdaq historical) are SPLIT-ADJUSTED:
a later 1:N reverse split multiplies every earlier close by N (and
divides earlier volumes by N). Consequences for the PREREG pipeline:

  (a) FLOOR: PREREG's `close[0] >= $1.00` is a tradability floor on the
      price AS IT STOOD on day 0. Evaluating it on adjusted closes lets
      post-day-0 reverse splits (which follow collapses) pull sub-$1
      names INTO the population -- a look-ahead selection bias toward the
      hypothesis. We reconstruct the NOMINAL day-0 close by dividing out
      every listed split dated after day 0 by the factor the vendor
      actually applied to the series in use (inferred from the one-day
      jump across the split date).

  (b) RETURNS: a split the vendor did NOT adjust (or mis-adjusted)
      inside [0,+60] turns the measured return into a split artifact.
      v2's >=50x step guard catches only the largest (a 1:50 split on a
      -9% day is 45.5x and passes). We flag, inside the observed window,
      any listed split whose one-day jump explains >= half of the split
      (in log terms) and any unlisted one-day step >= 4x whose volume
      signature is split-like (volume moves opposite to price by a
      comparable factor) as `series_split_artifact` (data integrity).

Split records: fresh Yahoo v8 fetch (cache/yahoo_fresh). Yahoo lists
some splits twice within days (ENVB 1:15 on 2025-01-27 and 01-29);
duplicates (same ratio within 10 calendar days) are collapsed.
"""
import bisect
import datetime as dt
import json
import math
import os

BASE = os.path.dirname(os.path.abspath(__file__))
FRESH_DIR = os.path.join(BASE, "cache", "yahoo_fresh")
UNLISTED_JUMP_MIN = 4.0      # unexplained one-day step worth examining
DUP_SPLIT_WINDOW_D = 10      # same-ratio listings this close are one split
SMALL_SPLIT_MAX = 1.5        # |ratio| below this: stock dividend, ignore
ARTIFACT_SPLIT_MIN = 2.0     # listed splits smaller than 2x cannot create
                             # a material artifact; not checked
VOL_SIGNATURE_TOL = 5.0      # volume x price within this factor of 1
CHARTER_8K_BEFORE_D = 15     # 8-K Item 5.03/3.03 window around a step
CHARTER_8K_AFTER_D = 3
DISCOVERED_MIN_RHO = 1.5     # cross-vendor ratio step worth treating as a split
DISCOVERED_MIN_PERSIST = 3   # ...if it holds for at least this many dates
RATIO_TOL = 1.3              # tolerance when comparing ratio levels
_splits_memo = {}
_fresh_memo = {}


def cache_name(symbol):
    return symbol.replace("/", "_").replace(".", "_") + ".json"


def _load_fresh(symbol):
    if symbol in _fresh_memo:
        return _fresh_memo[symbol]
    path = os.path.join(FRESH_DIR, cache_name(symbol))
    out = None
    if os.path.exists(path):
        with open(path) as fh:
            c = json.load(fh)
        try:
            out = c["payload"]["chart"]["result"][0]
        except (KeyError, TypeError, IndexError):
            out = None
    _fresh_memo[symbol] = out
    return out


def fresh_available(symbol):
    return _load_fresh(symbol) is not None


def fresh_meta(symbol):
    r = _load_fresh(symbol)
    return (r or {}).get("meta") or {}


def fresh_series(symbol):
    """{date_iso: (close, volume)} from the fresh payload."""
    r = _load_fresh(symbol)
    if not r:
        return None
    try:
        stamps = r["timestamp"]
        q = r["indicators"]["quote"][0]
    except (KeyError, TypeError, IndexError):
        return None
    out = {}
    for ts, c, v in zip(stamps, q["close"], q["volume"]):
        if c is None:
            continue
        d = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
        out[d] = (float(c), float(v) if v else None)
    return out


def splits(symbol):
    """Sorted, de-duplicated [(date_iso, rho)], rho = denominator /
    numerator (1:50 reverse split -> 50.0; 2:1 forward split -> 0.5)."""
    if symbol in _splits_memo:
        return _splits_memo[symbol]
    raw = []
    r = _load_fresh(symbol)
    ev = ((r or {}).get("events") or {}).get("splits") or {}
    for rec in ev.values():
        try:
            num, den = float(rec["numerator"]), float(rec["denominator"])
            if num <= 0 or den <= 0 or num == den:
                continue
            d = dt.datetime.fromtimestamp(int(rec["date"]),
                                          dt.timezone.utc).date()
            raw.append((d, den / num))
        except (KeyError, TypeError, ValueError):
            continue
    raw.sort()
    out = []
    for d, rho in raw:
        if out and abs(out[-1][1] - rho) < 1e-9 and \
                (d - out[-1][0]).days <= DUP_SPLIT_WINDOW_D:
            continue  # Yahoo duplicate listing
        out.append((d, rho))
    out = [(d.isoformat(), rho) for d, rho in out]
    _splits_memo[symbol] = out
    return out


_disc_memo = {}


def discovered_splits(symbol, series):
    """Vendor-adjustment boundaries ABSENT from Yahoo's split list.

    Yahoo's list is incomplete (COSM's 1:25 of 2022-12-16, IDAI's 1:15 of
    2025-01-06, CHGA's 1:20 of 2026-09-01 are missing) while Nasdaq's
    history is adjusted for them. The ratio R(t) = used_close / fresh_
    yahoo_close over common traded dates is piecewise constant and steps
    permanently at such a split (25 -> 1 for COSM). We return those
    steps as (date, rho = R_before / R_after). Steps that revert (Yahoo's
    Jul-Aug 2026 day-by-day adjustment flapping around recent splits),
    steps within 15cd of a listed split (Yahoo's own mis-adjustment
    glitches cluster there), steps under 1.5x, and steps with fewer than
    3 subsequent common dates are ignored."""
    if symbol in _disc_memo:
        return _disc_memo[symbol]
    out = []
    fresh = fresh_series(symbol)
    if fresh:
        common = sorted(d for d, v in series.items()
                        if v[1] and v[0] and d in fresh and fresh[d][1]
                        and fresh[d][0])
        ratios = [series[d][0] / fresh[d][0] for d in common]
        listed = splits(symbol)
        for i in range(1, len(ratios)):
            old, new = ratios[i - 1], ratios[i]
            if abs(math.log(new / old)) < math.log(DISCOVERED_MIN_RHO):
                continue
            tail = ratios[i:]
            if len(tail) < DISCOVERED_MIN_PERSIST:
                continue
            if any(abs(math.log(r / new)) > math.log(RATIO_TOL)
                   for r in tail[:DISCOVERED_MIN_PERSIST]):
                continue  # not sustained
            if any(abs(math.log(r / old)) <= math.log(RATIO_TOL) for r in tail):
                continue  # reverts to the old level later: vendor flapping
            d = dt.date.fromisoformat(common[i])
            if any(abs((d - dt.date.fromisoformat(sd)).days) <= 15
                   for sd, _ in listed):
                continue
            out.append((common[i], old / new))
    _disc_memo[symbol] = out
    return out


def all_splits(symbol, series):
    """Yahoo-listed splits plus cross-vendor discovered ones, sorted."""
    return sorted(splits(symbol) + discovered_splits(symbol, series))


def observed_jump(series, dates, split_date):
    """(jump, date_on_or_after): close on/after the split date over the
    last close before it, within traded dates `dates`."""
    i = bisect.bisect_left(dates, split_date)
    if i <= 0 or i >= len(dates):
        return None, None
    pa, pb = series[dates[i - 1]][0], series[dates[i]][0]
    if not pa or not pb:
        return None, None
    return pb / pa, dates[i]


def applied_factor(series, dates, split_date, rho):
    """Factor the vendor applied to closes BEFORE `split_date` in this
    series, inferred from the observed one-day jump J vs the split rho:
        frac = log J / log rho
        |frac| <  0.5 : adjusted (J ~ 1)            -> rho
        0.5..1.5      : unadjusted (J ~ rho)        -> 1
        otherwise     : mis-adjusted (over/reverse) -> rho / J
    Returns (factor, how). Small splits (rho < 3) cannot be separated
    from a genuine move; they are treated as adjusted unless J ~ rho."""
    jump, _ = observed_jump(series, dates, split_date)
    if jump is None or jump <= 0:
        return rho, "assumed_adjusted"
    ls = math.log(rho)
    if abs(ls) < math.log(SMALL_SPLIT_MAX):
        # stock dividends / tiny ratios: immaterial for a $1 floor and
        # indistinguishable from a normal day's move
        return rho, "small_assumed_adjusted"
    frac = math.log(jump) / ls
    if -0.5 <= frac < 0.5:
        return rho, "adjusted"
    if 0.5 <= frac <= 1.5:
        return 1.0, "unadjusted"
    return rho / jump, "misadjusted"


def nominal_close(symbol, series, dates, day0):
    """(nominal_close0, adjusted_close0, detail) at `day0` in `series`.
    Divides out every listed split dated AFTER day0 by the factor the
    vendor applied to this series. `ambiguous` in detail marks splits
    whose jump pattern was not clean (mis-adjusted)."""
    adj = series[day0][0]
    factor = 1.0
    detail = []
    listed = set(splits(symbol))
    for sd, rho in all_splits(symbol, series):
        if sd <= day0:
            continue
        f, how = applied_factor(series, dates, sd, rho)
        factor *= f
        detail.append({"split_date": sd, "rho": rho, "applied": f,
                       "how": how,
                       "source": "listed" if (sd, rho) in listed
                       else "cross_vendor"})
    nominal = adj / factor if factor else adj
    return nominal, adj, detail


def volume_signature(series, dates, on_date, k=5):
    """Ratio of volume on `on_date` to the median volume of the prior k
    traded days (None if unavailable)."""
    i = bisect.bisect_left(dates, on_date)
    if i <= 0 or i >= len(dates) or dates[i] != on_date:
        return None
    prior = [series[d][1] for d in dates[max(0, i - k):i] if series[d][1]]
    v = series[on_date][1]
    if not prior or not v:
        return None
    prior.sort()
    med = prior[len(prior) // 2]
    return v / med if med else None


def window_split_artifact(symbol, series, obs_dates, charter_8k_near=None):
    """Split artifact inside the observed window `obs_dates` (sorted
    traded dates of [0,+60]) or None.
      - a listed split (>= 2x) whose one-day jump explains >= half the
        split in log terms (vendor left it unadjusted / mis-adjusted), or
      - an unlisted one-day step >= 4x that (i) carries a split volume
        signature -- volume vs the prior 5-day median moved opposite to
        price by a comparable factor (adjusted volume falls when adjusted
        price rises), within VOL_SIGNATURE_TOL -- AND (ii) when a
        `charter_8k_near(date_iso) -> bool` lookup is supplied, has an
        8-K Item 5.03/3.03 (charter amendment, how reverse splits are
        reported) filed within [-15d, +3d] of the step.
    Steps with volume surges (offerings, bankruptcies, squeezes) are
    market events and are kept. Validated on the unaudited population:
    TTOO 2022-10-13 (45.5x, volume x0.09, 8-K 3.03/5.03 the day before)
    is flagged; HCTI (424B4 offering), AUVI (Item 1.03 bankruptcy), SUNE
    (424B5 offering), WOLF (Ch.11 emergence), DRCT (squeeze) are kept."""
    if len(obs_dates) < 2:
        return None
    lo, hi = obs_dates[0], obs_dates[-1]
    listed_on = set()
    for sd, rho in all_splits(symbol, series):
        if not (lo < sd <= hi):
            continue
        if abs(math.log(rho)) < math.log(ARTIFACT_SPLIT_MIN):
            continue
        jump, on = observed_jump(series, obs_dates, sd)
        if jump is None or jump <= 0:
            continue
        listed_on.add(on)
        frac = math.log(jump) / math.log(rho)
        if frac >= 0.5 or frac <= -0.5:
            return {"kind": "listed_split_unadjusted", "split_date": sd,
                    "rho": rho, "jump": jump, "on": on}
    for a, b in zip(obs_dates, obs_dates[1:]):
        pa, pb = series[a][0], series[b][0]
        if not pa or not pb:
            continue
        j = pb / pa
        if 1 / UNLISTED_JUMP_MIN < j < UNLISTED_JUMP_MIN:
            continue
        if b in listed_on:
            continue
        vs = volume_signature(series, obs_dates, b)
        split_like = (vs is not None
                      and abs(math.log(vs * j)) < math.log(VOL_SIGNATURE_TOL))
        if not split_like:
            continue
        charter = charter_8k_near(b) if charter_8k_near else None
        if charter_8k_near is not None and not charter:
            continue
        return {"kind": "unlisted_split_like_step", "on": b, "jump": j,
                "vol_vs_med5": vs, "charter_8k": charter}
    return None
