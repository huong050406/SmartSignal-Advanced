"""Educational S8 research page for the existing SmartSignal Streamlit app.
Only accesses SSI-derived local SQLite, never writes or requests new data.
"""
import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pipeline.s8_expansion import CATALOG, preview_symbol


# S8 RESEARCH UI UPGRADE V1
def render_s8_expansion(db):
    import math
    from pathlib import Path

    db = Path(db).resolve()

    st.subheader("Thư viện 68 mẫu hình và nghiên cứu S8")
    st.info(
        "19 mẫu S8 chính thức; 24 mẫu S8 mở rộng đang nghiên cứu; "
        "15 mẫu nâng cao và 10 họ Harmonic để học. "
        "Ứng viên nghiên cứu không tạo lệnh và không tham gia D6."
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("S8 chính thức", 19)
    c2.metric("S8 nghiên cứu", 24)
    c3.metric("Nâng cao", 15)
    c4.metric("Harmonic", 10)

    q = st.text_input(
        "Tìm mẫu hình",
        placeholder="Kim cương, Broadening, kênh giá...",
        key="s8_expand_search"
    )
    group = st.selectbox(
        "Nhóm thư viện",
        ["Tất cả", "S8 hiện có", "Mở rộng cổ điển",
         "Nâng cao", "Harmonic"],
        key="s8_expand_group"
    )

    rows = [
        r for r in CATALOG
        if (
            group == "Tất cả" or r["stage"] == group
        ) and (
            not q or q.casefold() in (
                r["name"] + " " + r["code"] + " " + r["group"]
            ).casefold()
        )
    ]

    if rows:
        table = pd.DataFrame(rows)[
            ["name", "group", "stage", "engine"]
        ].rename(columns={
            "name": "Tên mẫu hình",
            "group": "Nhóm",
            "stage": "Giai đoạn",
            "engine": "Tình trạng nhận diện"
        })
        st.dataframe(
            table, hide_index=True, use_container_width=True
        )
    else:
        st.info("Không tìm thấy mẫu hình phù hợp.")

    st.markdown("### Theo dõi 24 mẫu S8 nghiên cứu")
    st.caption(
        "Dữ liệu được đọc từ SQLite. Crossing chỉ là quan sát "
        "giá vượt đường biên, chưa phải breakout được xác nhận."
    )

    try:
        with sqlite3.connect(
            f"file:{db.as_posix()}?mode=ro", uri=True
        ) as con:
            syms = [
                row[0] for row in con.execute(
                    "SELECT symbol FROM daily_bars "
                    "GROUP BY symbol HAVING COUNT(*)>=40 "
                    "ORDER BY symbol"
                )
            ]
    except Exception as exc:
        st.error(f"Không đọc được danh sách mã: {exc}")
        return

    if not syms:
        st.info("Không có mã đủ 40 phiên để nghiên cứu.")
        return

    picked = st.selectbox(
        "Mã cổ phiếu",
        syms,
        index=syms.index("FPT") if "FPT" in syms else 0,
        key="s8_expand_symbol"
    )

    if st.button(
        "Phân tích thử mẫu hình mở rộng",
        key="s8_expand_run"
    ):
        st.session_state["s8_expand_active_symbol"] = picked

    if st.session_state.get(
        "s8_expand_active_symbol"
    ) != picked:
        st.caption("Chọn mã rồi nhấn Phân tích thử.")
        return

    try:
        res = preview_symbol(db, picked, limit=10000)
        evs = res["candidates"]
    except Exception as exc:
        st.error(f"Không thể chạy S8 Preview: {exc}")
        return

    total = len(evs)
    crossed = sum(
        e.get("research_cross_status")
        == "PRICE_LED_CROSS_RESEARCH"
        for e in evs
    )
    monitoring = sum(
        e.get("research_cross_status")
        == "MONITORING_RESEARCH"
        for e in evs
    )
    shared = sum(
        bool(e.get("evidence_group_shared"))
        for e in evs
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Ứng viên", total)
    m2.metric("Price-led crossing", crossed)
    m3.metric("Đang theo dõi", monitoring)
    m4.metric("Trùng bằng chứng", shared)

    if not evs:
        st.info(
            "Chưa phát hiện ứng viên theo ngưỡng nghiên cứu."
        )
        return

    names = {r["code"]: r["name"] for r in CATALOG}

    st.markdown("#### Lọc và xem ứng viên")

    codes = sorted({e["code"] for e in evs})
    statuses = sorted({
        e.get("research_cross_status", "NOT_APPLICABLE")
        for e in evs
    })

    f1, f2, f3 = st.columns(3)

    selected_codes = f1.multiselect(
        "Mẫu hình",
        codes,
        key="s8_research_filter_code"
    )

    selected_status = f2.multiselect(
        "Trạng thái crossing",
        statuses,
        key="s8_research_filter_status"
    )

    selected_direction = f3.selectbox(
        "Hướng vượt biên",
        ["Tất cả", "UP", "DOWN", "Chưa có"],
        key="s8_research_filter_direction"
    )

    # S8 GEOMETRY QUALITY UI V1
    quality_filter = st.selectbox(
        "Chất lượng hình học S8",
        ["Tất cả", "BASIC_CHECK_PASS",
         "REVIEW_REQUIRED",
         "SPECIALIZED_REVIEW_PENDING"],
        key="s8_geometry_quality_filter"
    )
    # S8 ISLAND QUALITY UI V3.3
    island_filter = st.selectbox(
        "Chất lượng Island",
        [
            "Tất cả",
            "GAP_VOLUME_SUPPORT",
            "GAP_ONLY",
            "DATA_REVIEW"
        ],
        key="s8_island_quality_filter"
    )
    st.caption(
        "Bộ lọc chỉ áp dụng cho Island khi chọn "
        "một nhãn khác Tất cả."
    )

    filtered = []

    for e in evs:
        if island_filter != "Tất cả":
            if e.get("code") not in (
                "ISLAND_TOP", "ISLAND_BOTTOM"
            ):
                continue
            if e.get("island_quality_label") != island_filter:
                continue
        if quality_filter != "Tất cả" and (
            e.get("geometry_quality_status")
            != quality_filter
        ):
            continue
        if selected_codes and e["code"] not in selected_codes:
            continue

        status = e.get(
            "research_cross_status", "NOT_APPLICABLE"
        )

        if selected_status and status not in selected_status:
            continue

        direction = e.get("research_cross_direction")

        if selected_direction == "Chưa có":
            if direction is not None:
                continue
        elif selected_direction != "Tất cả":
            if direction != selected_direction:
                continue

        filtered.append(e)

    # Resolve crossing date using the full symbol timeline.
    with sqlite3.connect(
        f"file:{db.as_posix()}?mode=ro", uri=True
    ) as con:
        dates = [
            str(r[0]) for r in con.execute(
                "SELECT trading_date FROM daily_bars "
                "WHERE symbol=? ORDER BY trading_date",
                (picked,)
            )
        ]

    def crossing_date(e):
        idx = e.get("research_cross_idx")
        if isinstance(idx, int) and 0 <= idx < len(dates):
            return dates[idx]
        return None

    table_rows = []
    for e in filtered:
        status = e.get(
            "research_cross_status", "NOT_APPLICABLE"
        )
        table_rows.append({
            "Mẫu hình": names.get(e["code"], e["code"]),
            "Mã mẫu": e["code"],
            "Island Quality": e.get("island_quality_label"),
            "Entry gap (%)": e.get("island_entry_gap_pct"),
            "Exit gap (%)": e.get("island_exit_gap_pct"),
            "Volume / Median20": e.get("island_volume_ratio"),
            "Island data flags": ", ".join(
                e.get("island_data_flags", [])
            ),
            "Chất lượng hình học": e.get("geometry_quality_status"),
            "Cờ cần rà soát": ", ".join(e.get("geometry_quality_flags", [])),
            "Nhận diện": e["available_date"],
            "Trạng thái crossing": status,
            "Ngày crossing": crossing_date(e),
            "Hướng": e.get("research_cross_direction"),
            "Trễ (phiên)": e.get("research_cross_delay"),
            "Số mẫu trong nhóm": e.get(
                "evidence_group_size", 1
            ),
            "Cảnh báo drift": bool(
                e.get("boundary_drift_seen")
            ),
            "Tương quan": bool(
                e.get("correlated_evidence_review")
            ),
        })

    st.caption(
        f"Hiển thị {len(filtered)}/{total} ứng viên của {picked}. "
        "Trạng thái crossing phản ánh dữ liệu mới nhất "
        "đã có trong SQLite, không phải thông tin đã biết "
        "tại ngày nhận diện."
    )

    if table_rows:
        st.dataframe(
            pd.DataFrame(table_rows),
            hide_index=True,
            use_container_width=True
        )
    else:
        st.info("Không có ứng viên phù hợp bộ lọc.")
        return

    st.markdown("#### Biểu đồ và cấu trúc mẫu hình")

    chosen = st.selectbox(
        "Chọn ứng viên để xem chi tiết",
        list(range(len(filtered))),
        format_func=lambda i: (
            f"{names.get(filtered[i]['code'], filtered[i]['code'])}"
            f" | {filtered[i]['available_date']}"
            f" | {filtered[i].get('research_cross_status')}"
        ),
        key="s8_expand_chosen_v2"
    )

    event = filtered[chosen]
    cross_idx = event.get("research_cross_idx")
    available_idx = int(event["available_idx"])

    if not 0 <= available_idx < len(dates):
        st.error("Chỉ số ngày nhận diện không hợp lệ.")
        return

    modes = ["Tại ngày nhận diện"]

    if (
        isinstance(cross_idx, int)
        and available_idx <= cross_idx < len(dates)
    ):
        modes.append("Đến ngày crossing")

    mode = st.radio(
        "Mốc dữ liệu hiển thị trên biểu đồ",
        modes,
        horizontal=True,
        key="s8_expand_chart_cutoff"
    )

    cutoff = (
        cross_idx if mode == "Đến ngày crossing"
        and len(modes) > 1
        else available_idx
    )

    st.warning(
        "CANDIDATE_RESEARCH: mẫu hình hình học nghiên cứu. "
        "Chưa xác nhận hiệu quả giao dịch và không tham gia D6."
    )

    st.write(event.get("note", ""))

    st.write(
        "**Nhóm bằng chứng:**",
        ", ".join(event.get(
            "evidence_group_patterns", [event["code"]]
        ))
    )

    st.write(
        "**Hướng hình học:**",
        event.get("structure_direction") or "Chưa xác định",
        " | **Hướng crossing nghiên cứu:**",
        event.get("research_cross_direction") or "Chưa có"
    )

    if event.get("code") in (
        "ISLAND_TOP", "ISLAND_BOTTOM"
    ):
        st.markdown("#### Chất lượng Island V3.3")

        st.write(
            "**Phân loại:**",
            event.get("island_quality_label", "CHƯA ĐÁNH GIÁ")
        )

        ic1, ic2, ic3 = st.columns(3)

        entry_gap = event.get("island_entry_gap_pct")
        exit_gap = event.get("island_exit_gap_pct")
        volume = event.get("island_volume_ratio")

        ic1.metric(
            "Gap vào",
            f"{entry_gap:.2f}%" if entry_gap is not None
            else "N/A"
        )
        ic2.metric(
            "Gap ra",
            f"{exit_gap:.2f}%" if exit_gap is not None
            else "N/A"
        )
        ic3.metric(
            "KL / trung vị 20 phiên",
            f"{volume:.2f}x" if volume is not None
            else "N/A"
        )

        data_flags = event.get("island_data_flags", [])

        if data_flags:
            st.warning(
                "Cần rà soát: " + ", ".join(data_flags)
            )

        st.caption(
            "Chỉ là đánh giá hình học, gap và khối lượng. "
            "Chưa đối chiếu sự kiện doanh nghiệp; "
            "không phải tín hiệu mua/bán."
        )

    if event.get("boundary_drift_seen"):
        st.caption(
            "Đã quan sát một lần vượt biên chưa đáp ứng điều kiện "
            "price-led. Cần phân biệt chuyển động giá và "
            "đường biên dịch chuyển."
        )

    if isinstance(cross_idx, int) and 0 <= cross_idx < len(dates):
        st.info(
            f"Crossing nghiên cứu: {dates[cross_idx]} | "
            f"Hướng: {event.get('research_cross_direction')} | "
            f"Độ trễ: {event.get('research_cross_delay')} phiên. "
            "Không phải tín hiệu giao dịch."
        )

    try:
        with sqlite3.connect(
            f"file:{db.as_posix()}?mode=ro", uri=True
        ) as con:
            bars = pd.read_sql_query(
                "SELECT trading_date,open,high,low,close "
                "FROM daily_bars WHERE symbol=? "
                "AND trading_date<=? ORDER BY trading_date",
                con,
                params=(picked, dates[cutoff])
            )
    except Exception as exc:
        st.error(f"Không tải được giá để vẽ biểu đồ: {exc}")
        return

    if len(bars) != cutoff + 1:
        st.error("Timeline OHLC không khớp chỉ số sự kiện.")
        return

    start = max(0, int(event["start_idx"])-35)
    shown = bars.iloc[start:].copy()

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=shown.trading_date,
        open=shown.open,
        high=shown.high,
        low=shown.low,
        close=shown.close,
        name="Giá OHLC"
    ))

    anchors = sorted(
        [
            a for a in event.get("anchors", [])
            if 0 <= int(a["index"]) <= cutoff
        ],
        key=lambda p: int(p["index"])
    )

    if anchors:
        fig.add_trace(go.Scatter(
            x=[
                bars.trading_date.iloc[int(a["index"])]
                for a in anchors
            ],
            y=[float(a["price"]) for a in anchors],
            mode="lines+markers",
            name="Đỉnh/đáy mẫu hình",
            line={"color": "#2563eb", "width": 2.2},
            marker={"size": 6}
        ))

    def boundary_at(points, index):
        if not isinstance(points, (list, tuple)) or len(points) != 2:
            return None

        (x1, p1), (x2, p2) = points
        x1, x2 = int(x1), int(x2)
        p1, p2 = float(p1), float(p2)

        if x2 <= x1 or min(p1, p2) <= 0:
            return None

        value = math.exp(
            math.log(p1) +
            ((index-x1)/(x2-x1)) *
            (math.log(p2)-math.log(p1))
        )
        return value if math.isfinite(value) else None

    for field, label, color in (
        ("upper_points", "Biên trên", "#e07a19"),
        ("lower_points", "Biên dưới", "#198f87")
    ):
        pts = event.get(field, [])

        if len(pts) != 2:
            continue

        x1 = int(pts[0][0])
        x2 = int(pts[1][0])

        if not 0 <= x1 < x2 <= cutoff:
            continue

        x_axis = [x1, x2, cutoff]
        y_axis = [
            boundary_at(pts, x)
            for x in x_axis
        ]

        if any(v is None for v in y_axis):
            continue

        fig.add_trace(go.Scatter(
            x=[bars.trading_date.iloc[x] for x in x_axis],
            y=y_axis,
            mode="lines+markers",
            name=label,
            line={
                "color": color,
                "width": 2,
                "dash": "dash"
            },
            marker={"size": 4}
        ))

    if (
        isinstance(cross_idx, int)
        and cross_idx <= cutoff
        and cross_idx >= 0
    ):
        fig.add_trace(go.Scatter(
            x=[bars.trading_date.iloc[cross_idx]],
            y=[float(bars.close.iloc[cross_idx])],
            mode="markers",
            name="Price-led crossing nghiên cứu",
            marker={
                "size": 12,
                "color": "#9333ea",
                "symbol": "diamond"
            }
        ))

    fig.update_layout(
        title=(
            f"{picked} | "
            f"{names.get(event['code'], event['code'])} "
            f"| Dữ liệu đến {dates[cutoff]}"
        ),
        height=560,
        template="plotly_white",
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        margin=dict(l=15, r=15, t=55, b=15)
    )

    st.plotly_chart(
        fig, use_container_width=True
    )

    st.caption(
        f"Ngày nhận diện: {event['available_date']}. "
        f"Biểu đồ chỉ dùng nến đến {dates[cutoff]}. "
        "Các đường biên được ngoại suy từ pivot của mẫu; "
        "chưa xác minh đầy đủ corporate actions, breakout "
        "hay hiệu quả giao dịch."
    )
