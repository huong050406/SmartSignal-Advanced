
from pathlib import Path
import json
import sqlite3
import math
import pandas as pd

from apps.radar_day5 import (
    DB, VN, read_all, build_radar
)

REPORT = DB.parent / "reports"
VERSION = "g23_s8_primary"

BULLISH = {
    "DOUBLE_BOTTOM", "TRIPLE_BOTTOM",
    "INVERSE_HEAD_SHOULDERS", "ROUNDING_BOTTOM",
    "CUP_HANDLE", "BULL_FLAG", "BULL_PENNANT",
    "BULLISH_ENGULFING", "BULLISH_HARAMI",
    "MORNING_STAR", "PIERCING",
    "HAMMER", "INVERTED_HAMMER"
}

BEARISH = {
    "DOUBLE_TOP", "TRIPLE_TOP",
    "HEAD_SHOULDERS", "ROUNDING_TOP",
    "BEAR_FLAG", "BEAR_PENNANT",
    "BEARISH_ENGULFING", "BEARISH_HARAMI",
    "EVENING_STAR", "DARK_CLOUD_COVER",
    "HANGING_MAN", "SHOOTING_STAR"
}

def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None

def pattern_direction(row):
    direction = str(row.get("direction", "")).upper()

    if direction in ("UP", "DOWN"):
        return direction

    kind = str(row["pattern"])

    if kind in BULLISH:
        return "UP"

    if kind in BEARISH:
        return "DOWN"

    return None

def score_one(event, bar, previous, indicator, asof):
    symbol = str(event["symbol"])
    kind = str(event["pattern"])
    status = str(event["latest_status"])
    side = pattern_direction(event)

    bull = 0.0
    bear = 0.0
    reasons = []
    components = []

    def add(group, bullish, bearish, explanation):
        nonlocal bull, bear

        bull += bullish
        bear += bearish

        components.append({
            "group": group,
            "bullish": round(bullish, 2),
            "bearish": round(bearish, 2),
            "explanation": explanation
        })

        reasons.append(explanation)

    # 1. Mau hinh: toi da 25 diem
    pattern_points = {
        "CONFIRMED": 25.0,
        "CANDIDATE": 12.0,
        "FORMING": 6.0
    }.get(status, 0.0)

    if side == "UP":
        add(
            "Mẫu hình", pattern_points, 0,
            f"{VN.get(kind, kind)}: hướng tăng, "
            f"trạng thái {status} (+{pattern_points:g} điểm tăng)"
        )
    elif side == "DOWN":
        add(
            "Mẫu hình", 0, pattern_points,
            f"{VN.get(kind, kind)}: hướng giảm, "
            f"trạng thái {status} (+{pattern_points:g} điểm giảm)"
        )
    else:
        add(
            "Mẫu hình", 0, 0,
            "Mẫu hình chưa xác định được hướng tăng/giảm"
        )

    # 2. Xu huong EMA: toi da 20
    ema20 = number(indicator.get("ema20"))
    ema50 = number(indicator.get("ema50"))
    close = number(bar.get("close"))

    if ema20 is not None and ema50 is not None:
        if ema20 > ema50:
            add(
                "EMA", 20, 0,
                "EMA20 cao hơn EMA50: xu hướng ngắn hạn nghiêng tăng"
            )
        elif ema20 < ema50:
            add(
                "EMA", 0, 20,
                "EMA20 thấp hơn EMA50: xu hướng ngắn hạn nghiêng giảm"
            )
        else:
            add("EMA", 0, 0, "EMA20 bằng EMA50")
    else:
        add("EMA", 0, 0, "Chưa đủ dữ liệu EMA20/50")

    # 3. RSI: toi da 15
    rsi = number(indicator.get("rsi14"))

    if rsi is None:
        add("RSI", 0, 0, "Chưa đủ dữ liệu RSI14")
    elif 55 <= rsi <= 70:
        add("RSI", 15, 0, f"RSI = {rsi:.1f}, động lượng tăng")
    elif 30 <= rsi <= 45:
        add("RSI", 0, 15, f"RSI = {rsi:.1f}, động lượng giảm")
    elif rsi < 30:
        add(
            "RSI", 7, 0,
            f"RSI = {rsi:.1f}, vùng quá bán; chỉ cộng điểm thận trọng"
        )
    elif rsi > 70:
        add(
            "RSI", 0, 7,
            f"RSI = {rsi:.1f}, vùng quá mua; chỉ cộng điểm thận trọng"
        )
    else:
        add("RSI", 0, 0, f"RSI = {rsi:.1f}, vùng trung tính")

    # 4. MACD: toi da 15
    macd = number(indicator.get("macd"))
    signal = number(indicator.get("macd_signal"))
    hist = number(indicator.get("macd_hist"))

    if macd is None or signal is None or hist is None:
        add("MACD", 0, 0, "Chưa đủ dữ liệu MACD")
    elif macd > signal and hist > 0:
        add("MACD", 15, 0, "MACD cao hơn Signal, histogram dương")
    elif macd < signal and hist < 0:
        add("MACD", 0, 15, "MACD thấp hơn Signal, histogram âm")
    else:
        add("MACD", 0, 0, "MACD chưa cho tín hiệu đồng thuận")

    # 5. RVOL: toi da 10, can huong nen gia
    rvol = number(indicator.get("rvol20"))
    previous_close = (
        number(previous.get("close"))
        if previous is not None else None
    )

    if (
        close is not None and previous_close is not None
        and rvol is not None and rvol >= 1.2
    ):
        if close > previous_close:
            add(
                "Khối lượng", 10, 0,
                f"RVOL = {rvol:.2f}, phiên tăng kèm khối lượng cao"
            )
        elif close < previous_close:
            add(
                "Khối lượng", 0, 10,
                f"RVOL = {rvol:.2f}, phiên giảm kèm khối lượng cao"
            )
        else:
            add(
                "Khối lượng", 0, 0,
                "Khối lượng tăng nhưng giá đóng cửa không đổi"
            )
    else:
        add(
            "Khối lượng", 0, 0,
            "RVOL không đạt 1,2 hoặc thiếu dữ liệu"
        )

    # 6. Phan ky: moi chi bao toi da 7,5
    for col, label in [
        ("rsi_divergence", "RSI"),
        ("macd_divergence", "MACD")
    ]:
        value = str(event.get(col, "Không"))

        if value == "Tăng":
            add(
                f"Phân kỳ {label}", 7.5, 0,
                f"Có phân kỳ tăng {label} đã xác nhận trong cửa sổ quét"
            )
        elif value == "Giảm":
            add(
                f"Phân kỳ {label}", 0, 7.5,
                f"Có phân kỳ giảm {label} đã xác nhận trong cửa sổ quét"
            )
        else:
            add(
                f"Phân kỳ {label}", 0, 0,
                f"Không có phân kỳ {label} phù hợp cửa sổ quét"
            )

    bull = round(min(100, bull), 2)
    bear = round(min(100, bear), 2)

    # Khong mua/ban khi mau hinh chua xac nhan
    # Hoac chua co du chi bao co ban.
    core_ready = (
        ema20 is not None and ema50 is not None
        and rsi is not None and macd is not None
        and signal is not None and hist is not None
    )

    if status != "CONFIRMED" or not core_ready:
        decision = "CHO"
    elif side == "UP" and bull >= 65 and bull - bear >= 15:
        decision = "MUA"
    elif side == "DOWN" and bear >= 65 and bear - bull >= 15:
        decision = "BAN"
    else:
        decision = "CHO"

    if event.get("category") != "S8":
        decision = "CHO"
    # Context bonus cannot promote a waiting signal into a trade.
    if event.get("category") == "S8" and event.get("s7_support") == 1:
        if side == "UP": add("S7 support", 5, 0, "Confirmed same-direction candle context")
        elif side == "DOWN": add("S7 support", 0, 5, "Confirmed same-direction candle context")
        bull, bear = round(min(100, bull), 2), round(min(100, bear), 2)
    if status == "FORMING":
        warning = "Mẫu hình đang hình thành, chưa có xác nhận."
    elif status == "CANDIDATE":
        warning = "Mẫu hình chờ xác nhận, chưa phải tín hiệu vào lệnh."
    elif status == "INVALIDATED":
        warning = "Mẫu hình đã mất hiệu lực."
    elif not core_ready:
        warning = "Thiếu chỉ báo cốt lõi để đánh giá."
    else:
        warning = (
            "Điểm mang tính tham khảo; mẫu hình và trọng số "
            "chưa được kiểm định hiệu quả giao dịch."
        )

    return {
        "event_id": str(event["event_id"]),
        "symbol": symbol,
        "pattern": kind,
        "pattern_vn": VN.get(kind, kind),
        "latest_status": status,
        "pattern_direction": side,
        "asof_date": asof,
        "bar_date": str(bar["trading_date"]),
        "available_date": str(event["available_date"]),
        "status_date": str(event["status_date"]),
        "bull_score": bull,
        "bear_score": bear,
        "decision": decision,
        "score_margin": round(abs(bull - bear), 2),
        "close_price": close,
        "rsi14": rsi,
        "rvol20": rvol,
        "model_version": VERSION,
        "explanation_json": json.dumps(
            components, ensure_ascii=False
        ),
        "reasons_json": json.dumps(
            reasons, ensure_ascii=False
        ),
        "warning": warning
    }

def generate(db=DB, report=REPORT, verbose=True, write=True):
    db = Path(db)
    report = Path(report)

    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    selected = tuple(ACTIVE_UNIVERSE)

    if len(selected) != 300 or len(set(selected)) != 300:
        raise ValueError("Invalid active universe")

    bars, indicators, piv, divergences, events, hist, academy, snapshots = (
        read_all(db, symbols=selected)
    )

    if set(bars.symbol) != set(selected):
        raise ValueError("Incomplete active universe")

    if verbose:
        print("D6 ACTIVE UNIVERSE:", len(selected))

    asof = str(bars["trading_date"].max())

    radar = build_radar(
        bars, piv, divergences, events, hist,
        academy, asof, watch=20, confirm=5
    )

    if not radar.empty:
        if set(radar.category) != {"S8"}:
            raise ValueError("Non-S8 event in Radar")

        if not set(radar.symbol).issubset(selected):
            raise ValueError("Radar outside active universe")

    if radar.empty:
        raise ValueError("Radar khong co tin hieu de cham diem")

    bars = bars.sort_values(
        ["symbol", "trading_date"]
    ).reset_index(drop=True)

    indicators = indicators.sort_values(
        ["symbol", "trading_date"]
    ).reset_index(drop=True)

    indexed_indicators = {
        (str(r["symbol"]), str(r["trading_date"])): r
        for r in indicators[indicators.trading_date == asof].to_dict("records")
    }

    latest_bars = {}
    previous_bars = {}

    for symbol, g in bars.groupby("symbol"):
        g = g.sort_values("trading_date")

        latest_bars[symbol] = g.iloc[-1].to_dict()
        previous_bars[symbol] = (
            g.iloc[-2].to_dict() if len(g) > 1 else None
        )

    results = []

    for event in radar.to_dict("records"):
        symbol = event["symbol"]
        bar = latest_bars[symbol]
        previous = previous_bars[symbol]

        indicator = indexed_indicators.get(
            (symbol, str(bar["trading_date"])), {}
        )

        result = score_one(
            event, bar, previous, indicator, asof
        )

        if result["bar_date"] != asof:
            raise ValueError(
                f"Khong dong bo ngay du lieu: {symbol}"
            )

        if result["available_date"] > asof:
            raise ValueError("Su dung mau hinh tu tuong lai")

        results.append(result)

    out = pd.DataFrame(results)

    if out["event_id"].duplicated().any():
        raise ValueError("Trung event_id trong bang diem")

    trades = out[out.decision.isin(["MUA", "BAN"])]

    if not trades.latest_status.eq("CONFIRMED").all():
        raise ValueError("Unconfirmed trading decision")

    if not set(out.symbol).issubset(selected):
        raise ValueError("Score outside active universe")

    if not out.bull_score.between(0, 100).all():
        raise ValueError("Invalid bullish score")

    if not out.bear_score.between(0, 100).all():
        raise ValueError("Invalid bearish score")

    if not write:
        return out

    con = sqlite3.connect(db)

    try:
        ddl = """
        CREATE TABLE IF NOT EXISTS signal_scores_day6 (
            event_id TEXT PRIMARY KEY,
            symbol TEXT NOT NULL,
            pattern TEXT NOT NULL,
            pattern_vn TEXT,
            latest_status TEXT,
            pattern_direction TEXT,
            asof_date TEXT NOT NULL,
            bar_date TEXT NOT NULL,
            available_date TEXT,
            status_date TEXT,
            bull_score REAL NOT NULL,
            bear_score REAL NOT NULL,
            decision TEXT NOT NULL,
            score_margin REAL NOT NULL,
            close_price REAL,
            rsi14 REAL,
            rvol20 REAL,
            model_version TEXT,
            explanation_json TEXT,
            reasons_json TEXT,
            warning TEXT
        )
        """

        cols = list(out.columns)
        placeholders = ",".join("?" for _ in cols)

        with con:
            con.execute(ddl)
            con.execute("DELETE FROM signal_scores_day6")

            rows = [
                tuple(
                    None if pd.isna(value) else
                    (value.item() if hasattr(value, "item") else value)
                    for value in row
                )
                for row in out[cols].itertuples(
                    index=False, name=None
                )
            ]

            con.executemany(
                f"INSERT INTO signal_scores_day6 "
                f"({','.join(cols)}) VALUES ({placeholders})",
                rows
            )

            con.execute(
                "CREATE INDEX IF NOT EXISTS idx_day6_symbol "
                "ON signal_scores_day6(symbol, decision)"
            )

    finally:
        con.close()

    report.mkdir(parents=True, exist_ok=True)

    out.to_csv(
        report / "day6_signal_scores.csv",
        index=False, encoding="utf-8-sig"
    )

    if verbose:
        print("\nSMARTSIGNAL - DAY 6")
        print("As-of:", asof)
        print("Symbols:", out.symbol.nunique())
        print("Radar events:", len(radar))
        print("Scores:", len(out))
        print("Decisions:", out.decision.value_counts().to_dict())
        print(
            "Mean bullish score:",
            round(out.bull_score.mean(), 2)
        )
        print(
            "Mean bearish score:",
            round(out.bear_score.mean(), 2)
        )
        print("SQLite: signal_scores_day6")
        print("Report:", report / "day6_signal_scores.csv")
        print("NOTE: No D4 future outcomes used as score inputs.")
        print("NOTE: Historical snapshot, not live trading advice.")

    return out

if __name__ == "__main__":
    generate()

# SMARTSIGNAL_D6_CONFLUENCE_INTEGRATION_2026
if __name__ == '__main__':
    from pipeline.d6_confluence import apply as _ss_apply_confluence
    _ss_result = _ss_apply_confluence()
    print('D6 CONFLUENCE:', _ss_result, flush=True)
