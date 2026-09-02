#!/usr/bin/env python3
"""Tests for pit_map.py. Run: python3 -m unittest data/test_pit_map.py

The last test replays every wayback-mapped row of events.csv.gz through
lookup() and requires the same ticker the study assigned. It is the proof
that this module reproduces study/v2/map_events.py.
"""

import csv
import gzip
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pit_map  # noqa: E402

EVENTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "events.csv.gz")


class LookupTests(unittest.TestCase):
    def test_returns_link_whose_window_contains_the_date(self):
        match = pit_map.lookup("1000045", "2020-06-30")
        self.assertIsNotNone(match)
        self.assertEqual(match.ticker, "NICK")
        self.assertTrue(match.is_inside_window)

    def test_later_date_resolves_to_successor_symbol(self):
        match = pit_map.lookup("1000045", "2025-06-30")
        self.assertEqual(match.ticker, "OMCC")

    def test_accepts_zero_padded_cik_and_compact_date(self):
        self.assertEqual(pit_map.lookup("0001000045", "20200630").ticker, "NICK")

    def test_returns_none_outside_tolerance(self):
        self.assertIsNone(pit_map.lookup("1000045", "2010-01-01"))
        self.assertIsNone(pit_map.lookup("999999999", "2020-01-01"))

    def test_zero_tolerance_drops_edge_extended_links(self):
        # 2018-06-01 is more than 0 days before the first capture (2018-11-06).
        self.assertIsNone(pit_map.lookup("1000045", "2018-06-01", tolerance_days=0))
        self.assertIsNotNone(pit_map.lookup("1000045", "2018-06-01", tolerance_days=180))

    def test_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            pit_map.lookup("ABC", "2020-01-01")
        with self.assertRaises(ValueError):
            pit_map.lookup("1000045", "2020-01-01", tolerance_days=-1)

    def test_flags_identity_conflict_pair(self):
        match = pit_map.lookup("949721", "2019-05-16")
        self.assertIsNotNone(match)
        self.assertEqual(match.ticker, "MRDN")
        self.assertTrue(match.is_identity_conflict)


class ReproducesStudyMapping(unittest.TestCase):
    def test_every_wayback_event_resolves_to_the_study_ticker(self):
        with gzip.open(EVENTS_PATH, "rt", newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if r["mapping_source"] == "wayback"]
        self.assertGreater(len(rows), 16000)
        mismatches = [
            (r["cik"], r["filing_date"], r["ticker"], getattr(m, "ticker", None))
            for r in rows
            for m in [pit_map.lookup(r["cik"], r["filing_date"])]
            if m is None or m.ticker != r["ticker"]
        ]
        self.assertEqual(mismatches, [], mismatches[:10])


if __name__ == "__main__":
    unittest.main()
