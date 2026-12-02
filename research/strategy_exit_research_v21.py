"""SmartSignal V2.1 - read-only exit research."""
from pathlib import Path
import inspect
import math
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "smartsignal.db"
EXTRA_COST = 0.20
SPLIT = "2025-05-15"

def stop(message):
    raise SystemExit("STOP: " + message)

def metrics(df):
    if df.empty:
        return None

    r = df.net_return_pct.astype(float) - EXTRA_COST
    gain = r[r > 0].sum()
    loss = -r[r < 0].sum()

    return {
        "n": len(r),
        "wr": 100 * (r > 0).mean(),
        "net": r.mean(),
        "pf": gain / loss if loss > 0 else float("inf")
    }

def show(label, df):
    m = metrics(df)

    if m is None:
        print(label, "| NO TRADES")
        return None

    print(
        f"{label:<31} "
        f"N={m['n']:4d} "
        f"WIN={m['wr']:6.2f}% "
        f"NET={m['net']:+8.4f}% "
        f"PF={m['pf']:6.3f}"
    )
    return m

def main():
    from scripts.trade_lab_day7 import simulate_one

    required_args = {
        "signal_index", "side", "atr", "horizon",
        "stop_atr", "reward_r", "fee_bps"
    }

    if not required_args <= set(
        inspect.signature(simulate_one).parameters
    ):
        stop("Unexpected D7 simulator signature")

    if not DB.is_file():
        stop("Staging database missing")

    uri = "file:" + DB.resolve().as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)

    try:
        tables = {
            r[0] for r in con.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table'"
            )
        }

        if not {"trade_lab_day7", "daily_bars"} <= tables:
            stop("Required tables missing")

        trades = pd.read_sql_query(
            "SELECT * FROM trade_lab_day7", con
        )

        columns = {
            "event_id", "symbol", "pattern", "direction",
            "confirmed_date", "entry_date", "exit_date",
            "atr14_at_signal", "net_return_pct",
            "stop_atr_multiplier", "target_rr",
            "horizon_sessions", "fee_bps_per_side"
        }

        if not columns <= set(trades.columns):
            stop(
                "Missing D7 columns: "
                + str(sorted(columns - set(trades.columns)))
            )

        if trades.empty or trades.event_id.duplicated().any():
            stop("Empty or duplicated D7 events")

        if not (
            trades.stop_atr_multiplier.eq(1.5).all()
            and trades.target_rr.eq(2.0).all()
            and trades.horizon_sessions.eq(20).all()
            and trades.fee_bps_per_side.eq(10).all()
        ):
            stop("Baseline configuration differs")

        trades = trades.sort_values(
            ["symbol", "confirmed_date", "event_id"]
        ).reset_index(drop=True)

        configs = [
            (stop_atr, rr, horizon)
            for stop_atr in (1.0, 1.5, 2.0)
            for rr in (1.0, 1.5, 2.0)
            for horizon in (10, 20)
        ]

        simulations = {cfg: [] for cfg in configs}
        matched = 0

        print("=" * 67)
        print("SMARTSIGNAL V2.1 - ADAPTIVE EXIT RESEARCH")
        print("=" * 67)
        print("D7 recorded trades:", len(trades))
        print("Unique stocks:", trades.symbol.nunique())
        print("Configurations:", len(configs))
        print("Database: READ ONLY")

        show(
            "Original D7, all directions",
            trades
        )
        show(
            "Original D7, long only",
            trades[trades.direction.eq("UP")]
        )

        for symbol, group in trades.groupby("symbol"):
            bars = pd.read_sql_query(
                """
                SELECT trading_date, open, high, low, close
                FROM daily_bars
                WHERE symbol = ?
                ORDER BY trading_date
                """,
                con,
                params=(str(symbol),)
            )

            if bars.empty or bars.trading_date.duplicated().any():
                stop("Missing or duplicated prices: " + str(symbol))

            positions = {
                str(day): idx
                for idx, day in enumerate(bars.trading_date)
            }

            for r in group.itertuples(index=False):
                index = positions.get(str(r.confirmed_date))

                if index is None:
                    stop("Missing confirmation date")

                side = 1 if r.direction == "UP" else -1
                atr = float(r.atr14_at_signal)

                baseline, issue = simulate_one(
                    bars, index, side, atr,
                    horizon=20,
                    stop_atr=1.5,
                    reward_r=2.0,
                    fee_bps=10.0
                )

                if issue or baseline is None:
                    stop(
                        "Baseline replay failed for "
                        + str(r.event_id)
                    )

                if (
                    str(baseline["entry_date"]) != str(r.entry_date)
                    or str(baseline["exit_date"]) != str(r.exit_date)
                    or abs(
                        float(baseline["net_return_pct"])
                        - float(r.net_return_pct)
                    ) > 0.00001
                ):
                    stop(
                        "Baseline mismatch for "
                        + str(r.event_id)
                    )

                matched += 1

                # Research long-only; short is not optimized.
                if side != 1:
                    continue

                for cfg in configs:
                    k, rr, horizon = cfg

                    result, reason = simulate_one(
                        bars, index, side, atr,
                        horizon=horizon,
                        stop_atr=k,
                        reward_r=rr,
                        fee_bps=10.0
                    )

                    if result is None or reason:
                        continue

                    simulations[cfg].append({
                        "event_id": r.event_id,
                        "symbol": symbol,
                        "confirmed_date": r.confirmed_date,
                        "entry_date": result["entry_date"],
                        "exit_date": result["exit_date"],
                        "net_return_pct": result["net_return_pct"]
                    })

        print("\nBASELINE REPLAY")
        print("Exact matches:", matched, "/", len(trades))

        if matched != len(trades):
            stop("Baseline reproduction incomplete")

        print("\nFIXED TIME SPLIT:", SPLIT)
        print("EXTRA COST STRESS: +0.20 percentage points")

        up = trades[trades.direction.eq("UP")].copy()

        # Fixed selection cohort, with a conservative
        # calendar buffer before the evaluation boundary.
        train_cutoff = (
            pd.Timestamp(SPLIT) - pd.Timedelta(days=35)
        ).strftime("%Y-%m-%d")

        train = up[
            (up.confirmed_date < train_cutoff)
            & (up.exit_date < SPLIT)
        ].copy()

        test = up[
            up.confirmed_date >= SPLIT
        ].copy()

        print("\nBASELINE LONG-ONLY")
        show("Training baseline", train)
        show("Out-of-sample baseline", test)

        selected_configs = []

        for cfg, records in simulations.items():
            if not records:
                continue

            result = pd.DataFrame(records)

            a = result[
                result.event_id.isin(train.event_id)
                & (result.exit_date < SPLIT)
            ].copy()

            b = result[
                result.event_id.isin(test.event_id)
            ].copy()

            # Avoid selecting configurations that keep
            # only a small fraction of comparable trades.
            if (
                len(a) < 100
                or len(a) < 0.95 * len(train)
                or len(b) < 0.95 * len(test)
            ):
                continue

            score = metrics(a)

            if score is None:
                continue

            # Select on training expectancy, with
            # a simple sample-size penalty.
            objective = (
                score["net"] - 1 / math.sqrt(len(a))
            )

            selected_configs.append((
                objective, cfg, a, b
            ))

        if not selected_configs:
            print(
                "\nINCONCLUSIVE: No configuration met "
                "the sample coverage requirement."
            )
            return

        selected_configs.sort(
            key=lambda x: x[0],
            reverse=True
        )

        print("\nTOP 3 CONFIGURATIONS ON TRAINING DATA")

        for _, cfg, a, _ in selected_configs[:3]:
            show(
                f"ATR={cfg[0]} RR={cfg[1]} H={cfg[2]}",
                a
            )

        _, best, best_train, best_test = (
            selected_configs[0]
        )

        print("\nSELECTED PARAMETERS - TRAIN ONLY")
        print("ATR multiplier:", best[0])
        print("Target Risk/Reward:", best[1])
        print("Maximum holding sessions:", best[2])

        print("\nOUT-OF-SAMPLE COMPARISON")
        show("Original D7 long-only", test)
        final = show("New exit strategy", best_test)

        print("\nRESEARCH VERDICT")

        if (
            final is not None
            and final["n"] >= 40
            and final["wr"] >= 50
            and final["net"] > 0
        ):
            print(
                "PROMISING SCREENING RESULT. "
                "NOT APPROVED FOR PRODUCTION."
            )
        else:
            print(
                "50% PROFITABLE WIN RATE "
                "NOT VERIFIED."
            )

        print("\nLIMITATIONS")
        print(
            "D7 simulator still permits exits before "
            "settlement, and does not model all execution costs."
        )
        print(
            "The previous V2.0 already examined this OOS period; "
            "it is not a fresh untouched final test."
        )
        print(
            "This experiment reuses existing D7 entries. "
            "It does not test new pattern detection or retests."
        )
        print("DATABASE: UNCHANGED")
        print("PRODUCTION: UNCHANGED")
        print("SSI: NOT CALLED")

    finally:
        con.close()

if __name__ == "__main__":
    main()