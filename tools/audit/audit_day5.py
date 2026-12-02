
import pandas as pd
from apps.radar_day5 import read_all, build_radar, DB

def main():
    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    bars, ind, piv, div, events, hist, academy, snaps = read_all(
        DB, symbols=ACTIVE_UNIVERSE
    )

    latest = str(bars.trading_date.max())

    radar = build_radar(
        bars, piv, div, events, hist, academy, latest
    )

    problems = []

    if bars.duplicated(["symbol", "trading_date"]).any():
        problems.append("Trùng nến D1")

    if ind.duplicated(["symbol", "trading_date"]).any():
        problems.append("Trùng chỉ báo D2")

    if set(bars.symbol) != set(ind.symbol):
        problems.append("Thiếu mã chỉ báo")

    if not radar.empty:
        if radar.event_id.duplicated().any():
            problems.append("Radar trùng event_id")

        if (radar.available_date > latest).any():
            problems.append("Nhìn trước ngày nhận diện")

        if (radar.status_date > latest).any():
            problems.append("Nhìn trước ngày trạng thái")

        valid = [
            "FORMING", "CANDIDATE",
            "CONFIRMED", "INVALIDATED"
        ]

        if (~radar.latest_status.isin(valid)).any():
            problems.append("Trạng thái không hợp lệ")

        bad_duration = (
            radar.duration_sessions.notna() &
            (
                pd.to_numeric(
                    radar.duration_sessions,
                    errors="coerce"
                ) < 1
            )
        )

        if bad_duration.any():
            problems.append("Số phiên không hợp lệ")

        originals = radar[
            ~radar.is_provisional.astype(bool)
        ]

        allowed = set(
            hist[hist.status_date <= latest].event_id
        )

        if not set(originals.event_id) <= allowed:
            problems.append(
                "Sự kiện không có lịch sử tại ngày quét"
            )

    print("\nSMARTSIGNAL - DAY 5 AUDIT")

    print(
        f"Bars: {len(bars)} | "
        f"Indicators: {len(ind)} | "
        f"Radar: {len(radar)} | "
        f"Snapshot riêng: {snaps}"
    )

    print("Latest daily bar:", latest)

    if not radar.empty:
        print(
            "Statuses:",
            radar.latest_status.value_counts().to_dict()
        )

    print("Issues:", len(problems), problems)

    passed = len(problems) == 0
    print("KET LUAN:", "PASS" if passed else "FAIL")

    if not passed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
