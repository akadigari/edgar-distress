#!/usr/bin/env python3
"""Point-in-time CIK -> ticker lookup over data/mapping.json.gz.

The map was built from 31 Wayback Machine captures of
https://www.sec.gov/files/company_tickers.json (2018-11-06 to 2026-07-16,
roughly quarterly) plus the live file on 2026-09-01. Each (cik, ticker) link
records the first and last capture in which it appeared. A lookup for a date
returns the link whose capture window contains the date, allowing a tolerance
of 180 days on either side. The rule and the tie-break are the same ones
study/v2/map_events.py used, so results here reproduce the study's mapping
decisions exactly (test_pit_map.py checks every wayback-mapped event in
events.csv.gz).

Identity conflicts: identity_conflicts.json lists (cik, ticker) pairs where
the symbol had been recycled by 2026-09-01, so a price feed keyed on the
symbol would serve another company's prices. A Match for one of those pairs
carries is_identity_conflict=True. The pair is flagged, not suppressed: the
mapping itself is correct for its dates, it is the symbol-keyed price lookup
that goes wrong.

Usage:
    from pit_map import lookup
    match = lookup("1000045", "2020-06-30")
    if match is not None:
        print(match.ticker, match.is_identity_conflict)

    python3 pit_map.py 1000045 2020-06-30

Pure standard library. No network access.
"""

from __future__ import annotations

import datetime as dt
import functools
import gzip
import json
import os
import sys
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
MAPPING_PATH = os.path.join(HERE, "mapping.json.gz")
CONFLICTS_PATH = os.path.join(HERE, "identity_conflicts.json")
DEFAULT_TOLERANCE_DAYS = 180


@dataclass(frozen=True)
class Match:
    """One valid (cik, ticker) link for a date."""

    cik: str
    ticker: str
    first_seen: dt.date
    last_seen: dt.date
    days_outside_window: int
    is_identity_conflict: bool

    @property
    def is_inside_window(self) -> bool:
        """True when the date falls inside [first_seen, last_seen] with no tolerance."""
        return self.days_outside_window == 0


def normalize_cik(cik: str | int) -> str:
    """CIKs are stored without leading zeros; accept ints, '0001000045', '1000045'."""
    text = str(cik).strip()
    if not text.isdigit():
        raise ValueError(f"cik must be digits, got {cik!r}")
    return str(int(text))


def to_date(value: str | dt.date | dt.datetime) -> dt.date:
    """Accept date, datetime, 'YYYY-MM-DD', or 'YYYYMMDD'."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip()
    if len(text) == 8 and text.isdigit():
        return dt.date(int(text[:4]), int(text[4:6]), int(text[6:]))
    return dt.date.fromisoformat(text)


@functools.lru_cache(maxsize=None)
def load_mapping(path: str = MAPPING_PATH) -> dict[str, tuple[dict, ...]]:
    """cik -> tuple of {ticker, first_seen, last_seen} links (stamps as YYYYMMDD)."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        raw = json.load(fh)
    return {normalize_cik(cik): tuple(links) for cik, links in raw.items()}


@functools.lru_cache(maxsize=None)
def load_conflicts(path: str = CONFLICTS_PATH) -> frozenset[tuple[str, str]]:
    """Set of (cik, ticker) pairs flagged as recycled symbols."""
    if not os.path.exists(path):
        return frozenset()
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    return frozenset((normalize_cik(p["cik"]), p["ticker"]) for p in doc["pairs"])


def _rank_key(match: Match) -> tuple[int, int, int, str]:
    # Same tie-break as study/v2/map_events.py: inside-window links first,
    # then fewest days outside, then shortest ticker (primary share class
    # proxy), then alphabetical. Deterministic.
    return (
        0 if match.days_outside_window == 0 else 1,
        match.days_outside_window,
        len(match.ticker),
        match.ticker,
    )


def candidates(
    cik: str | int,
    as_of_date: str | dt.date | dt.datetime,
    tolerance_days: int = DEFAULT_TOLERANCE_DAYS,
    mapping_path: str = MAPPING_PATH,
    conflicts_path: str = CONFLICTS_PATH,
) -> tuple[Match, ...]:
    """Every link valid for the CIK on the date, best first. Empty if none."""
    if tolerance_days < 0:
        raise ValueError("tolerance_days must be >= 0")
    key = normalize_cik(cik)
    day = to_date(as_of_date)
    tolerance = dt.timedelta(days=tolerance_days)
    conflicts = load_conflicts(conflicts_path)
    found = []
    for link in load_mapping(mapping_path).get(key, ()):
        first, last = to_date(link["first_seen"]), to_date(link["last_seen"])
        if not (first - tolerance <= day <= last + tolerance):
            continue
        days_out = max((first - day).days, 0) + max((day - last).days, 0)
        found.append(Match(
            cik=key,
            ticker=link["ticker"],
            first_seen=first,
            last_seen=last,
            days_outside_window=days_out,
            is_identity_conflict=(key, link["ticker"]) in conflicts,
        ))
    return tuple(sorted(found, key=_rank_key))


def lookup(
    cik: str | int,
    as_of_date: str | dt.date | dt.datetime,
    tolerance_days: int = DEFAULT_TOLERANCE_DAYS,
    mapping_path: str = MAPPING_PATH,
    conflicts_path: str = CONFLICTS_PATH,
) -> Match | None:
    """Best ticker for a CIK as of a date, or None if the map has no valid link."""
    found = candidates(cik, as_of_date, tolerance_days, mapping_path, conflicts_path)
    return found[0] if found else None


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: pit_map.py <cik> <YYYY-MM-DD>", file=sys.stderr)
        return 2
    try:
        found = candidates(argv[1], argv[2])
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not found:
        print("no valid link")
        return 1
    for i, m in enumerate(found):
        marker = "best" if i == 0 else "alt "
        flag = "  IDENTITY-CONFLICT" if m.is_identity_conflict else ""
        print(f"{marker} {m.ticker:<8} seen {m.first_seen} .. {m.last_seen}"
              f"  days_outside={m.days_outside_window}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
