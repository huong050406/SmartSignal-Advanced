"""SS_RESEARCH_V20 - read-only selection research for existing D7 trades.

No production writes, no API calls, no rerunning D7 produce().
Historical trade outcomes are used only for retrospective scoring.
"""

from pathlib import Path
import sqlite3
import sys
import itertools
import math

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "smartsignal.db"

REQUIRED_TRADES = {
    "symbol", "pattern", "direction",
    "confirmed_date", "entry_date", "exit_date",
    "net_return_pct"
}

def stop(message):
    raise SystemExit("STOP: " + message)

def db_connect():
    if not DB.is_file():
        stop("Staging database not found")
    uri = "file:" + DB.resolve().as_posix() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)

def metrics(data, extra_cost=0.20):
    if data.empty:
        return None

    ret = pd.to_numeric(
        data["net_return_pct"], errors="coerce"
    ).dropna() - extra_cost

    if len(ret) == 0:
        return None

    wins = ret[ret > 0].sum()
    losses = -ret[ret < 0].sum()
    pf = wins / losses if losses > 0 else float("inf")

    return {
        "n": len(ret),
        "wr": 100 * (ret > 0).mean(),
        "mean": ret.mean(),
        "pf": pf,
    }

def show(label, data, extra_cost=0.20):
    m = metrics(data, extra_cost)

    if m is None:
        print(label, "| NO DATA")
        return

    print(
        f"{label:28s} "
        f"N={m['n']:4d} "
        f"WR={m['wr']:6.2f}% "
        f"NET={m['mean']:+8.4f}% "
        f"PF={m['pf']:6.3f}"
    )

def nonoverlap(data):
    """At most one concurrent trade per stock."""
    if data.empty:
        return data.copy()

    data = data.sort_values(
        ["entry_date", "symbol", "event_id"]
    ).copy()

    busy_until = {}
    keep = []

    for row in data.itertuples(index=False):
        symbol = str(row.symbol)
        start = str(row.entry_date)
        finish = str(row.exit_date)

        if start <= busy_until.get(symbol, ""):
            continue

        keep.append(row.event_id)
        busy_until[symbol] = finish

    return data[
        data.event_id.isin(keep)
    ].copy()

def load_data(con):
    tables = {
        r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    if not {"trade_lab_day7", "daily_bars"} <= tables:
        stop("Missing trade_lab_day7 or daily_bars")

    t = pd.read_sql_query(
        "SELECT * FROM trade_lab_day7",
        con
    )

    missing = REQUIRED_TRADES - set(t.columns)
    if missing:
        stop("Missing D7 columns: " + ", ".join(sorted(missing)))

    if "event_id" not in t.columns:
        stop("Missing event_id needed for deduplication")

    if t.event_id.duplicated().any():
        stop("Duplicated event_id in D7")

    if t.empty:
        stop("D7 has no trades")

    t = t.copy()

    for c in ("confirmed_date", "entry_date", "exit_date"):
        t[c] = t[c].astype(str).str[:10]

    t["net_return_pct"] = pd.to_numeric(
        t["net_return_pct"], errors="coerce"
    )

    if t["net_return_pct"].isna().any():
        stop("Invalid D7 net return values")

    if (
        (t.entry_date <= t.confirmed_date)
        | (t.exit_date < t.entry_date)
    ).any():
        stop("Invalid signal/entry/exit chronology")

    columns = {
        r[1] for r in con.execute(
            "PRAGMA table_info(daily_bars)"
        )
    }

    required = {
        "symbol", "trading_date",
        "open", "high", "low", "close",
        "volume", "value"
    }

    if not required <= columns:
        stop("daily_bars OHLCV schema mismatch")

    return t

def signal_features(con, trades):
    """Use only bars on or before each confirmed_date."""
    data = []
    cache = {}

    statement = """
        SELECT trading_date, open, high, low,
               close, volume, value
        FROM daily_bars
        WHERE symbol = ? AND trading_date <= ?
        ORDER BY trading_date DESC
        LIMIT 22
    """

    for r in trades.itertuples(index=False):
        key = (str(r.symbol), str(r.confirmed_date))

        if key not in cache:
            rows = con.execute(statement, key).fetchall()

            if len(rows) < 21:
                cache[key] = None
            else:
                bars = pd.DataFrame(
                    rows,
                    columns=[
                        "day", "open", "high", "low",
                        "close", "volume", "value"
                    ]
                )

                for c in (
                    "open", "high", "low",
                    "close", "volume", "value"
                ):
                    bars[c] = pd.to_numeric(
                        bars[c], errors="coerce"
                    )

                now = bars.iloc[0]
                past = bars.iloc[1:21]
                previous = bars.iloc[1]

                avg_vol = past.volume.mean()

                if (
                    pd.isna(avg_vol)
                    or avg_vol <= 0
                    or pd.isna(now.value)
                    or pd.isna(now.close)
                    or pd.isna(previous.close)
                    or previous.close <= 0
                ):
                    cache[key] = None
                else:
                    cache[key] = {
                        "turnover": float(now.value),
                        "rvol": float(now.volume / avg_vol),
                        "day_move": float(
                            now.close / previous.close - 1
                        ),
                        "daily_range": float(
                            (now.high - now.low) / now.close
                        ) if now.close > 0 else np.nan,
                    }

        features = cache[key]
        if features is None:
            data.append({
                "event_id": r.event_id,
                "feature_ok": False
            })
        else:
            data.append({
                "event_id": r.event_id,
                "feature_ok": True,
                **features
            })

    f = pd.DataFrame(data)

    if f.event_id.duplicated().any():
        stop("Feature joins are not unique")

    return trades.merge(
        f, on="event_id", how="left",
        validate="one_to_one"
    )

def choose_parameters(train):
    """Tune on training set ONLY; no test outcomes used."""
    usable = train[train.feature_ok].copy()

    if len(usable) < 40:
        print("Training sample too small for parameter tuning")
        return None

    # Turnover thresholds learned only from training.
    turnover_thresholds = sorted(set([
        0,
        float(usable.turnover.quantile(.25)),
        float(usable.turnover.quantile(.50)),
    ]))

    candidates = []

    for turn, rvol, move in itertools.product(
        turnover_thresholds,
        (0.0, 1.0, 1.2),
        (0.0, 0.005, 0.01)
    ):
        selected = usable[
            (usable.turnover >= turn)
            & (usable.rvol >= rvol)
            & (
                (
                    usable.direction.eq("UP")
                    & (usable.day_move >= move)
                )
                |
                (
                    usable.direction.eq("DOWN")
                    & (usable.day_move <= -move)
                )
            )
        ]

        selected = nonoverlap(selected)

        result = metrics(selected)

        if result is None or result["n"] < 40:
            continue

        # Score positive expectancy with a sample-size
        # penalty. Win rate alone is NOT optimized.
        score = (
            result["mean"]
            - 1.0 / math.sqrt(result["n"])
        )

        candidates.append((
            score, turn, rvol, move, result
        ))

    if not candidates:
        return None

    return max(candidates, key=lambda x: x[0])

def select_strategy(data, turn, rvol, move):
    chosen = data[
        data.feature_ok
        & (data.turnover >= turn)
        & (data.rvol >= rvol)
        & (
            (
                data.direction.eq("UP")
                & (data.day_move >= move)
            )
            |
            (
                data.direction.eq("DOWN")
                & (data.day_move <= -move)
            )
        )
    ].copy()

    return nonoverlap(chosen)

def main():
    print("=" * 71)
    print("SMARTSIGNAL STRATEGY RESEARCH V2.0")
    print("READ-ONLY SQLITE | NO SSI | NO PRODUCTION WRITES")
    print("=" * 71)

    with db_connect() as con:
        trades = load_data(con)

        print("\nORIGINAL D7 BASELINE")
        show("All directions / original fee", trades, 0.0)
        show("All directions / +0.20% cost", trades, 0.20)

        print("\nBY DIRECTION (ORIGINAL D7)")
        for direction in ("UP", "DOWN"):
            subset = trades[
                trades.direction.eq(direction)
            ]
            show(direction + " / original fee", subset, 0.0)
            show(direction + " / +0.20% cost", subset, 0.20)

        print("\nEXISTING-TRADE OVERLAP")
        independent = nonoverlap(trades)
        print("Original trades:", len(trades))
        print("Non-overlapping trades:", len(independent))
        print("Removed overlapping:", len(trades) - len(independent))

        print("\nEXTRACTING AS-OF SIGNAL FEATURES...")
        trades = signal_features(con, trades)

    missing = int((~trades.feature_ok).sum())
    print("Feature-eligible trades:", len(trades) - missing)
    print("Missing 20-session history:", missing)

    # Time split by confirmed signal date.
    days = sorted(trades.confirmed_date.unique())

    if len(days) < 20:
        stop("Not enough distinct signal dates for OOS split")

    split_day = days[int(len(days) * .70)]
    train = trades[
        trades.confirmed_date < split_day
    ].copy()

    test = trades[
        trades.confirmed_date >= split_day
    ].copy()

    # Purge training labels that cross into test period.
    train = train[train.exit_date < split_day].copy()

    print("\nTIME SPLIT")
    print("OOS start:", split_day)
    print("Train trades after purge:", len(train))
    print("OOS test trades:", len(test))
    print("OOS period:", test.confirmed_date.min(),
          "to", test.confirmed_date.max())

    if len(train) < 50 or len(test) < 20:
        stop("Insufficient train/test trades")

    best = choose_parameters(train)

    if best is None:
        print(
            "\nNO QUALIFYING STRATEGY: "
            "Not enough training data after filters."
        )
        print("DATABASE: UNCHANGED")
        return

    _, turn, rvol, move, train_metrics = best

    print("\nSELECTED ON TRAINING DATA ONLY")
    print("Minimum turnover (DB units):", round(turn, 2))
    print("Minimum signal RVOL:", rvol)
    print("Minimum aligned daily move:", f"{move:.2%}")

    train_selected = select_strategy(
        train, turn, rvol, move
    )
    test_selected = select_strategy(
        test, turn, rvol, move
    )

    print("\nTRAINING RESULTS (+0.20% extra costs)")
    show("D7 baseline train", train)
    show("V2 filtered train", train_selected)

    print("\nOUT-OF-SAMPLE RESULTS (+0.20% extra costs)")
    show("D7 baseline OOS", test)
    show("V2 filtered OOS", test_selected)

    print("\nLONG-ONLY OUT-OF-SAMPLE")
    show(
        "D7 UP baseline",
        test[test.direction.eq("UP")]
    )
    show(
        "V2 UP filtered",
        test_selected[test_selected.direction.eq("UP")]
    )

    print("\nDIRECTIONAL SHORT IS HYPOTHETICAL")
    show(
        "V2 DOWN filtered",
        test_selected[test_selected.direction.eq("DOWN")]
    )

    result = metrics(test_selected)

    print("\nRESEARCH VERDICT")
    if result is None or result["n"] < 20:
        print("INCONCLUSIVE: OOS sample too small")
    elif result["wr"] >= 50 and result["mean"] > 0:
        print(
            "PROMISING OOS RESULT, NOT VALIDATED FOR "
            "PRODUCTION. Needs walk-forward, execution "
            "constraints and independent testing."
        )
    else:
        print(
            "TARGET NOT VERIFIED: Do not claim "
            "50% profitable win rate."
        )

    print("\nLIMITATIONS:")
    print(
        "- No adaptive stop/target re-simulation yet"
    )
    print(
        "- This filters completed D7 trades, "
        "not rejected D6 signals"
    )
    print(
        "- Retrospective D7 contains T+2/short/"
        "execution assumptions"
    )
    print(
        "- One OOS split is screening, not full walk-forward"
    )
    print("DATABASE: UNCHANGED")
    print("APP SOURCE: UNCHANGED")

if __name__ == "__main__":
    main()