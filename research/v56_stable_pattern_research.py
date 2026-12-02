from pathlib import Path
from datetime import datetime
import sqlite3
import pandas as pd
import math

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "smartsignal.db"
OUT = ROOT / "data" / "reports"

def metrics(g):
    x = pd.to_numeric(g["net_return_pct"], errors="coerce").dropna()
    if len(x) == 0:
        return dict(n=0, wr=0, avg=0, pf=0, loss10=0, worst=0)

    gain = x[x > 0].sum()
    loss = -x[x < 0].sum()
    return dict(
        n=len(x),
        wr=(x > 0).mean() * 100,
        avg=x.mean(),
        pf=gain / loss if loss > 0 else (math.inf if gain > 0 else 0),
        loss10=(x <= -10).mean() * 100,
        worst=x.min()
    )

def main():
    print("=" * 72)
    print("SMARTSIGNAL V5.6 - STABLE PATTERN BACKTEST")
    print("=" * 72)

    if not DB.exists():
        raise FileNotFoundError(DB)

    con = sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")

    cols = {r[1] for r in con.execute(
        "PRAGMA table_info(trade_lab_day7)"
    )}

    required = {
        "event_id", "symbol", "pattern", "direction",
        "historical_d6_decision", "confirmed_date",
        "entry_date", "exit_date", "net_return_pct"
    }

    if not required.issubset(cols):
        raise ValueError("Missing columns: " + str(required - cols))

    df = pd.read_sql_query("""
        SELECT *
        FROM trade_lab_day7
        WHERE direction='UP'
          AND historical_d6_decision='MUA'
    """, con)

    con.close()

    if df.empty:
        raise ValueError("No UP/MUA trades.")

    if df.event_id.duplicated().any():
        raise ValueError("Duplicate event_id.")

    df["confirmed_date"] = pd.to_datetime(
        df.confirmed_date, errors="coerce"
    )
    df["entry_date"] = pd.to_datetime(
        df.entry_date, errors="coerce"
    )
    df["exit_date"] = pd.to_datetime(
        df.exit_date, errors="coerce"
    )
    df["net_return_pct"] = pd.to_numeric(
        df.net_return_pct, errors="coerce"
    )
    df = df.dropna(subset=[
        "confirmed_date", "entry_date",
        "exit_date", "net_return_pct"
    ])

    df["year"] = df.confirmed_date.dt.year
    df = df[df.year.between(2022, 2026)].copy()

    # Same-symbol overlap control
    df = df.sort_values(
        ["symbol", "entry_date", "event_id"]
    )

    kept = []
    removed = []
    last_exit = {}

    for _, r in df.iterrows():
        s = r.symbol

        if s in last_exit and r.entry_date <= last_exit[s]:
            removed.append(r.event_id)
        else:
            kept.append(r.event_id)
            last_exit[s] = r.exit_date

    df = df[df.event_id.isin(kept)].copy()

    if df.empty:
        raise ValueError("No trades after overlap control.")

    print("\nCOHORT")
    print("Retained trades:", len(df))
    print("Overlaps removed:", len(removed))
    print("Unique stocks:", df.symbol.nunique())

    rows = []

    for pattern, g in df.groupby("pattern"):

        all_m = metrics(g)
        train = metrics(g[g.year.between(2022, 2024)])
        y25 = metrics(g[g.year == 2025])
        y26 = metrics(g[g.year == 2026])

        # Conservative stability assessment
        train_ok = (
            train["n"] >= 10
            and train["avg"] > 0
            and train["pf"] > 1
        )

        y25_ok = (
            y25["n"] >= 5
            and y25["avg"] > 0
            and y25["pf"] > 1
        )

        y26_ok = (
            y26["n"] >= 5
            and y26["avg"] > 0
            and y26["pf"] > 1
        )

        rows.append({
            "pattern": pattern,
            "all": all_m["n"],
            "WR": all_m["wr"],
            "AVG_NET": all_m["avg"],
            "PF": all_m["pf"],
            "LOSS10": all_m["loss10"],
            "WORST": all_m["worst"],
            "TRAIN_N": train["n"],
            "TRAIN_NET": train["avg"],
            "TRAIN_PF": train["pf"],
            "2025_N": y25["n"],
            "2025_NET": y25["avg"],
            "2025_PF": y25["pf"],
            "2026_N": y26["n"],
            "2026_NET": y26["avg"],
            "2026_PF": y26["pf"],
            "PASS_TRAIN": train_ok,
            "PASS_2025": y25_ok,
            "PASS_2026": y26_ok,
            "STABLE_CANDIDATE": (
                all_m["n"] >= 20
                and train_ok and y25_ok and y26_ok
            )
        })

    result = pd.DataFrame(rows)

    result = result.sort_values(
        ["STABLE_CANDIDATE", "AVG_NET", "PF"],
        ascending=[False, False, False]
    )

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 240)

    print("\n" + "=" * 72)
    print("PATTERN PERFORMANCE COMPARISON")
    print("=" * 72)

    print(result.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    print("\n" + "=" * 72)
    print("TOP RESEARCH CANDIDATES")
    print("=" * 72)

    passed = result[result.STABLE_CANDIDATE]

    if passed.empty:
        print("NO PATTERN PASSES ALL THREE PERIODS.")
        print("Do not promote any strategy.")
    else:
        print(passed.head(5).to_string(index=False))

    # Reference cases
    print("\nREFERENCE: CUP_HANDLE / TRIPLE_BOTTOM")

    for p in ["CUP_HANDLE", "TRIPLE_BOTTOM"]:
        r = result[result.pattern == p]
        if not r.empty:
            print(r.to_string(index=False))

    folder = OUT / (
        "v56_stable_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    folder.mkdir(parents=True, exist_ok=False)

    result.to_csv(
        folder / "pattern_comparison.csv",
        index=False,
        encoding="utf-8-sig"
    )

    df.to_csv(
        folder / "nonoverlap_trades.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\nREPORT:", folder)
    print("DATABASE: READ ONLY")
    print("D3-D8: UNCHANGED")
    print("STREAMLIT: UNCHANGED")
    print("PRODUCTION: UNCHANGED")
    print("SSI: NOT CALLED")

if __name__ == "__main__":
    main()
