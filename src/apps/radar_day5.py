
from pathlib import Path
import sqlite3
import pandas as pd

DB = Path(__file__).resolve().parent.parent / "data" / "smartsignal.db"

VN = {
    "DOUBLE_TOP": "Hai đỉnh",
    "DOUBLE_BOTTOM": "Hai đáy",
    "TRIPLE_TOP": "Ba đỉnh",
    "TRIPLE_BOTTOM": "Ba đáy",
    "HEAD_SHOULDERS": "Vai – Đầu – Vai",
    "INVERSE_HEAD_SHOULDERS": "Vai – Đầu – Vai ngược",
    "ASCENDING_TRIANGLE": "Tam giác hướng lên",
    "DESCENDING_TRIANGLE": "Tam giác hướng xuống",
    "SYMMETRICAL_TRIANGLE": "Tam giác cân",
    "RECTANGLE": "Hình chữ nhật",
    "BULL_FLAG": "Cờ tăng",
    "BEAR_FLAG": "Cờ giảm",
    "BULL_PENNANT": "Cờ đuôi nheo tăng",
    "BEAR_PENNANT": "Cờ đuôi nheo giảm",
    "RISING_WEDGE": "Nêm hướng lên",
    "FALLING_WEDGE": "Nêm hướng xuống",
    "CUP_HANDLE": "Cốc – Tay cầm",
    "ROUNDING_TOP": "Đỉnh vòm",
    "ROUNDING_BOTTOM": "Đáy chén",
    "DOJI": "Nến Doji",
    "HAMMER": "Nến Búa",
    "INVERTED_HAMMER": "Nến Búa ngược",
    "HANGING_MAN": "Nến Người treo cổ",
    "SHOOTING_STAR": "Nến Sao băng",
    "BULLISH_ENGULFING": "Nến nhấn chìm tăng",
    "BEARISH_ENGULFING": "Nến nhấn chìm giảm",
    "BULLISH_HARAMI": "Nến Harami tăng",
    "BEARISH_HARAMI": "Nến Harami giảm",
    "MORNING_STAR": "Nến Sao Mai",
    "EVENING_STAR": "Nến Sao Hôm",
    "PIERCING": "Nến xuyên thấu",
    "DARK_CLOUD_COVER": "Nến mây đen che phủ"
}

STATUS = {
    "FORMING": "Đang hình thành",
    "CANDIDATE": "Chờ xác nhận",
    "CONFIRMED": "Vừa xác nhận",
    "INVALIDATED": "Mất hiệu lực"
}

DURATION = {
    "NGAN_1_20": "Ngắn (1–20)",
    "TRUNG_21_60": "Trung (21–60)",
    "DAI_TREN_60": "Dài (>60)"
}

CONT = {
    "BULL_FLAG", "BEAR_FLAG",
    "BULL_PENNANT", "BEAR_PENNANT",
    "ASCENDING_TRIANGLE", "DESCENDING_TRIANGLE"
}

BOTH = {
    "SYMMETRICAL_TRIANGLE", "RECTANGLE",
    "RISING_WEDGE", "FALLING_WEDGE", "DOJI"
}

def family(pattern):
    if pattern in CONT:
        return "Tiếp diễn"
    if pattern in BOTH:
        return "Lưỡng tính"
    return "Đảo chiều"

def duration(n):
    if n <= 20:
        return "NGAN_1_20"
    if n <= 60:
        return "TRUNG_21_60"
    return "DAI_TREN_60"

def read_all(db=DB, symbols=None):
    if not Path(db).exists():
        raise FileNotFoundError(f"Chưa có database: {db}")

    uri = f"file:{Path(db).resolve().as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)

    selected = None

    if symbols is not None:
        selected = tuple(dict.fromkeys(symbols))

        if not selected:
            raise ValueError("Empty stock universe")

    def read_table(table, order=None):
        sql = "SELECT * FROM " + table
        params = ()

        if selected is not None:
            marks = ",".join("?" for _ in selected)
            params = selected

            if table == "pattern_status_history":
                sql += (
                    " WHERE event_id IN ("
                    "SELECT event_id FROM pattern_events "
                    "WHERE symbol IN (" + marks + "))"
                )
            else:
                sql += " WHERE symbol IN (" + marks + ")"

        if order:
            sql += " ORDER BY " + order

        return pd.read_sql_query(sql, con, params=params)

    try:
        tables = {
            r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        required = {
            "daily_bars", "daily_indicators",
            "pivot_events", "divergence_events",
            "pattern_events", "pattern_status_history"
        }

        if not required <= tables:
            raise ValueError(f"Thiếu bảng D1–D3: {required - tables}")

        bars = read_table('daily_bars', 'symbol,trading_date')
        ind = read_table('daily_indicators', 'symbol,trading_date')
        piv = read_table('pivot_events', 'symbol,confirmed_date')
        div = read_table('divergence_events', 'symbol,confirmed_date')
        events = read_table('pattern_events', None)
        hist = read_table('pattern_status_history', 'status_date,sequence')

        if "academy_evaluations" in tables:
            ac = read_table('academy_evaluations', None)
        else:
            ac = pd.DataFrame()

        snaps = (
            con.execute("SELECT COUNT(*) FROM market_snapshots").fetchone()[0]
            if "market_snapshots" in tables else 0
        )
    finally:
        con.close()

    if selected is not None:
        missing = set(selected) - set(bars.symbol)

        if missing:
            raise ValueError(
                "Missing stocks: " + ", ".join(sorted(missing))
            )

    if bars.empty:
        raise ValueError("daily_bars rỗng")

    for c in ["open", "high", "low", "close", "volume"]:
        bars[c] = pd.to_numeric(bars[c], errors="coerce")

    for c in [
        "ema20", "ema50", "rsi14", "macd",
        "macd_signal", "macd_hist", "rvol20", "atr14"
    ]:
        if c in ind.columns:
            ind[c] = pd.to_numeric(ind[c], errors="coerce")

    return bars, ind, piv, div, events, hist, ac, snaps

def make_provisional(symbol, g, p, asof, lookback=55):
    # Chỉ sử dụng giá và pivot đã xác nhận tại ngày quét
    g = g[g.trading_date <= asof].reset_index(drop=True)

    if len(g) < 16:
        return []

    ix = {d: i for i, d in enumerate(g.trading_date)}

    p = p[
        (p.symbol == symbol) &
        (p.confirmed_date <= asof) &
        (p.pivot_date <= asof)
    ].copy()

    p = p[p.pivot_date.isin(ix)].sort_values("pivot_date")
    recent = p.tail(18).to_dict("records")

    if not recent:
        return []

    latest = len(g) - 1
    close = float(g.at[latest, "close"])
    results = []

    def add(kind, state, a, b, up, down):
        n = latest - ix[a] + 1

        results.append({
            "event_id": f"PROV_{symbol}_{kind}_{a}_{state}",
            "symbol": symbol,
            "pattern": kind,
            "category": "S8",
            "start_date": a,
            "end_date": b,
            "available_date": asof,
            "status_date": asof,
            "latest_status": state,
            "direction": "DOWN" if "TOP" in kind else "UP",
            "upper_level": up,
            "lower_level": down,
            "attributes_json": "{}",
            "detector_version": "day5_provisional_v1",
            "note": "Ứng viên sơ bộ, chưa xác nhận breakout",
            "duration_sessions": n,
            "duration_group": duration(n),
            "is_provisional": True
        })

    # CANDIDATE: Hai đỉnh/hai đáy đủ pivot nhưng chưa breakout
    for a, b, c in zip(recent, recent[1:], recent[2:]):
        ai = ix[a["pivot_date"]]
        bi = ix[b["pivot_date"]]
        ci = ix[c["pivot_date"]]

        if not (ai < bi < ci):
            continue
        if ci < latest - lookback or ci - ai > 95:
            continue

        if (
            a["direction"] == "HIGH" and
            b["direction"] == "LOW" and
            c["direction"] == "HIGH"
        ):
            p1 = float(a["price"])
            p2 = float(c["price"])
            neck = float(b["price"])

            if (
                abs(p1 - p2) / max(p1, p2) <= 0.055 and
                min(p1, p2) > neck * 1.03
            ):
                future_close = g.iloc[ci + 1:]["close"]

                if future_close.empty or future_close.min() >= neck * 0.997:
                    add(
                        "DOUBLE_TOP", "CANDIDATE",
                        a["pivot_date"], c["pivot_date"],
                        max(p1, p2), neck
                    )

        if (
            a["direction"] == "LOW" and
            b["direction"] == "HIGH" and
            c["direction"] == "LOW"
        ):
            p1 = float(a["price"])
            p2 = float(c["price"])
            neck = float(b["price"])

            if (
                abs(p1 - p2) / max(p1, p2) <= 0.055 and
                neck > max(p1, p2) * 1.03
            ):
                future_close = g.iloc[ci + 1:]["close"]

                if future_close.empty or future_close.max() <= neck * 1.003:
                    add(
                        "DOUBLE_BOTTOM", "CANDIDATE",
                        a["pivot_date"], c["pivot_date"],
                        neck, min(p1, p2)
                    )

    # FORMING: Cấu trúc đang phát triển, chưa đủ pivot thứ ba
    for a, b in zip(recent, recent[1:]):
        ai = ix[a["pivot_date"]]
        bi = ix[b["pivot_date"]]

        if bi < latest - 12 or bi - ai < 3 or latest - bi < 2:
            continue

        if a["direction"] == "HIGH" and b["direction"] == "LOW":
            top = float(a["price"])
            neck = float(b["price"])

            if (
                top > neck * 1.04 and
                neck * 1.01 < close < top * 1.04 and
                close > top * 0.93
            ):
                add(
                    "DOUBLE_TOP", "FORMING",
                    a["pivot_date"], b["pivot_date"], top, neck
                )

        if a["direction"] == "LOW" and b["direction"] == "HIGH":
            low = float(a["price"])
            neck = float(b["price"])

            if (
                neck > low * 1.04 and
                low * 0.96 < close < neck * 0.99 and
                close < low * 1.07
            ):
                add(
                    "DOUBLE_BOTTOM", "FORMING",
                    a["pivot_date"], b["pivot_date"], neck, low
                )

    # Chỉ giữ ứng viên gần nhất của mỗi loại/trạng thái
    keep = {}

    for r in results:
        key = (r["pattern"], r["latest_status"])
        if key not in keep or r["start_date"] > keep[key]["start_date"]:
            keep[key] = r

    return list(keep.values())

def build_radar(
    bars, piv, div, events, hist, ac, asof,
    watch=20, confirm=5, show_invalid=False
):
    days = sorted(bars.loc[
        bars.trading_date <= asof, "trading_date"
    ].unique())

    if not days:
        return pd.DataFrame()

    asof = days[-1]
    cut = days[max(0, len(days) - watch)]
    recent_confirm = days[max(0, len(days) - confirm)]

    # Lấy trạng thái được biết tại ngày quét
    h = hist[hist.status_date <= asof].sort_values(
        ["status_date", "sequence"]
    ).drop_duplicates("event_id", keep="last")

    h = h.rename(columns={
        "status": "state_asof",
        "status_date": "state_date_asof"
    })[
        ["event_id", "state_asof", "state_date_asof"]
    ]

    cand = events[
        (events.available_date <= asof) &
        (events.available_date >= cut)
    ].merge(h, on="event_id", how="left")

    cand = cand[cand.state_asof.notna() & (cand.category == "S8")].copy()

    if not show_invalid:
        cand = cand[cand.state_asof != "INVALIDATED"]

    cand = cand[
        cand.state_asof.isin(["FORMING", "CANDIDATE"]) |
        (
            (cand.state_asof == "CONFIRMED") &
            (cand.state_date_asof >= recent_confirm)
        ) |
        (
            (cand.state_asof == "INVALIDATED") &
            (cand.state_date_asof >= recent_confirm)
        )
    ].copy()

    cand["latest_status"] = cand["state_asof"]
    cand["status_date"] = cand["state_date_asof"]
    cand["is_provisional"] = False

    if (
        not ac.empty and
        {"event_id", "duration_sessions", "duration_group"} <= set(ac.columns)
    ):
        cand = cand.merge(
            ac[["event_id", "duration_sessions", "duration_group"]],
            on="event_id", how="left"
        )
    else:
        cand["duration_sessions"] = pd.NA
        cand["duration_group"] = pd.NA

    bars = bars[bars.symbol.isin(bars.loc[bars.trading_date == asof, "symbol"])].copy()
    cand = cand[cand.symbol.isin(bars.symbol)].copy()
    new_events = []

    for symbol, g in bars[bars.trading_date <= asof].groupby("symbol"):
        new_events.extend(make_provisional(symbol, g, piv, asof))

    if new_events:
        provisional = pd.DataFrame(new_events)

        existing = set(zip(
            cand.symbol, cand.pattern, cand.latest_status
        ))

        mask = [
            (r.symbol, r.pattern, r.latest_status) not in existing
            for r in provisional.itertuples()
        ]

        provisional = provisional[mask]

        if not provisional.empty:
            cand = pd.concat(
                [cand, provisional], ignore_index=True, sort=False
            )

    if cand.empty:
        return cand

    maps = {
        s: {d: i for i, d in enumerate(g.trading_date)}
        for s, g in bars.groupby("symbol")
    }

    for idx, r in cand.iterrows():
        mp = maps.get(r.symbol, {})

        if pd.isna(r.duration_sessions) or pd.isna(r.duration_group):
            if r.start_date in mp and r.status_date in mp:
                n = mp[r.status_date] - mp[r.start_date] + 1
                cand.at[idx, "duration_sessions"] = n
                cand.at[idx, "duration_group"] = duration(n)

    # Phân kỳ chỉ tính khi đã xác nhận tại hoặc trước ngày quét
    divergence = div[
        (div.confirmed_date <= asof) &
        (div.confirmed_date >= cut)
    ].copy()

    cand["rsi_divergence"] = "Không"
    cand["macd_divergence"] = "Không"

    for symbol, g in divergence.groupby("symbol"):
        for indicator, col in [
            ("RSI", "rsi_divergence"),
            ("MACD", "macd_divergence")
        ]:
            x = g[
                g.indicator.str.upper().str.contains(
                    indicator, na=False
                )
            ].sort_values("confirmed_date")

            if not x.empty:
                typ = str(x.iloc[-1]["divergence_type"]).upper()

                if "BULL" in typ:
                    value = "Tăng"
                elif "BEAR" in typ:
                    value = "Giảm"
                else:
                    value = typ

                cand.loc[cand.symbol == symbol, col] = value

    cand["family"] = cand.pattern.map(family)
    cand["name_vn"] = cand.pattern.map(lambda x: VN.get(x, x))
    cand["status_vn"] = cand.latest_status.map(
        lambda x: STATUS.get(x, x)
    )
    cand["duration_vn"] = cand.duration_group.map(
        lambda x: DURATION.get(x, "Không rõ")
    )

    cand["s7_support"] = 0
    candles = events[(events.category == "S7") & (events.available_date <= asof) & (events.available_date >= recent_confirm)]
    candles = candles.merge(h, on="event_id", how="inner")
    keys = set(zip(candles.loc[candles.state_asof == "CONFIRMED", "symbol"], candles.loc[candles.state_asof == "CONFIRMED", "direction"]))
    cand["s7_support"] = [int((r.symbol, r.direction) in keys and r.direction in ("UP", "DOWN")) for r in cand.itertuples()]
    return cand.sort_values(
        ["status_date", "available_date", "symbol"],
        ascending=[False, False, True]
    ).reset_index(drop=True)

if __name__ == "__main__":
    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    bars, ind, piv, div, events, hist, ac, snaps = read_all(
        symbols=ACTIVE_UNIVERSE
    )

    latest = bars.trading_date.max()
    radar = build_radar(
        bars, piv, div, events, hist, ac, latest
    )

    print("\nSMARTSIGNAL - DAY 5")
    print(
        "Last 1D:", latest,
        "| Symbols:", bars.symbol.nunique(),
        "| Radar:", len(radar),
        "| Snapshots separate:", snaps
    )
    print(
        "Statuses:",
        radar.latest_status.value_counts().to_dict()
        if not radar.empty else {}
    )
