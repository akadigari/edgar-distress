#!/usr/bin/env python3
"""Unit tests for the pre-registered rules. Run: python3 -m unittest -v"""

import datetime as dt
import unittest

import fl_rules as R

D = dt.date


def put(occ, bid, ask):
    meta = R.parse_occ(occ)
    return {"occ": occ, "expiry": meta["expiry"], "strike": meta["strike"],
            "bid": bid, "ask": ask, "iv": None, "open_interest": None}


class CalendarTests(unittest.TestCase):
    def test_prior_business_day_skips_weekend(self):
        self.assertEqual(R.prior_business_day(D(2026, 9, 7)), D(2026, 9, 4))

    def test_trading_days_ahead_skips_labor_day(self):
        # Fri 2026-09-04 -> Tue 2026-09-08: Mon 09-07 is Labor Day
        self.assertEqual(R.trading_days_ahead(D(2026, 9, 4), D(2026, 9, 8)), 1)

    def test_rule_calendar_keeps_sessions_yahoo_dropped(self):
        # Yahoo served a null IWM bar for Fri 2026-08-28 (a real session)
        days = R.rule_trading_days(D(2026, 8, 27), D(2026, 9, 8))
        self.assertEqual(days, ["2026-08-27", "2026-08-28", "2026-08-31",
                                "2026-09-01", "2026-09-02", "2026-09-03",
                                "2026-09-04", "2026-09-08"])


class CboeStalenessTests(unittest.TestCase):
    def test_frozen_snapshot_is_stale(self):
        # BTAI on 2026-09-02 came back stamped January
        self.assertTrue(R.cboe_is_stale("2026-01-20 03:32:45", "2026-09-02"))
        self.assertTrue(R.cboe_is_stale(None, "2026-09-02"))

    def test_same_week_snapshot_is_fresh(self):
        self.assertFalse(R.cboe_is_stale("2026-09-02 11:18:00", "2026-09-02"))
        self.assertFalse(R.cboe_is_stale("2026-08-31 16:15:00", "2026-09-02"))


class Day0Tests(unittest.TestCase):
    cal = ["2026-08-28", "2026-08-31", "2026-09-01", "2026-09-02",
           "2026-09-03", "2026-09-04"]

    def test_first_traded_session_on_or_after_filing(self):
        series = {"2026-08-31": {"close": 5.0, "volume": 0},
                  "2026-09-01": {"close": 5.1, "volume": 100}}
        self.assertEqual(R.resolve_day0("2026-08-29", self.cal, series),
                         ("2026-09-01", "resolved"))

    def test_pending_then_expired(self):
        self.assertEqual(R.resolve_day0("2026-09-03", self.cal, {}),
                         (None, "pending"))
        self.assertEqual(R.resolve_day0("2026-08-28", self.cal, {}),
                         (None, "expired"))


class GateTests(unittest.TestCase):
    def test_missing_sessions_count_as_zero_dollar_volume(self):
        cal = [f"2026-07-{d:02d}" for d in range(1, 32)]
        series = {d: {"close": 10.0, "volume": 1_000_000} for d in cal[:10]}
        med, n = R.median_dollar_volume(cal[-1], cal, series)
        self.assertEqual(n, 30)
        self.assertEqual(med, 0.0)

    def test_gate_reasons_are_logged(self):
        gate = R.evaluate_gate(D(2026, 9, 1), 2.5, 1e6, [], "no_listed_options")
        self.assertFalse(gate["passed"])
        self.assertEqual(len(gate["reasons"]), 3)
        self.assertIn("cboe_no_listed_options", gate["reasons"])

    def test_gate_passes_with_put_in_window(self):
        puts = [put("XYZ261016P00005000", 0.4, 0.6)]  # 45 DTE from 09-01
        gate = R.evaluate_gate(D(2026, 9, 1), 5.5, 6e6, puts, "ok")
        self.assertTrue(gate["passed"])
        self.assertTrue(gate["tier_5m"])
        self.assertFalse(gate["tier_20m"])


class EntryPutTests(unittest.TestCase):
    def test_nearest_expiry_at_least_60_trading_days_highest_strike_le_close(self):
        puts = [put("XYZ261016P00005000", 0.4, 0.6),   # too near
                put("XYZ261120P00005000", 0.7, 0.9),   # 56 trading days: too near
                put("XYZ261218P00005000", 0.9, 1.1),   # first >= 60
                put("XYZ261218P00006000", 1.5, 1.7),   # above close: skip
                put("XYZ261218P00004000", 0.5, 0.7)]
        chosen, reason = R.select_entry_put(puts, D(2026, 9, 1), 5.5)
        self.assertEqual(reason, "ok")
        self.assertEqual(chosen["occ"], "XYZ261218P00005000")

    def test_zero_bid_is_unavailable(self):
        puts = [put("XYZ261218P00005000", 0.0, 0.2)]
        chosen, reason = R.select_entry_put(puts, D(2026, 9, 1), 5.5)
        self.assertEqual(reason, "selected_put_bid_zero")


class PnlTests(unittest.TestCase):
    def test_put_round_trip_costs_two_commissions(self):
        self.assertAlmostEqual(R.put_exit_proceeds(1.0) - R.put_entry_cost(1.0), -1.30)

    def test_short_pnl_sign(self):
        self.assertAlmostEqual(R.short_pnl(10.0, 8.0), 200.0)

    def test_abnormal_return(self):
        self.assertAlmostEqual(R.abnormal_return(10, 9, 100, 101), -0.11)


if __name__ == "__main__":
    unittest.main()
