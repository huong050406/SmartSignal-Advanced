"""SmartSignal V2.5: Double Bottom breakout/retest research.

Read-only SQLite. No SSI, no production changes.
Existing D7 accepted events form the research cohort.
"""

from pathlib import Path
from collections import Counter
import json
import math
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "smartsignal.db"

WINDOW = 5
TOUCH_TOLERANCE = 0.01
INVALIDATION = 0.025
HOLD = 20
ATR_STOP = 1.5
RR = 2.0
FEE_TOTAL_PCT = 0.20
EXTRA_COST_PCT = 0.20

# Conservative research assumption: first sell in
# fourth trading session counting entry as session 1.
EARLIEST_SELL_OFFSET = 3


def fail(msg):
    raise SystemExit("STOP: " + str(msg))


def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def summary(name, df, cohort_n=None):
    if df.empty:
        print(f"{name:<31} N=0")
        return

    r = pd.to_numeric(df["net"], errors="coerce")

    if r.isna().any():
        fail("Invalid return values")

    gain = float(r[r > 0].sum())
    loss = float(-r[r < 0].sum())

    pf = gain / loss if loss else float("inf")

    policy = (
        f" SIGNAL_AVG={r.sum()/cohort_n:+.4f}%"
        if cohort_n else ""
    )

    print(
        f"{name:<31} "
        f"N={len(r):3d} "
        f"WR={100*(r>0).mean():6.2f}% "
        f"NET={r.mean():+8.4f}% "
        f"PF={pf:6.3f}"
        + policy
    )


def simulate_retest_entry(bars, entry_ix, atr):
    """Simulate next-session-open long position.

    Stop-first, gaps executed at actual open.
    No exits before conservative settlement eligibility.
    """

    if entry_ix >= len(bars) or atr is None or atr <= 0:
        return None, "NO_ENTRY_OR_ATR"

    entry = num(bars.iloc[entry_ix]["open"])

    if entry is None or entry <= 0:
        return None, "BAD_ENTRY"

    risk = ATR_STOP * atr
    stop = entry - risk
    target = entry + risk * RR

    if stop <= 0:
        return None, "INVALID_STOP"

    last_ix = entry_ix + HOLD - 1

    # Require the full planned horizon to avoid
    # preferentially retaining fast-ending trades.
    if last_ix >= len(bars):
        return None, "CENSORED_FULL_HORIZON"

    sell_from = entry_ix + EARLIEST_SELL_OFFSET

    if sell_from > last_ix:
        return None, "INVALID_HORIZON"

    exit_price = None
    exit_ix = None
    reason = None

    for j in range(sell_from, last_ix + 1):
        bar = bars.iloc[j]

        op = num(bar["open"])
        high = num(bar["high"])
        low = num(bar["low"])

        if (
            op is None or high is None or low is None
            or op <= 0 or low > high
        ):
            return None, "BAD_OHLC"

        if op <= stop:
            exit_price = op
            reason = "STOP_GAP"
        elif op >= target:
            exit_price = op
            reason = "TARGET_GAP"
        elif low <= stop:
            exit_price = stop
            reason = "STOP_FIRST"
        elif high >= target:
            exit_price = target
            reason = "TARGET"

        if exit_price is not None:
            exit_ix = j
            break

    if exit_price is None:
        exit_ix = last_ix
        exit_price = num(bars.iloc[exit_ix]["close"])
        reason = "TIME_EXIT"

    if exit_price is None or exit_price <= 0:
        return None, "BAD_EXIT"

    gross = 100 * (exit_price / entry - 1)

    return {
        "entry_date": str(
            bars.iloc[entry_ix]["trading_date"]
        ),
        "exit_date": str(
            bars.iloc[exit_ix]["trading_date"]
        ),
        "net": (
            gross - FEE_TOTAL_PCT - EXTRA_COST_PCT
        ),
        "reason": reason,
    }, None


def main():
    if not DB.is_file():
        fail("Staging database missing")

    uri = "file:" + DB.resolve().as_posix() + "?mode=ro"

    with sqlite3.connect(uri, uri=True) as con:
        tables = {
            r[0] for r in con.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table'"
            )
        }

        required = {
            "trade_lab_day7",
            "pattern_events",
            "daily_indicators",
            "daily_bars",
        }

        if not required.issubset(tables):
            fail("Missing tables: " + str(required - tables))

        t = pd.read_sql_query("""
            SELECT
                t.event_id,
                t.symbol,
                t.pattern,
                t.confirmed_date,
                t.entry_date,
                t.exit_date,
                t.atr14_at_signal,
                t.net_return_pct,
                t.stop_atr_multiplier,
                t.target_rr,
                t.horizon_sessions,
                t.fee_bps_per_side,
                p.attributes_json,
                p.upper_level,
                p.available_date,
                i.ema20,
                i.ema50
            FROM trade_lab_day7 AS t
            JOIN pattern_events AS p
              ON p.event_id = t.event_id
            LEFT JOIN daily_indicators AS i
              ON i.symbol = t.symbol
             AND i.trading_date = t.confirmed_date
            WHERE t.direction = 'UP'
              AND t.pattern = 'DOUBLE_BOTTOM'
            ORDER BY
                t.symbol,
                t.confirmed_date,
                t.event_id
        """, con)

        if t.empty or t.event_id.duplicated().any():
            fail("Missing cohort or duplicate event_id")

        if not (
            t.stop_atr_multiplier.eq(1.5).all()
            and t.target_rr.eq(2.0).all()
            and t.horizon_sessions.eq(20).all()
            and t.fee_bps_per_side.eq(10).all()
        ):
            fail("D7 baseline configuration differs")

        for col in (
            "ema20", "ema50",
            "atr14_at_signal", "net_return_pct"
        ):
            t[col] = pd.to_numeric(
                t[col], errors="coerce"
            )

        if t[
            ["ema20", "ema50", "atr14_at_signal",
             "net_return_pct"]
        ].isna().any().any():
            fail("Missing signal-day input values")

        eligible = t[
            t.ema20 > t.ema50
        ].copy()

        print("=" * 72)
        print(
            "SMARTSIGNAL V2.5 - "
            "DOUBLE BOTTOM BREAKOUT + RETEST"
        )
        print("=" * 72)

        print("All D7 Double Bottom:", len(t))
        print("EMA-qualified cohort:", len(eligible))
        print("Retest window:", WINDOW, "sessions")
        print("Neckline tolerance: +/-1%")
        print("Invalidation: close below neckline -2.5%")
        print("Entry: next session open")
        print("Exit: 1.5 ATR / RR 2 / 20 sessions")
        print("Extra cost stress: +0.20 percentage points")
        print("DATABASE: READ ONLY")

        counters = Counter()
        baseline_rows = []
        retest_rows = []
        paired_rows = []

        for symbol, group in eligible.groupby("symbol"):
            bars = pd.read_sql_query("""
                SELECT trading_date, open, high, low, close
                FROM daily_bars
                WHERE symbol = ?
                ORDER BY trading_date
            """, con, params=(str(symbol),))

            bars["trading_date"] = (
                bars.trading_date.astype(str)
            )

            if bars.trading_date.duplicated().any():
                fail("Duplicate daily bars: " + str(symbol))

            positions = {
                d: j for j, d in enumerate(bars.trading_date)
            }

            for e in group.itertuples(index=False):
                counters["SIGNALS"] += 1

                signal_day = str(e.confirmed_date)
                ix = positions.get(signal_day)

                if ix is None:
                    fail("Missing signal bar: " + str(e.event_id))

                if str(e.available_date) > signal_day:
                    fail(
                        "Future-dated pattern: "
                        + str(e.event_id)
                    )

                baseline_net = (
                    float(e.net_return_pct)
                    - EXTRA_COST_PCT
                )

                baseline_rows.append({
                    "event_id": e.event_id,
                    "symbol": symbol,
                    "confirmed_date": signal_day,
                    "net": baseline_net,
                })

                try:
                    metadata = json.loads(
                        e.attributes_json or "{}"
                    )
                except (TypeError, ValueError):
                    metadata = {}

                if not isinstance(metadata, dict):
                    metadata = {}

                neckline = num(
                    metadata.get("neckline")
                )

                if neckline is None:
                    # D3's recorded upper boundary for
                    # Double Bottom, not future OHLC.
                    neckline = num(e.upper_level)
                    counters["D3_UPPER_FALLBACK"] += 1

                if neckline is None or neckline <= 0:
                    counters["MISSING_NECKLINE"] += 1
                    continue

                atr = num(e.atr14_at_signal)

                if atr is None or atr <= 0:
                    counters["INVALID_ATR"] += 1
                    continue

                signal_close = num(
                    bars.iloc[ix]["close"]
                )

                if (
                    signal_close is None
                    or signal_close <= neckline
                ):
                    counters["BREAKOUT_NOT_ABOVE_NECKLINE"] += 1
                    continue

                end = ix + WINDOW

                if end >= len(bars):
                    counters["NO_FULL_RETEST_WINDOW"] += 1
                    continue

                retest_ix = None
                invalidated = False
                bad_bar = False

                for j in range(ix + 1, end + 1):
                    bar = bars.iloc[j]

                    low = num(bar["low"])
                    close = num(bar["close"])

                    if low is None or close is None:
                        counters["INVALID_RETEST_BAR"] += 1
                        bad_bar = True
                        break

                    if close < neckline * (1 - INVALIDATION):
                        counters["INVALIDATED"] += 1
                        invalidated = True
                        break

                    touched = (
                        neckline * (1 - TOUCH_TOLERANCE)
                        <= low
                        <= neckline * (1 + TOUCH_TOLERANCE)
                    )

                    recovered = close >= neckline

                    if touched and recovered:
                        retest_ix = j
                        break

                if retest_ix is None:
                    if not invalidated and not bad_bar:
                        counters["NO_VALID_RETEST"] += 1
                    continue

                entry_ix = retest_ix + 1

                result, issue = simulate_retest_entry(
                    bars, entry_ix, atr
                )

                if issue:
                    counters[issue] += 1
                    continue

                counters["FILLED"] += 1

                retest_rows.append({
                    "event_id": e.event_id,
                    "symbol": symbol,
                    "confirmed_date": signal_day,
                    "retest_date": str(
                        bars.iloc[retest_ix]["trading_date"]
                    ),
                    "entry_date": result["entry_date"],
                    "exit_date": result["exit_date"],
                    "net": result["net"],
                })

                paired_rows.append({
                    "event_id": e.event_id,
                    "net": baseline_net,
                })

    baseline = pd.DataFrame(baseline_rows)
    retests = pd.DataFrame(retest_rows)
    paired = pd.DataFrame(paired_rows)

    print("\nRETEST FUNNEL")

    for key, value in sorted(counters.items()):
        print(f"{key:<35} {value:4d}")

    print("\nCOHORT COMPARISON")

    summary(
        "D7 full EMA cohort",
        baseline,
        cohort_n=len(eligible)
    )

    summary(
        "V2.5 executed retests",
        retests,
        cohort_n=len(eligible)
    )

    summary(
        "D7 matching retest IDs",
        paired,
        cohort_n=len(eligible)
    )

    print(
        "No executed retest:",
        len(eligible) - len(retests)
    )

    print(
        "SIGNAL_AVG: return summed across entire "
        "signal cohort, with no-trade signals at 0%."
    )
    print(
        "It is NOT portfolio return or evidence "
        "of deployable performance."
    )

    periods = [
        ("2022-2024", "2022-01-01", "2025-01-01"),
        ("2025", "2025-01-01", "2026-01-01"),
        ("2026", "2026-01-01", "2027-01-01"),
    ]

    for name, start, end in periods:
        b = baseline[
            (baseline.confirmed_date >= start)
            & (baseline.confirmed_date < end)
        ]

        if retests.empty:
            n = retests
        else:
            n = retests[
                (retests.confirmed_date >= start)
                & (retests.confirmed_date < end)
            ]

        print("\nPERIOD:", name)

        summary("D7 EMA baseline", b)
        summary("V2.5 executed retests", n)

        print(
            "Retest fills:", len(n), "/", len(b)
        )

    print("\nRESEARCH LIMITATIONS")
    print("- Existing D7 accepted events only")
    print("- Same-stock overlapping positions not removed")
    print("- No fresh untouched out-of-sample data")
    print("- T+2 eligibility approximated conservatively")
    print("- No exchange limit/queue/liquidity execution model")
    print("- Price adjustment and real broker costs unverified")
    print("- No claim of 50% win rate or profitability")

    print("\nDATABASE: UNCHANGED")
    print("D3-D8: UNCHANGED")
    print("STREAMLIT: UNCHANGED")
    print("SSI: NOT CALLED")


if __name__ == "__main__":
    main()