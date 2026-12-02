"""SmartSignal D9 - Execution Integrity Unit Tests.
Read-only: synthetic data only; never writes to SQLite.
Run: python .\tools\audit\audit_day9.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
from apps.trade_lab_day7 import simulate_one


def bars(*future):
    rows = [{
        "trading_date": "2026-01-01",
        "open": 100.0, "high": 101.0,
        "low": 99.0, "close": 100.0
    }]
    for i, item in enumerate(future, 2):
        op, high, low, close = item
        rows.append({
            "trading_date": f"2026-01-{i:02d}",
            "open": op, "high": high,
            "low": low, "close": close
        })
    return pd.DataFrame(rows)


def run(g, side=1, atr=5, horizon=1,
        stop_atr=1, reward_r=2, fee_bps=0):
    return simulate_one(
        g, 0, side, atr,
        horizon=horizon,
        stop_atr=stop_atr,
        reward_r=reward_r,
        fee_bps=fee_bps
    )


class TestD9Execution(unittest.TestCase):

    def test_01_long_stop(self):
        result, reason = run(bars((100, 102, 94, 98)))
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "STOP")
        self.assertAlmostEqual(result["exit_price"], 95)

    def test_02_long_target(self):
        result, reason = run(bars((100, 111, 99, 108)))
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TARGET")
        self.assertAlmostEqual(result["exit_price"], 110)

    def test_03_stop_first_same_bar(self):
        result, reason = run(bars((100, 112, 94, 105)))
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "STOP_FIRST")
        self.assertAlmostEqual(result["exit_price"], 95)

    def test_04_long_stop_gap(self):
        result, reason = run(
            bars(
                (100, 102, 99, 101),
                (94, 98, 92, 96)
            ),
            horizon=2
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "STOP_GAP")
        self.assertAlmostEqual(result["exit_price"], 94)

    def test_05_long_target_gap(self):
        result, reason = run(
            bars(
                (100, 102, 99, 101),
                (111, 114, 109, 112)
            ),
            horizon=2
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TARGET_GAP")
        self.assertAlmostEqual(result["exit_price"], 111)

    def test_06_short_stop(self):
        result, reason = run(
            bars((100, 106, 98, 102)), side=-1
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "STOP")
        self.assertAlmostEqual(result["exit_price"], 105)

    def test_07_short_target(self):
        result, reason = run(
            bars((100, 101, 89, 92)), side=-1
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TARGET")
        self.assertAlmostEqual(result["exit_price"], 90)

    def test_08_short_stop_gap(self):
        result, reason = run(
            bars(
                (100, 102, 99, 101),
                (106, 108, 104, 107)
            ), side=-1, horizon=2
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "STOP_GAP")
        self.assertAlmostEqual(result["exit_price"], 106)

    def test_09_short_target_gap(self):
        result, reason = run(
            bars(
                (100, 102, 99, 101),
                (89, 92, 87, 90)
            ), side=-1, horizon=2
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TARGET_GAP")
        self.assertAlmostEqual(result["exit_price"], 89)

    def test_10_time_exit(self):
        result, reason = run(
            bars(
                (100, 102, 99, 101),
                (101, 103, 100, 102)
            ),
            horizon=2
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TIME_EXIT")
        self.assertEqual(result["holding_sessions"], 2)
        self.assertAlmostEqual(result["exit_price"], 102)

    def test_11_censored_incomplete_horizon(self):
        result, reason = run(
            bars((100, 102, 99, 101)),
            horizon=2
        )
        self.assertIsNone(result)
        self.assertEqual(reason, "CENSORED")

    def test_12_no_next_bar(self):
        result, reason = run(bars())
        self.assertIsNone(result)
        self.assertEqual(reason, "NO_NEXT_BAR")

    def test_13_no_atr(self):
        result, reason = run(bars((100, 102, 99, 101)), atr=None)
        self.assertIsNone(result)
        self.assertEqual(reason, "NO_ATR")

    def test_14_invalid_ohlc(self):
        result, reason = run(bars((100, 95, 105, 100)))
        self.assertIsNone(result)
        self.assertEqual(reason, "INVALID_OHLC")

    def test_15_bad_entry(self):
        result, reason = run(bars((0, 102, 99, 101)))
        self.assertIsNone(result)
        self.assertEqual(reason, "BAD_ENTRY")

    def test_16_invalid_long_stop(self):
        result, reason = run(
            bars((100, 102, 99, 101)),
            atr=100, stop_atr=2
        )
        self.assertIsNone(result)
        self.assertEqual(reason, "INVALID_STOP")

    def test_17_invalid_short_target(self):
        result, reason = run(
            bars((100, 102, 99, 101)),
            side=-1, atr=100, reward_r=2
        )
        self.assertIsNone(result)
        self.assertEqual(reason, "INVALID_TARGET")

    def test_18_fee_calculation(self):
        result, reason = run(
            bars((100, 112, 99, 110)),
            fee_bps=10
        )
        self.assertIsNone(reason)
        self.assertEqual(result["exit_reason"], "TARGET")
        self.assertAlmostEqual(
            result["net_return_pct"],
            result["gross_return_pct"] - 0.2,
            places=5
        )


if __name__ == "__main__":
    print("=" * 60)
    print("SMARTSIGNAL D9 - EXECUTION INTEGRITY TEST")
    print("Database: READ ONLY")
    print("Synthetic test cases: 18")
    print("=" * 60)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        TestD9Execution
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)

    print("\nD9 TESTS:", result.testsRun)
    print("FAILURES:", len(result.failures))
    print("ERRORS:", len(result.errors))
    print("DATABASE: NOT MODIFIED")

    if result.wasSuccessful():
        print("KET LUAN: PASS")
    else:
        print("KET LUAN: FAIL")
        raise SystemExit(1)
