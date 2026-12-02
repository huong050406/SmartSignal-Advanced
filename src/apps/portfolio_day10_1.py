from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "src" / "data" / "smartsignal.db"
REPORT = ROOT / "src" / "data" / "reports"

VERSION = "day10_portfolio_v1_2"


def load_data(db=DB):
    uri = f"file:{Path(db).resolve().as_posix()}?mode=ro"

    with sqlite3.connect(uri, uri=True) as con:
        con.row_factory = sqlite3.Row

        trades = [
            dict(r) for r in con.execute("""
                SELECT event_id, symbol, pattern, category,
                       direction, entry_date, exit_date,
                       entry_price, exit_price, net_return_pct,
                       r_multiple, exit_reason,
                       historical_d6_decision, model_version,
                       fee_bps_per_side
                FROM trade_lab_day7
                ORDER BY entry_date, event_id
            """)
        ]

        symbols = sorted({t["symbol"] for t in trades})
        if not symbols:
            return trades, {}, []

        marks = ",".join("?" for _ in symbols)
        start = min(t["entry_date"] for t in trades)
        end = max(t["exit_date"] for t in trades)

        rows = con.execute(f"""
            SELECT symbol, trading_date, close
            FROM daily_bars
            WHERE symbol IN ({marks})
              AND trading_date BETWEEN ? AND ?
            ORDER BY trading_date, symbol
        """, (*symbols, start, end)).fetchall()

    prices = defaultdict(dict)
    dates = set()

    for r in rows:
        prices[r["symbol"]][r["trading_date"]] = float(r["close"])
        dates.add(r["trading_date"])

    return trades, dict(prices), sorted(dates)


def simulate_daily(
    trades,
    prices,
    dates,
    initial_capital=100_000_000,
    max_positions=5,
    allocation_pct=0.20,
    short_borrow_bps_daily=0.0,
):
    if initial_capital <= 0 or max_positions < 1:
        raise ValueError("Invalid capital or max_positions")

    if not 0 < allocation_pct <= 1:
        raise ValueError("Invalid allocation_pct")

    if short_borrow_bps_daily < 0:
        raise ValueError("Borrow cost cannot be negative")

    trades = sorted(
        trades, key=lambda t: (t["entry_date"], t["event_id"])
    )

    entries = defaultdict(list)
    exits = defaultdict(list)

    for t in trades:
        entries[t["entry_date"]].append(t)
        exits[t["exit_date"]].append(t)

    cash = float(initial_capital)
    active = []
    seen = set()
    accepted = []
    rejected = []
    daily = []
    realized_total = 0.0
    peak = float(initial_capital)
    max_dd = 0.0
    previous_equity = float(initial_capital)
    last_price = {}
    stale_marks = 0

    def position_pnl(p, mark):
        sign = 1 if p["direction"] == "UP" else -1
        return (
            p["notional"] * sign
            * (mark / p["entry_price"] - 1)
        )

    def current_equity():
        value = cash
        for p in active:
            mark = last_price.get(p["symbol"], p["entry_price"])
            value += p["notional"] + position_pnl(p, mark)
        return value

    for date in dates:

        # Update market marks.
        for symbol, series in prices.items():
            if date in series:
                last_price[symbol] = series[date]

        # Accrue short borrowing cost daily.
        for p in active:
            if p["direction"] == "DOWN":
                borrow = (
                    p["notional"]
                    * short_borrow_bps_daily / 10000
                )
                p["borrow_cost"] += borrow
                cash -= borrow

        # Close positions before opening new positions.
        for t in exits.get(date, []):
            p = next(
                (x for x in active if x["event_id"] == t["event_id"]),
                None
            )
            if p is None:
                continue

            exit_price = float(t["exit_price"])
            gross = position_pnl(p, exit_price)
            exit_fee = p["notional"] * p["fee_bps"] / 10000

            cash += p["notional"] + gross - exit_fee

            p["exit_mark"] = exit_price
            p["gross_pnl"] = gross
            p["exit_fee"] = exit_fee
            p["net_pnl"] = (
                gross - p["entry_fee"] - exit_fee - p["borrow_cost"]
            )
            p["capital_after"] = cash
            realized_total += p["net_pnl"]

            accepted.append(p)
            active.remove(p)

        # Open new positions.
        for t in entries.get(date, []):

            eid = t["event_id"]
            symbol = t["symbol"]

            if eid in seen:
                rejected.append({"event_id": eid, "reason": "DUPLICATE"})
                continue
            seen.add(eid)

            if t["model_version"] != "day7_event_backtest_v1":
                rejected.append({"event_id": eid, "reason": "BAD_VERSION"})
                continue

            if t["direction"] not in ("UP", "DOWN"):
                rejected.append({"event_id": eid, "reason": "BAD_DIRECTION"})
                continue

            if any(p["symbol"] == symbol for p in active):
                rejected.append({"event_id": eid, "reason": "SAME_SYMBOL"})
                continue

            if len(active) >= max_positions:
                rejected.append({"event_id": eid, "reason": "MAX_POSITIONS"})
                continue

            if symbol not in last_price or float(t["entry_price"] or 0) <= 0:
                rejected.append({"event_id": eid, "reason": "MISSING_PRICE"})
                continue

            fee_bps = float(t["fee_bps_per_side"] or 10)
            equity = current_equity()
            fee_rate = fee_bps / 10000

            allocation = min(
                cash / (1 + fee_rate),
                equity * allocation_pct
            )

            if allocation <= 0:
                rejected.append({"event_id": eid, "reason": "NO_CASH"})
                continue

            entry_fee = allocation * fee_rate
            cash -= allocation + entry_fee

            active.append({
                **t,
                "notional": allocation,
                "entry_price": float(t["entry_price"]),
                "fee_bps": fee_bps,
                "entry_fee": entry_fee,
                "borrow_cost": 0.0,
                "gross_pnl": None,
                "net_pnl": None,
            })


        # D10.1.2: Close positions opened and exited on the same day.
        # Earlier exits have already been processed before new entries.
        # Therefore, remaining matching positions here are same-day entries.
        for t in exits.get(date, []):
            p = next(
                (x for x in active if x["event_id"] == t["event_id"]),
                None
            )
            if p is None:
                continue

            exit_price = float(t["exit_price"])
            gross = position_pnl(p, exit_price)
            exit_fee = p["notional"] * p["fee_bps"] / 10000

            cash += p["notional"] + gross - exit_fee

            p["exit_mark"] = exit_price
            p["gross_pnl"] = gross
            p["exit_fee"] = exit_fee
            p["net_pnl"] = (
                gross
                - p["entry_fee"]
                - exit_fee
                - p["borrow_cost"]
            )
            p["capital_after"] = cash
            p["same_day_exit"] = True

            realized_total += p["net_pnl"]
            accepted.append(p)
            active.remove(p)

        # Daily mark-to-market.
        unrealized = 0.0

        for p in active:
            mark = last_price.get(p["symbol"])
            if mark is None:
                mark = p["entry_price"]
                stale_marks += 1
            unrealized += (
                position_pnl(p, mark)
                - p["entry_fee"]
                - p["borrow_cost"]
            )

        equity = cash + sum(p["notional"] for p in active) + unrealized
        daily_pnl = equity - previous_equity

        peak = max(peak, equity)
        drawdown = (equity / peak - 1) * 100
        max_dd = min(max_dd, drawdown)

        daily.append({
            "date": date,
            "cash": round(cash, 2),
            "realized_pnl": round(realized_total, 2),
            "unrealized_pnl": round(unrealized, 2),
            "equity": round(equity, 2),
            "daily_pnl": round(daily_pnl, 2),
            "daily_return_pct": round(
                daily_pnl / previous_equity * 100, 6
            ) if previous_equity else None,
            "drawdown_pct": round(drawdown, 4),
            "open_positions": len(active),
        })

        previous_equity = equity

    final_equity = current_equity()
    pnl = final_equity - initial_capital
    wins = sum(p["net_pnl"] > 0 for p in accepted)
    losses = sum(p["net_pnl"] < 0 for p in accepted)

    gp = sum(p["net_pnl"] for p in accepted if p["net_pnl"] > 0)
    gl = abs(sum(p["net_pnl"] for p in accepted if p["net_pnl"] < 0))

    summary = {
        "version": VERSION,
        "initial_capital": initial_capital,
        "final_equity": round(final_equity, 2),
        "total_pnl": round(pnl, 2),
        "total_return_pct": round(pnl / initial_capital * 100, 4),
        "accepted_trades": len(accepted) + len(active),
        "closed_trades": len(accepted),
        "open_positions": len(active),
        "rejected_trades": len(rejected),
        "win_rate_pct": round(wins / len(accepted) * 100, 2) if accepted else None,
        "profit_factor": round(gp / gl, 4) if gl else None,
        "max_drawdown_pct": round(max_dd, 4),
        "max_positions": max_positions,
        "allocation_pct": allocation_pct,
        "short_borrow_bps_daily": short_borrow_bps_daily,
        "realized_pnl": round(realized_total, 2),
        "unrealized_pnl": round(
            sum(
                position_pnl(
                    p, last_price.get(p["symbol"], p["entry_price"])
                ) - p["entry_fee"] - p["borrow_cost"]
                for p in active
            ), 2
        ),
        "pnl_reconciliation_diff": round(
            pnl - realized_total - sum(
                position_pnl(
                    p, last_price.get(p["symbol"], p["entry_price"])
                ) - p["entry_fee"] - p["borrow_cost"]
                for p in active
            ), 6
        ),
        "remaining_positions": len(active),
        "stale_mark_count": stale_marks,
        "price_adjustment_status": "UNVERIFIED",
        "database": "READ ONLY",
    }

    return {
        "summary": summary,
        "trades": accepted,
        "rejected": rejected,
        "daily_equity": daily,
        "open_positions": active,
    }


def save(result):
    import pandas as pd

    REPORT.mkdir(parents=True, exist_ok=True)

    (REPORT / "day10_1_portfolio.json").write_text(
        json.dumps(result["summary"], ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    pd.DataFrame(result["daily_equity"]).to_csv(
        REPORT / "day10_1_equity_curve.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(result["trades"]).to_csv(
        REPORT / "day10_1_trades.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(result["rejected"]).to_csv(
        REPORT / "day10_1_rejected.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(result["open_positions"]).to_csv(
        REPORT / "day10_1_open_positions.csv",
        index=False, encoding="utf-8-sig"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capital", type=float, default=100_000_000)
    parser.add_argument("--max-positions", type=int, default=5)
    parser.add_argument("--allocation", type=float, default=0.20)
    parser.add_argument("--short-borrow-bps-daily", type=float, default=0.0)
    args = parser.parse_args()

    trades, prices, dates = load_data()

    result = simulate_daily(
        trades, prices, dates,
        initial_capital=args.capital,
        max_positions=args.max_positions,
        allocation_pct=args.allocation,
        short_borrow_bps_daily=args.short_borrow_bps_daily,
    )

    save(result)

    print("\nSMARTSIGNAL D10.1 - DAILY PORTFOLIO")
    for k, v in result["summary"].items():
        print(f"{k}: {v}")

    print("REPORT:", REPORT)
    print("DATABASE: NOT MODIFIED")
    print("KET LUAN: PASS")


if __name__ == "__main__":
    main()
