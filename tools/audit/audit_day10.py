import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from apps.portfolio_day10_1 import simulate_daily


def make_trade(eid, exit_price, entry="2026-01-05",
               exit_date="2026-01-05"):
    return {
        "event_id": eid,
        "symbol": "AAA",
        "pattern": "BULL_FLAG",
        "category": "S8",
        "direction": "UP",
        "entry_date": entry,
        "exit_date": exit_date,
        "entry_price": 100.0,
        "exit_price": exit_price,
        "net_return_pct": 0.0,
        "r_multiple": 0.0,
        "exit_reason": "STOP" if exit_price < 100 else "TARGET",
        "historical_d6_decision": "MUA",
        "model_version": "day7_event_backtest_v1",
        "fee_bps_per_side": 10.0,
    }


def run(trade):
    dates = sorted(set([trade["entry_date"], trade["exit_date"]]))
    prices = {"AAA": {d: 100.0 for d in dates}}
    return simulate_daily(
        [trade], prices, dates,
        initial_capital=100_000_000,
        max_positions=5,
        allocation_pct=0.20,
    )


class TestDay10Portfolio(unittest.TestCase):

    def test_same_day_stop_closed(self):
        r = run(make_trade("STOP1", 95.0))
        self.assertEqual(len(r["trades"]), 1)
        self.assertEqual(len(r["open_positions"]), 0)
        self.assertEqual(r["trades"][0]["exit_reason"], "STOP")
        self.assertIsNotNone(r["trades"][0]["net_pnl"])

    def test_same_day_target_closed(self):
        r = run(make_trade("TARGET1", 105.0))
        self.assertEqual(len(r["trades"]), 1)
        self.assertEqual(len(r["open_positions"]), 0)
        self.assertEqual(r["trades"][0]["exit_reason"], "TARGET")

    def test_accounting_reconciliation(self):
        for price in (95.0, 105.0):
            r = run(make_trade("ACC" + str(price), price))
            s = r["summary"]
            self.assertAlmostEqual(
                s["pnl_reconciliation_diff"], 0.0, places=2
            )
            self.assertEqual(s["closed_trades"], 1)
            self.assertEqual(s["open_positions"], 0)

    def test_no_duplicate_realization(self):
        r = run(make_trade("ONCE", 95.0))
        self.assertEqual(
            sum(p["event_id"] == "ONCE" for p in r["trades"]), 1
        )

    def test_no_open_position_after_exit(self):
        r = run(make_trade("OPEN1", 95.0))
        self.assertFalse(
            any(p["event_id"] == "OPEN1"
                for p in r["open_positions"])
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
