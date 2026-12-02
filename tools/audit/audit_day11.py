from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from collections import Counter

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "src" / "data" / "smartsignal.db"
REPORT = ROOT / "src" / "data" / "reports"

VERSION = "day11_frozen_strategy_wf_v1"
TEST_YEARS = [2024, 2025, 2026]
MIN_PATTERN_N = 5


def load_data():
    if not DB.is_file():
        raise FileNotFoundError(DB)

    uri = f"file:{DB.resolve().as_posix()}?mode=ro"

    with sqlite3.connect(uri, uri=True) as con:
        con.row_factory = sqlite3.Row

        integrity = con.execute("PRAGMA quick_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity failed: {integrity}")

        rows = con.execute("""
            SELECT
                event_id, symbol, pattern, category, direction,
                entry_date, exit_date, net_return_pct,
                r_multiple, exit_reason, historical_d6_decision,
                model_version
            FROM trade_lab_day7
            ORDER BY entry_date, event_id
        """).fetchall()

    df = pd.DataFrame([dict(r) for r in rows])

    if df.empty:
        raise ValueError("D7 trade table is empty")

    return df


def metrics(df):
    if df.empty:
        return {
            "trades": 0,
            "stocks": 0,
            "win_rate_pct": None,
            "avg_return_pct": None,
            "median_return_pct": None,
            "expectancy_pct": None,
            "profit_factor": None,
        }

    returns = pd.to_numeric(
        df["net_return_pct"], errors="coerce"
    ).dropna()

    if len(returns) != len(df):
        raise ValueError("Missing or invalid net returns")

    gains = returns[returns > 0].sum()
    losses = abs(returns[returns < 0].sum())

    pf = gains / losses if losses > 0 else (
        None if gains == 0 else "INF"
    )

    return {
        "trades": int(len(df)),
        "stocks": int(df["symbol"].nunique()),
        "win_rate_pct": round((returns > 0).mean() * 100, 2),
        "avg_return_pct": round(returns.mean(), 4),
        "median_return_pct": round(returns.median(), 4),
        "expectancy_pct": round(returns.mean(), 4),
        "profit_factor": round(pf, 4) if isinstance(pf, float) else pf,
        "best_trade_pct": round(returns.max(), 4),
        "worst_trade_pct": round(returns.min(), 4),
    }


def validate(df):
    errors = []
    warnings = []

    required = [
        "event_id", "symbol", "pattern", "category",
        "direction", "entry_date", "exit_date",
        "net_return_pct", "model_version"
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        return ["Missing columns: " + str(missing)], warnings

    if df["event_id"].duplicated().any():
        errors.append("Duplicate event_id")

    if df[required].isna().any().any():
        errors.append("Missing required values")

    if not df["direction"].isin(["UP", "DOWN"]).all():
        errors.append("Invalid trade direction")

    if not df["category"].eq("S8").all():
        errors.append("Unexpected pattern category")

    if not df["model_version"].eq(
        "day7_event_backtest_v1"
    ).all():
        errors.append("Unexpected D7 model version")

    if not pd.to_numeric(
        df["net_return_pct"], errors="coerce"
    ).notna().all():
        errors.append("Invalid net return")

    entry = pd.to_datetime(df["entry_date"], errors="coerce")
    exit_ = pd.to_datetime(df["exit_date"], errors="coerce")

    if entry.isna().any() or exit_.isna().any():
        errors.append("Invalid trade dates")
    elif (exit_ < entry).any():
        errors.append("Exit before entry")

    if len(df) < 100:
        warnings.append(
            "Small sample: confidence in OOS performance is limited"
        )

    if df["symbol"].nunique() < 20:
        warnings.append("Limited stock diversity")

    return errors, warnings


def build_walkforward(df):
    df = df.copy()
    df["year"] = pd.to_datetime(
        df["entry_date"]
    ).dt.year

    results = []

    for year in TEST_YEARS:
        train = df[df["year"] < year]
        test = df[df["year"] == year]

        if train.empty or test.empty:
            results.append({
                "fold": f"WF{len(results)+1}",
                "test_year": year,
                "status": "INSUFFICIENT_DATA",
                "train": metrics(train),
                "test": metrics(test),
            })
            continue

        results.append({
            "fold": f"WF{len(results)+1}",
            "test_year": year,
            "train_period": f"2023-{year-1}",
            "test_period": str(year),
            "status": "EVALUATED",
            "train": metrics(train),
            "test": metrics(test),
        })

    return results


def group_metrics(df, columns, minimum_n=MIN_PATTERN_N):
    output = []

    for keys, group in df.groupby(columns):
        if not isinstance(keys, tuple):
            keys = (keys,)

        if len(group) < minimum_n:
            continue

        row = dict(zip(columns, keys))
        row.update(metrics(group))
        output.append(row)

    return output


def run_self_tests():
    sample = pd.DataFrame({
        "symbol": ["A", "B", "C", "D"],
        "net_return_pct": [10.0, -5.0, 5.0, -2.0],
    })

    result = metrics(sample)

    assert result["trades"] == 4
    assert result["stocks"] == 4
    assert result["win_rate_pct"] == 50.0
    assert result["profit_factor"] == 2.1429
    assert metrics(sample.iloc[0:0])["trades"] == 0

    print("D11 INTERNAL TESTS: 5/5 PASS")


def main():
    print("=" * 60)
    print("SMARTSIGNAL D11 - WALK-FORWARD VALIDATION")
    print("=" * 60)

    run_self_tests()

    df = load_data()

    errors, warnings = validate(df)

    if errors:
        raise RuntimeError("\n".join(errors))

    df["year"] = pd.to_datetime(
        df["entry_date"]
    ).dt.year

    yearly = []

    for year, group in df.groupby("year"):
        row = {"year": int(year)}
        row.update(metrics(group))
        yearly.append(row)

    folds = build_walkforward(df)

    pattern = group_metrics(df, ["pattern"])
    direction = group_metrics(df, ["direction"])
    pattern_direction = group_metrics(
        df, ["pattern", "direction"]
    )

    # All folds must have both historical and OOS observations.
    incomplete = [
        f for f in folds
        if f["status"] != "EVALUATED"
    ]

    if incomplete:
        warnings.append("One or more folds lack sufficient data")

    result = {
        "version": VERSION,
        "method": "FROZEN_STRATEGY_EXPANDING_WINDOW",
        "database": "READ ONLY",
        "total_trades": int(len(df)),
        "unique_stocks": int(df["symbol"].nunique()),
        "unique_events": int(df["event_id"].nunique()),
        "date_range": {
            "first_entry": str(df["entry_date"].min()),
            "last_entry": str(df["entry_date"].max()),
        },
        "overall": metrics(df),
        "yearly": yearly,
        "walkforward_folds": folds,
        "pattern_stability": pattern,
        "direction_stability": direction,
        "pattern_direction_stability": pattern_direction,
        "warnings": warnings,
        "errors": errors,
        "status": "PASS" if not errors and not incomplete else "REVIEW",
        "limitations": [
            "Only 55 historical D7 trades are available.",
            "2023 is the warm-up period, not an OOS fold.",
            "Strategy parameters remain frozen.",
            "No parameter fitting or optimization is performed.",
            "Metrics are trade-level, not portfolio-weighted.",
            "Results do not establish live trading profitability.",
        ],
    }

    REPORT.mkdir(parents=True, exist_ok=True)

    (REPORT / "day11_walkforward.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    pd.DataFrame(yearly).to_csv(
        REPORT / "day11_yearly_metrics.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame([
        {
            "fold": f["fold"],
            "test_year": f["test_year"],
            "train_trades": f["train"]["trades"],
            "train_avg_return": f["train"]["avg_return_pct"],
            "train_win_rate": f["train"]["win_rate_pct"],
            "train_pf": f["train"]["profit_factor"],
            "test_trades": f["test"]["trades"],
            "test_avg_return": f["test"]["avg_return_pct"],
            "test_win_rate": f["test"]["win_rate_pct"],
            "test_pf": f["test"]["profit_factor"],
            "status": f["status"],
        }
        for f in folds
    ]).to_csv(
        REPORT / "day11_fold_metrics.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(pattern).to_csv(
        REPORT / "day11_pattern_stability.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(direction).to_csv(
        REPORT / "day11_direction_stability.csv",
        index=False, encoding="utf-8-sig"
    )

    pd.DataFrame(pattern_direction).to_csv(
        REPORT / "day11_pattern_direction.csv",
        index=False, encoding="utf-8-sig"
    )

    lines = [
        "# SMARTSIGNAL D11 - WALK-FORWARD VALIDATION",
        "",
        f"**Version:** {VERSION}",
        f"**Status:** {result['status']}",
        "**Database:** READ ONLY",
        "",
        "## Overall",
        "",
        f"- Trades: {len(df)}",
        f"- Stocks: {df.symbol.nunique()}",
        f"- Win rate: {result['overall']['win_rate_pct']}%",
        f"- Average return: {result['overall']['avg_return_pct']}%",
        f"- Profit factor: {result['overall']['profit_factor']}",
        "",
        "## Expanding-window folds",
        "",
        "| Fold | Train trades | Test trades | Test Win rate | Test Avg | Test PF |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for f in folds:
        tr = f["train"]
        te = f["test"]
        lines.append(
            f"| {f['fold']} | {tr['trades']} | {te['trades']} "
            f"| {te['win_rate_pct']}% | {te['avg_return_pct']} "
            f"| {te['profit_factor']} |"
        )

    lines += [
        "",
        "## Warnings",
        "",
        *[f"- {w}" for w in warnings],
        "",
        "## Limitations",
        "",
        *[f"- {x}" for x in result["limitations"]],
        "",
        "PASS indicates data and calculation integrity, not strategy profitability.",
    ]

    (REPORT / "day11_walkforward.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    print("\n===== D11 OVERALL =====")
    print(json.dumps(result["overall"], indent=2))

    print("\n===== D11 WALK-FORWARD FOLDS =====")

    for f in folds:
        print("\n", f["fold"], "| TEST YEAR:", f["test_year"])
        print("TRAIN:", f["train"])
        print("TEST :", f["test"])

    print("\n===== D11 STATUS =====")
    print("Trades:", len(df))
    print("Stocks:", df.symbol.nunique())
    print("Warnings:", len(warnings))
    print("Errors:", len(errors))
    print("STATUS:", result["status"])
    print("DATABASE: READ ONLY")
    print("REPORT:", REPORT)

    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
