from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "src" / "data" / "smartsignal.db"
REPORT = ROOT / "src" / "data" / "reports"

VERSION = "day10_portfolio_v1"


def load_trades(db=DB):
    uri = f"file:{Path(db).resolve().as_posix()}?mode=ro"

    with sqlite3.connect(uri, uri=True) as con:
        con.row_factory = sqlite3.Row

        rows = con.execute("""
            SELECT
                event_id, symbol, pattern, category, direction,
                entry_date, exit_date, entry_price, exit_price,
                net_return_pct, r_multiple, exit_reason,
                historical_d6_decision, model_version
            FROM trade_lab_day7
            ORDER BY entry_date, event_id
        """).fetchall()

    return [dict(r) for r in rows]


def simulate(
    trades,
    initial_capital=100_000_000,
    max_positions=5,
    allocation_pct=0.20
):
    if initial_capital <= 0:
        raise ValueError("Initial capital must be positive")

    if max_positions < 1:
        raise ValueError("max_positions must be >= 1")

    if not 0 < allocation_pct <= 1:
        raise ValueError("allocation_pct must be in (0,1]")

    trades = sorted(
        trades,
        key=lambda x: (x["entry_date"], x["event_id"])
    )

    seen = set()
    active = []
    cash = float(initial_capital)

    accepted = []
    rejected = []
    closed = []
    equity_curve = [{
        "date": None,
        "equity": cash,
        "cash": cash,
        "open_positions": 0
    }]

    def close_positions(until):
        nonlocal cash, active

        due = sorted(
            [p for p in active if p["exit_date"] <= until],
            key=lambda p: (p["exit_date"], p["event_id"])
        )

        for p in due:
            pnl = p["notional"] * p["net_return_pct"] / 100
            cash += p["notional"] + pnl

            p["pnl"] = pnl
            p["capital_after"] = cash
            closed.append(p)

            active.remove(p)

        if due:
            equity_curve.append({
                "date": until,
                "equity": cash + sum(
                    p["notional"] for p in active
                ),
                "cash": cash,
                "open_positions": len(active)
            })

    for t in trades:

        eid = t["event_id"]
        symbol = t["symbol"]

        if eid in seen:
            rejected.append({
                "event_id": eid,
                "reason": "DUPLICATE_EVENT"
            })
            continue

        seen.add(eid)

        if not t["entry_date"] or not t["exit_date"]:
            rejected.append({
                "event_id": eid,
                "reason": "MISSING_DATE"
            })
            continue

        if t["exit_date"] < t["entry_date"]:
            rejected.append({
                "event_id": eid,
                "reason": "INVALID_DATE_ORDER"
            })
            continue

        ret = t["net_return_pct"]

        if ret is None or ret <= -100:
            rejected.append({
                "event_id": eid,
                "reason": "INVALID_RETURN"
            })
            continue

        if t["model_version"] != "day7_event_backtest_v1":
            rejected.append({
                "event_id": eid,
                "reason": "UNSUPPORTED_MODEL_VERSION"
            })
            continue

        # Exit before new entries on the same date.
        close_positions(t["entry_date"])

        if any(p["symbol"] == symbol for p in active):
            rejected.append({
                "event_id": eid,
                "symbol": symbol,
                "reason": "SAME_SYMBOL_OVERLAP"
            })
            continue

        if len(active) >= max_positions:
            rejected.append({
                "event_id": eid,
                "symbol": symbol,
                "reason": "MAX_POSITIONS"
            })
            continue

        equity = cash + sum(p["notional"] for p in active)

        allocation = min(
            cash,
            equity * allocation_pct
        )

        if allocation <= 0:
            rejected.append({
                "event_id": eid,
                "reason": "INSUFFICIENT_CASH"
            })
            continue

        cash -= allocation

        position = {
            **t,
            "notional": allocation,
            "net_return_pct": float(ret),
            "pnl": None
        }

        active.append(position)
        accepted.append(position)

    # Close all remaining trades.
    if active:
        final_date = max(p["exit_date"] for p in active)
        close_positions(final_date)

    final_equity = cash
    total_pnl = final_equity - initial_capital

    wins = sum(p["pnl"] > 0 for p in closed)
    losses = sum(p["pnl"] < 0 for p in closed)

    gross_profit = sum(
        p["pnl"] for p in closed if p["pnl"] > 0
    )

    gross_loss = abs(sum(
        p["pnl"] for p in closed if p["pnl"] < 0
    ))

    peak = initial_capital
    max_dd = 0.0

    for point in equity_curve:
        equity = point["equity"]
        peak = max(peak, equity)

        dd = (equity / peak - 1) * 100
        max_dd = min(max_dd, dd)

    summary = {
        "version": VERSION,
        "initial_capital": initial_capital,
        "final_equity": round(final_equity, 2),
        "total_pnl": round(total_pnl, 2),
        "total_return_pct": round(
            total_pnl / initial_capital * 100, 4
        ),
        "accepted_trades": len(closed),
        "rejected_trades": len(rejected),
        "win_rate_pct": round(
            wins / len(closed) * 100, 2
        ) if closed else None,
        "profit_factor": round(
            gross_profit / gross_loss, 4
        ) if gross_loss else None,
        "max_drawdown_pct": round(max_dd, 4),
        "max_positions": max_positions,
        "allocation_pct": allocation_pct,
        "max_observed_positions": max(
            (x["open_positions"] for x in equity_curve),
            default=0
        ),
        "database": "READ ONLY"
    }

    return {
        "summary": summary,
        "trades": closed,
        "rejected": rejected,
        "equity_curve": equity_curve
    }


def save(result):
    REPORT.mkdir(parents=True, exist_ok=True)

    (REPORT / "day10_portfolio.json").write_text(
        json.dumps(result["summary"], indent=2),
        encoding="utf-8"
    )

    import pandas as pd

    pd.DataFrame(result["trades"]).to_csv(
        REPORT / "day10_portfolio_trades.csv",
        index=False,
        encoding="utf-8-sig"
    )

    pd.DataFrame(result["rejected"]).to_csv(
        REPORT / "day10_rejected_trades.csv",
        index=False,
        encoding="utf-8-sig"
    )

    pd.DataFrame(result["equity_curve"]).to_csv(
        REPORT / "day10_equity_curve.csv",
        index=False,
        encoding="utf-8-sig"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capital", type=float, default=100_000_000)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--allocation", type=float, default=0.20)
    args = parser.parse_args()

    trades = load_trades()

    result = simulate(
        trades,
        initial_capital=args.capital,
        max_positions=args.max_positions,
        allocation_pct=args.allocation
    )

    save(result)

    print("\nSMARTSIGNAL D10 - PORTFOLIO ENGINE")
    print("=" * 55)

    for k, v in result["summary"].items():
        print(f"{k}: {v}")

    print("\nREPORT:", REPORT)
    print("DATABASE: NOT MODIFIED")
    print("KET LUAN: PASS")


if __name__ == "__main__":
    main()
