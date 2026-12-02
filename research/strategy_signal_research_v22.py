"""SmartSignal V2.2: historical long-only signal diagnostics.

Reads staging SQLite using mode=ro.
No orders, no D7 regeneration, no database writes.
"""

from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "smartsignal.db"
EXTRA_COST = 0.20

def stop(message):
    raise SystemExit("STOP: " + str(message))

def metrics(df):
    if df.empty:
        return None

    r = pd.to_numeric(
        df["net_return_pct"], errors="coerce"
    ).dropna() - EXTRA_COST

    if r.empty:
        return None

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
        print(f"{label:<28} NO DATA")
        return

    print(
        f"{label:<28} "
        f"N={m['n']:4d} "
        f"WR={m['wr']:6.2f}% "
        f"NET={m['net']:+8.4f}% "
        f"PF={m['pf']:6.3f}"
    )

def nonoverlap(df):
    if df.empty:
        return df.copy()

    sorted_df = df.sort_values(
        ["entry_date", "symbol", "event_id"]
    )

    busy = {}
    selected = []

    for r in sorted_df.itertuples(index=False):
        symbol = str(r.symbol)
        entry = str(r.entry_date)
        exit_day = str(r.exit_date)

        if entry <= busy.get(symbol, ""):
            continue

        selected.append(r.event_id)
        busy[symbol] = exit_day

    return sorted_df[
        sorted_df.event_id.isin(selected)
    ].copy()

def main():
    uri = "file:" + DB.resolve().as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)

    try:
        tabs = {
            r[0] for r in con.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table'"
            )
        }

        required_tables = {
            "trade_lab_day7",
            "daily_indicators",
            "daily_bars"
        }

        if not required_tables <= tabs:
            stop("Required staging tables missing")

        trades = pd.read_sql_query(
            """
            SELECT event_id, symbol, pattern, direction,
                   confirmed_date, entry_date, exit_date,
                   net_return_pct
            FROM trade_lab_day7
            WHERE direction = 'UP'
            """,
            con
        )

        if trades.empty:
            stop("No long-only trades")

        if trades.event_id.duplicated().any():
            stop("Duplicate D7 event_id")

        ind_cols = {
            str(r[1]).lower(): str(r[1])
            for r in con.execute(
                "PRAGMA table_info(daily_indicators)"
            )
        }

        bar_cols = {
            str(r[1]).lower(): str(r[1])
            for r in con.execute(
                "PRAGMA table_info(daily_bars)"
            )
        }

        if not {"symbol", "trading_date", "ema20", "ema50"} <= ind_cols.keys():
            stop(
                "EMA columns not available; "
                "inspect daily_indicators schema"
            )

        if not {"symbol", "trading_date", "close"} <= bar_cols.keys():
            stop("daily_bars schema mismatch")

        def quote(name):
            return '"' + name.replace('"', '""') + '"'

        cols = {
            "ema20": ind_cols["ema20"],
            "ema50": ind_cols["ema50"],
        }

        rvol_name = ind_cols.get("rvol20")

        # Read only the confirmed-day indicators.
        query_i = (
            "SELECT "
            + quote(cols["ema20"]) + ", "
            + quote(cols["ema50"])
            + (", " + quote(rvol_name) if rvol_name else "")
            + " FROM daily_indicators "
              "WHERE symbol=? AND trading_date=? LIMIT 1"
        )

        query_b = (
            "SELECT " + quote(bar_cols["close"])
            + " FROM daily_bars "
              "WHERE symbol=? AND trading_date=? LIMIT 1"
        )

        records = []
        cache = {}

        for r in trades.itertuples(index=False):
            key = (str(r.symbol), str(r.confirmed_date))

            if key not in cache:
                irow = con.execute(query_i, key).fetchone()
                brow = con.execute(query_b, key).fetchone()

                if irow is None or brow is None:
                    cache[key] = None
                else:
                    cache[key] = {
                        "ema20": irow[0],
                        "ema50": irow[1],
                        "rvol": irow[2] if rvol_name else np.nan,
                        "close_at_signal": brow[0]
                    }

            item = cache[key]

            records.append({
                "event_id": r.event_id,
                **(
                    item if item is not None else {
                        "ema20": np.nan,
                        "ema50": np.nan,
                        "rvol": np.nan,
                        "close_at_signal": np.nan
                    }
                )
            })

        f = pd.DataFrame(records)
        t = trades.merge(
            f, on="event_id", validate="one_to_one"
        )

    finally:
        con.close()

    for col in (
        "ema20", "ema50",
        "rvol", "close_at_signal",
        "net_return_pct"
    ):
        t[col] = pd.to_numeric(
            t[col], errors="coerce"
        )

    t["year"] = t.confirmed_date.astype(str).str[:4]

    trend = (
        (t.close_at_signal > t.ema20)
        & (t.ema20 > t.ema50)
    )

    above_ema20 = t.close_at_signal > t.ema20

    # Three predefined rules; no outcome-based
    # parameter optimization in this version.
    strategies = {
        "BASELINE": t,
        "CLOSE_ABOVE_EMA20": t[above_ema20],
        "UPTREND_EMA20_50": t[trend],
    }

    if rvol_name is not None:
        strategies["UPTREND_RVOL_1_2"] = t[
            trend & (t.rvol >= 1.2)
        ]

    print("=" * 74)
    print("SMARTSIGNAL RESEARCH V2.2 - SIGNAL QUALITY")
    print("=" * 74)
    print("Long-only trades:", len(t))
    print("Unique symbols:", t.symbol.nunique())
    print("RVOL column available:", bool(rvol_name))
    print("Extra cost stress: 0.20 percentage points")
    print("DATABASE: READ ONLY")

    print("\nALL YEARS - EVENT LEVEL")
    for name, df in strategies.items():
        show(name, df)

    print("\nALL YEARS - NONOVERLAPPING")
    for name, df in strategies.items():
        show(name, nonoverlap(df))

    print("\nBY PERIOD - NONOVERLAPPING")
    for period_name, start, end in (
        ("2022-2024", "2022-01-01", "2025-01-01"),
        ("2025", "2025-01-01", "2026-01-01"),
        ("2026", "2026-01-01", "2027-01-01"),
    ):
        print("\nPERIOD:", period_name)

        for name, df in strategies.items():
            subset = df[
                (df.confirmed_date >= start)
                & (df.confirmed_date < end)
            ]

            show(name, nonoverlap(subset))

    print("\nPATTERN DIAGNOSTIC - LONG ONLY")
    pattern_summary = []

    for pattern, group in t.groupby("pattern"):
        m = metrics(group)
        if m is None:
            continue

        pattern_summary.append({
            "pattern": pattern,
            "n": m["n"],
            "wr": round(m["wr"], 2),
            "net": round(m["net"], 4),
            "pf": round(m["pf"], 3)
        })

    summary = pd.DataFrame(pattern_summary).sort_values(
        "n", ascending=False
    )

    print(
        summary.to_string(index=False)
        if not summary.empty else "NO DATA"
    )

    print("\nSIGNAL FEATURE COVERAGE")
    print(
        "EMA20/50 missing:",
        int(t[["ema20", "ema50"]].isna().any(axis=1).sum())
    )
    print(
        "RVOL missing:",
        int(t.rvol.isna().sum())
    )

    print("\nINTERPRETATION")
    print(
        "- These are exploratory historical comparisons."
    )
    print(
        "- 2025/2026 outcomes have already been inspected;"
        " they are NOT untouched validation."
    )
    print(
        "- No strategy should be promoted based on"
        " this screening alone."
    )
    print(
        "- Current D7 execution/T+2 constraints still apply."
    )

    print("\nDATABASE: UNCHANGED")
    print("PRODUCTION: UNCHANGED")
    print("SSI: NOT CALLED")

if __name__ == "__main__":
    main()