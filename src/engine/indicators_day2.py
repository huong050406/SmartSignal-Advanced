"""SmartSignal - Day 2: chi bao, pivots, phan ky (1D).
Dat file vao SmartSignal_Setup/scripts/day2_indicators.py.
Chay: python -m scripts.day2_indicators
Chi doc daily_bars; ghi daily_indicators, pivot_events, divergence_events.
"""
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "data" / "smartsignal.db"
REPORT_DIR = PROJECT_DIR / "data" / "reports"
PIVOT_LEFT = 3
PIVOT_RIGHT = 3
MAX_PIVOT_GAP = 60  # so phien giua hai pivot lien tiep


def wilder_average(values, period=14):
    """Khoi tao bang SMA cua period gia tri dau; tiep theo Wilder smoothing."""
    a = np.asarray(values, dtype=float)
    out = np.full(len(a), np.nan)
    if len(a) < period:
        return out
    first = a[:period]
    if not np.all(np.isfinite(first)):
        return out
    out[period - 1] = first.mean()
    for i in range(period, len(a)):
        if np.isfinite(a[i]):
            out[i] = (out[i - 1] * (period - 1) + a[i]) / period
    return out


def rsi_wilder(close, period=14):
    close = np.asarray(close, dtype=float)
    diff = np.diff(close)  # RSI14 bat dau tu phien thu 15 (14 bien dong)
    if len(diff) < period:
        return np.full(len(close), np.nan)
    gains = np.maximum(diff, 0)
    losses = np.maximum(-diff, 0)
    avg_gain = wilder_average(gains, period)
    avg_loss = wilder_average(losses, period)
    rsi = np.full(len(close), np.nan)
    for j in range(period - 1, len(diff)):
        g, l = avg_gain[j], avg_loss[j]
        if not (np.isfinite(g) and np.isfinite(l)):
            continue
        if l == 0 and g == 0:
            val = 50.0  # gia di ngang tuyet doi
        elif l == 0:
            val = 100.0  # chi tang, khong giam
        elif g == 0:
            val = 0.0  # chi giam, khong tang
        else:
            rs = g / l
            val = 100.0 - 100.0 / (1.0 + rs)
        rsi[j + 1] = val
    return rsi


def indicators(g):
    g = g.sort_values("trading_date").copy().reset_index(drop=True)
    close = g["close"].astype(float)
    high = g["high"].astype(float)
    low = g["low"].astype(float)
    volume = g["volume"].astype(float)
    # EMA nhan gia dau bang SMA cua N phien, khong sinh gia tri khi chua du N phien
    def seeded_ema(series, span):
        a = np.asarray(series, dtype=float)
        result = np.full(len(a), np.nan)
        finite_idx = np.flatnonzero(np.isfinite(a))
        if len(finite_idx) < span:
            return pd.Series(result)
        # Dung doan lien tuc tu gia tri hop le dau tien
        start = int(finite_idx[0]); first_window = a[start:start+span]
        if len(first_window) < span or not np.isfinite(first_window).all():
            return pd.Series(result)
        first_i = start + span - 1
        result[first_i] = first_window.mean()
        alpha = 2.0 / (span + 1.0)
        for i in range(first_i + 1, len(a)):
            if np.isfinite(a[i]):
                result[i] = alpha * a[i] + (1 - alpha) * result[i-1]
        return pd.Series(result)
    g["ema20"] = seeded_ema(close, 20)
    g["ema50"] = seeded_ema(close, 50)
    g["rsi14"] = rsi_wilder(close.to_numpy(), 14)
    ema12 = seeded_ema(close, 12)
    ema26 = seeded_ema(close, 26)
    g["macd"] = ema12 - ema26
    g["macd_signal"] = seeded_ema(g["macd"], 9)
    g["macd_hist"] = g["macd"] - g["macd_signal"]
    # RVOL dung 20 phien truoc, tranh tu lay volume hien tai lam mau so
    vol_ma20_prior = volume.shift(1).rolling(20, min_periods=20).mean()
    g["rvol20"] = np.where(vol_ma20_prior > 0, volume / vol_ma20_prior, np.nan)
    prev_close = close.shift(1)
    tr = pd.concat([(high-low), (high-prev_close).abs(), (low-prev_close).abs()], axis=1).max(axis=1)
    g["atr14"] = wilder_average(tr.to_numpy(), 14)
    return g


def detect_pivots(g):
    """Pivot chi biet tai date i + PIVOT_RIGHT; dung so sanh strict de tranh flat top/bottom."""
    out = []
    for i in range(PIVOT_LEFT, len(g)-PIVOT_RIGHT):
        for direction, column in [("HIGH", "high"), ("LOW", "low")]:
            value = float(g.at[i, column])
            left = g.loc[i-PIVOT_LEFT:i-1, column].to_numpy(dtype=float)
            right = g.loc[i+1:i+PIVOT_RIGHT, column].to_numpy(dtype=float)
            ok = (value > max(left.max(), right.max())) if direction == "HIGH" else (value < min(left.min(), right.min()))
            if ok:
                out.append({"symbol": g.at[i,"symbol"], "pivot_date": g.at[i,"trading_date"],
                            "confirmed_date": g.at[i+PIVOT_RIGHT,"trading_date"],
                            "pivot_idx": i, "direction": direction, "price": value,
                            "rsi14": float(g.at[i,"rsi14"]) if pd.notna(g.at[i,"rsi14"]) else None,
                            "macd": float(g.at[i,"macd"]) if pd.notna(g.at[i,"macd"]) else None})
    return out


def detect_divergences(pivots):
    """Phan ky thuong giua 2 pivot cung loai gan nhat (khong suy ra xac suat)."""
    out = []
    for direction in ("HIGH", "LOW"):
        ps = [p for p in pivots if p["direction"] == direction]
        for a, b in zip(ps[:-1], ps[1:]):
            if b["pivot_idx"] - a["pivot_idx"] > MAX_PIVOT_GAP:
                continue
            if direction == "LOW":
                price_condition = b["price"] < a["price"]  # lower low
                label = "BULLISH_REGULAR"
            else:
                price_condition = b["price"] > a["price"]  # higher high
                label = "BEARISH_REGULAR"
            if not price_condition:
                continue
            for name in ("rsi14", "macd"):
                v1, v2 = a[name], b[name]
                if v1 is None or v2 is None:
                    continue
                oscillator_condition = (v2 > v1) if direction == "LOW" else (v2 < v1)
                if oscillator_condition:
                    out.append({"symbol": b["symbol"], "indicator": "RSI14" if name=="rsi14" else "MACD",
                                "divergence_type": label, "pivot1_date": a["pivot_date"],
                                "pivot2_date": b["pivot_date"], "confirmed_date": b["confirmed_date"],
                                "price1": a["price"], "price2": b["price"],
                                "indicator1": v1, "indicator2": v2})
    return out


def dbnum(x):
    return None if pd.isna(x) or not np.isfinite(float(x)) else float(x)


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Khong thay SQLite: {DB_PATH}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    try:
        tables = {x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "daily_bars" not in tables:
            raise ValueError("Khong co bang daily_bars. Can hoan thanh Ngay 1 truoc.")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS daily_indicators (
            symbol TEXT NOT NULL, trading_date TEXT NOT NULL,
            ema20 REAL, ema50 REAL, rsi14 REAL,
            macd REAL, macd_signal REAL, macd_hist REAL,
            rvol20 REAL, atr14 REAL,
            PRIMARY KEY(symbol, trading_date)
        );
        CREATE TABLE IF NOT EXISTS pivot_events (
            symbol TEXT NOT NULL, pivot_date TEXT NOT NULL, direction TEXT NOT NULL,
            confirmed_date TEXT NOT NULL, price REAL NOT NULL, rsi14 REAL, macd REAL,
            PRIMARY KEY(symbol, pivot_date, direction)
        );
        CREATE TABLE IF NOT EXISTS divergence_events (
            symbol TEXT NOT NULL, indicator TEXT NOT NULL, divergence_type TEXT NOT NULL,
            pivot1_date TEXT NOT NULL, pivot2_date TEXT NOT NULL,
            confirmed_date TEXT NOT NULL, price1 REAL, price2 REAL,
            indicator1 REAL, indicator2 REAL,
            PRIMARY KEY(symbol, indicator, divergence_type, pivot1_date, pivot2_date)
        );
        CREATE INDEX IF NOT EXISTS idx_divergence_confirmed ON divergence_events(symbol, confirmed_date);
        CREATE INDEX IF NOT EXISTS idx_pivot_confirmed ON pivot_events(symbol, confirmed_date);
        """)
        from pipeline.daily_pipeline import ACTIVE_UNIVERSE

        selected = tuple(ACTIVE_UNIVERSE)

        if len(selected) != 300 or len(set(selected)) != 300:
            raise ValueError("Invalid active universe")

        marks = ",".join("?" for _ in selected)

        df = pd.read_sql_query(
            "SELECT symbol, trading_date, open, high, low, close, volume "
            "FROM daily_bars WHERE symbol IN (" + marks + ") "
            "ORDER BY symbol, trading_date",
            con, params=selected
        )

        missing = set(selected) - set(df["symbol"])

        if missing:
            raise ValueError(
                "Missing stocks: " + ", ".join(sorted(missing))
            )

        print("D2 ACTIVE UNIVERSE:", len(selected))
        if df.empty:
            raise ValueError("daily_bars dang trong")
        if df.duplicated(["symbol","trading_date"]).any():
            raise ValueError("Co ngay trung lap trong daily_bars")
        for c in ("open", "high", "low", "close", "volume"):
            df[c] = pd.to_numeric(df[c], errors="raise")
        if (df[["open","high","low","close"]] <= 0).any().any() or df[["open","high","low","close","volume"]].isna().any().any():
            raise ValueError("Du lieu gia hoac volume khong hop le")
        if (df["high"] < df[["open","close","low"]].max(axis=1)).any() or (df["low"] > df[["open","close","high"]].min(axis=1)).any():
            raise ValueError("OHLC khong hop le")
        all_ind = []; all_piv = []; all_div = []; summary = []
        for symbol, group in df.groupby("symbol", sort=True):
            g = indicators(group)
            piv = detect_pivots(g)
            divs = detect_divergences(piv)
            all_ind.extend([(row.symbol, row.trading_date, dbnum(row.ema20), dbnum(row.ema50), dbnum(row.rsi14),
                             dbnum(row.macd), dbnum(row.macd_signal), dbnum(row.macd_hist), dbnum(row.rvol20), dbnum(row.atr14))
                            for row in g.itertuples(index=False)])
            all_piv.extend([(p["symbol"],p["pivot_date"],p["direction"],p["confirmed_date"],p["price"],p["rsi14"],p["macd"]) for p in piv])
            all_div.extend([(d["symbol"],d["indicator"],d["divergence_type"],d["pivot1_date"],d["pivot2_date"],d["confirmed_date"],d["price1"],d["price2"],d["indicator1"],d["indicator2"]) for d in divs])
            summary.append({"symbol":symbol,"bars":len(g),"rsi_non_null":int(g["rsi14"].notna().sum()),
                            "macd_signal_non_null":int(g["macd_signal"].notna().sum()),
                            "pivots":len(piv),"divergences":len(divs),
                            "bullish":sum(d["divergence_type"]=="BULLISH_REGULAR" for d in divs),
                            "bearish":sum(d["divergence_type"]=="BEARISH_REGULAR" for d in divs)})
        # Xoa bang phat sinh trong transaction, de lan chay sau khong con tin hieu cu.
        with con:
            con.execute("DELETE FROM daily_indicators WHERE symbol IN (" + marks + ")", selected)
            con.execute("DELETE FROM pivot_events WHERE symbol IN (" + marks + ")", selected)
            con.execute("DELETE FROM divergence_events WHERE symbol IN (" + marks + ")", selected)
            con.executemany("INSERT INTO daily_indicators VALUES (?,?,?,?,?,?,?,?,?,?)", all_ind)
            con.executemany("INSERT INTO pivot_events VALUES (?,?,?,?,?,?,?)", all_piv)
            con.executemany("INSERT INTO divergence_events VALUES (?,?,?,?,?,?,?,?,?,?)", all_div)
        summary_df = pd.DataFrame(summary)
        summary_df.to_csv(REPORT_DIR / "day2_indicators_summary.csv", index=False, encoding="utf-8-sig")
        pd.read_sql_query(
            "SELECT * FROM divergence_events WHERE symbol IN ("
            + marks + ") ORDER BY confirmed_date DESC",
            con, params=selected
        ).to_csv(REPORT_DIR / "day2_divergences.csv", index=False, encoding="utf-8-sig")
        pd.read_sql_query("SELECT b.trading_date, b.close, i.* FROM daily_bars b JOIN daily_indicators i ON b.symbol=i.symbol AND b.trading_date=i.trading_date WHERE b.symbol='FPT' ORDER BY b.trading_date DESC LIMIT 15", con).to_csv(REPORT_DIR / "day2_fpt_last15.csv", index=False, encoding="utf-8-sig")
        print("\nSMARTSIGNAL - DAY 2")
        print("Ma co phieu:",len(summary),"| Chi bao:",len(all_ind),"| Pivots:",len(all_piv),"| Phan ky:",len(all_div))
        print(summary_df.to_string(index=False))
        print("\nBao cao:", REPORT_DIR)
        print("Bang SQLite: daily_indicators, pivot_events, divergence_events")
        print("Luu y: Phan ky chi la tin hieu ky thuat, chua phai lenh giao dich; du lieu gia dieu chinh chua duoc xac minh.")
    finally:
        con.close()


if __name__ == "__main__":
    main()
