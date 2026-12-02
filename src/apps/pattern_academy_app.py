
import json
import sqlite3
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DB = Path(__file__).resolve().parent.parent / "data" / "smartsignal.db"

# Tên mẫu hình tiếng Việt, giữ nguyên mã tiếng Anh trong SQLite
TEN_MAU_HINH = {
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
    "CUP_HANDLE": "Cốc và Tay cầm",
    "ROUNDING_TOP": "Đỉnh vòm",
    "ROUNDING_BOTTOM": "Đáy chén",
    "DOJI": "Nến Doji (Do dự)",
    "HAMMER": "Nến Búa",
    "INVERTED_HAMMER": "Nến Búa ngược",
    "HANGING_MAN": "Nến Người treo cổ",
    "SHOOTING_STAR": "Nến Sao Băng",
    "BULLISH_ENGULFING": "Nến Nhấn chìm tăng",
    "BEARISH_ENGULFING": "Nến Nhấn chìm giảm",
    "BULLISH_HARAMI": "Nến Harami tăng",
    "BEARISH_HARAMI": "Nến Harami giảm",
    "MORNING_STAR": "Nến Sao Mai",
    "EVENING_STAR": "Nến Sao Hôm",
    "PIERCING": "Nến Xuyên thấu",
    "DARK_CLOUD_COVER": "Nến Mây đen che phủ"
}

TEN_TRANG_THAI = {
    "FORMING": "Đang hình thành",
    "CANDIDATE": "Tiềm năng",
    "CONFIRMED": "Đã xác nhận",
    "INVALIDATED": "Không còn hợp lệ"
}

TEN_KET_QUA = {
    "SUCCESS": "Thành công",
    "FAILURE": "Thất bại",
    "NO_TOUCH": "Chưa chạm ngưỡng",
    "AMBIGUOUS": "Chưa xác định rõ",
    "CENSORED": "Chưa đủ dữ liệu tương lai",
    "DIRECTION_UNKNOWN": "Chưa rõ hướng",
    "FORMATION_INVALIDATED": "Mẫu hình mất hiệu lực",
    "FORMATION_PENDING": "Chờ xác nhận",
    "NOT_EVALUATED": "Chưa đánh giá"
}

TEN_THOI_HAN = {
    "NGAN_1_20": "Ngắn hạn (1–20 phiên)",
    "TRUNG_21_60": "Trung hạn (21–60 phiên)",
    "DAI_TREN_60": "Dài hạn (trên 60 phiên)"
}

TEN_HUONG = {
    "UP": "Tăng",
    "DOWN": "Giảm"
}

def dich(ma, bang):
    if pd.isna(ma):
        return "Chưa xác định"
    return bang.get(str(ma), str(ma).replace("_", " ").title())

st.set_page_config(
    page_title="SmartSignal – Thư viện mẫu hình",
    layout="wide"
)

st.title("SmartSignal – Thư viện mẫu hình kỹ thuật")
st.caption(
    "Phân tích mẫu hình nến Nhật và mẫu hình giá trên thị trường chứng khoán Việt Nam."
)

if not DB.exists():
    st.error("Không tìm thấy cơ sở dữ liệu smartsignal.db.")
    st.stop()

@st.cache_data(show_spinner=False)
def doc_du_lieu(db_path, mtime):
    with sqlite3.connect(
        f"file:{db_path.as_posix()}?mode=ro", uri=True
    ) as con:
        events = pd.read_sql_query(
            "SELECT * FROM academy_evaluations ORDER BY available_date DESC",
            con
        )
        patterns = pd.read_sql_query(
            """
            SELECT event_id, upper_level, lower_level,
                   attributes_json, note, detector_version
            FROM pattern_events
            """,
            con
        )
        bars = pd.read_sql_query(
            """
            SELECT symbol, trading_date, open, high, low, close, volume
            FROM daily_bars
            ORDER BY symbol, trading_date
            """,
            con
        )
    return events.merge(patterns, on="event_id", how="left"), bars

try:
    records, bars = doc_du_lieu(DB, DB.stat().st_mtime_ns)
except Exception as exc:
    st.error(f"Không thể đọc cơ sở dữ liệu: {exc}")
    st.stop()

if not {"duration_sessions", "duration_group"} <= set(records.columns):
    st.error("Dữ liệu chưa có phân nhóm thời hạn.")
    st.stop()

# Thống kê chung
c1, c2, c3, c4 = st.columns(4)
c1.metric("Tổng mẫu hình", f"{len(records):,}")
c2.metric("Nến Nhật (S7)", f"{(records.category == 'S7').sum():,}")
c3.metric("Mẫu hình giá (S8)", f"{(records.category == 'S8').sum():,}")
c4.metric("Ví dụ đại diện", f"{records.academy_example.sum():,}")

st.subheader("Bộ lọc mẫu hình")

# Bộ lọc: các lựa chọn hiển thị bằng tiếng Việt
f1, f2, f3, f4 = st.columns(4)

nhom = f1.selectbox(
    "Nhóm mẫu hình",
    ["Tất cả", "S7", "S8"],
    format_func=lambda x: {
        "S7": "Nến Nhật (S7)",
        "S8": "Mẫu hình giá (S8)"
    }.get(x, x)
)

danh_sach_mau = (
    sorted(records.pattern.dropna().unique())
    if nhom == "Tất cả"
    else sorted(records.loc[records.category == nhom, "pattern"].dropna().unique())
)

mau = f2.selectbox(
    "Tên mẫu hình",
    ["Tất cả"] + danh_sach_mau,
    format_func=lambda x: (
        "Tất cả" if x == "Tất cả" else dich(x, TEN_MAU_HINH)
    )
)

ma = f3.selectbox(
    "Mã cổ phiếu",
    ["Tất cả"] + sorted(records.symbol.dropna().unique())
)

thoi_han = f4.selectbox(
    "Thời hạn mẫu hình",
    ["Tất cả"] + list(TEN_THOI_HAN.keys()),
    format_func=lambda x: (
        "Tất cả" if x == "Tất cả" else TEN_THOI_HAN[x]
    )
)

f5, f6, f7 = st.columns(3)

trang_thai = f5.selectbox(
    "Trạng thái mẫu hình",
    ["Tất cả"] + sorted(records.latest_status.dropna().unique()),
    format_func=lambda x: (
        "Tất cả" if x == "Tất cả" else dich(x, TEN_TRANG_THAI)
    )
)

ket_qua = f6.selectbox(
    "Kết quả sau 20 phiên",
    ["Tất cả"] + sorted(records.outcome_20.dropna().unique()),
    format_func=lambda x: (
        "Tất cả" if x == "Tất cả" else dich(x, TEN_KET_QUA)
    )
)

vi_du = f7.checkbox("Chỉ xem ví dụ đại diện", value=True)

# Áp dụng bộ lọc bằng mã gốc
q = records.copy()

if nhom != "Tất cả":
    q = q[q.category == nhom]
if mau != "Tất cả":
    q = q[q.pattern == mau]
if ma != "Tất cả":
    q = q[q.symbol == ma]
if thoi_han != "Tất cả":
    q = q[q.duration_group == thoi_han]
if trang_thai != "Tất cả":
    q = q[q.latest_status == trang_thai]
if ket_qua != "Tất cả":
    q = q[q.outcome_20 == ket_qua]
if vi_du:
    q = q[q.academy_example == 1]

st.write(f"**Tìm thấy {len(q):,} mẫu hình phù hợp.**")

if q.empty:
    st.info("Không có mẫu hình phù hợp. Hãy thay đổi bộ lọc.")
    st.stop()

# Bảng dữ liệu tiếng Việt
bang = q[[
    "symbol", "pattern", "category", "duration_sessions",
    "duration_group", "available_date", "status_date",
    "latest_status", "outcome_20",
    "return_5d_pct", "return_10d_pct", "return_20d_pct"
]].copy()

bang["pattern"] = bang["pattern"].map(
    lambda x: dich(x, TEN_MAU_HINH)
)
bang["category"] = bang["category"].map(
    {"S7": "Nến Nhật", "S8": "Mẫu hình giá"}
)
bang["duration_group"] = bang["duration_group"].map(
    lambda x: dich(x, TEN_THOI_HAN)
)
bang["latest_status"] = bang["latest_status"].map(
    lambda x: dich(x, TEN_TRANG_THAI)
)
bang["outcome_20"] = bang["outcome_20"].map(
    lambda x: dich(x, TEN_KET_QUA)
)

bang = bang.rename(columns={
    "symbol": "Mã CK",
    "pattern": "Tên mẫu hình",
    "category": "Nhóm",
    "duration_sessions": "Số phiên hình thành",
    "duration_group": "Thời hạn",
    "available_date": "Ngày nhận diện",
    "status_date": "Ngày trạng thái",
    "latest_status": "Trạng thái",
    "outcome_20": "Kết quả 20 phiên",
    "return_5d_pct": "Lợi suất 5 phiên (%)",
    "return_10d_pct": "Lợi suất 10 phiên (%)",
    "return_20d_pct": "Lợi suất 20 phiên (%)"
})

st.dataframe(bang, hide_index=True, width="stretch")

# Chọn ca lịch sử
q = q.sort_values(
    ["available_date", "symbol", "event_id"],
    ascending=[False, True, True]
)

nhan_vi_du = {
    row.event_id: (
        f"{row.symbol} – {dich(row.pattern, TEN_MAU_HINH)} "
        f"– {row.available_date} – {dich(row.outcome_20, TEN_KET_QUA)}"
    )
    for row in q.itertuples()
}

selected = st.selectbox(
    "Chọn một mẫu hình để xem biểu đồ",
    q.event_id.tolist(),
    format_func=lambda x: nhan_vi_du[x]
)

r = q[q.event_id == selected].iloc[0]
g = bars[bars.symbol == r.symbol].reset_index(drop=True)
mp = {d: i for i, d in enumerate(g.trading_date)}

if r.available_date not in mp:
    st.error("Ngày nhận diện không có trong dữ liệu giá.")
    st.stop()

pos = mp[r.available_date]
start = max(0, pos - 65)
end = min(len(g), pos + 36)
sub = g.iloc[start:end]

ten_mau = dich(r.pattern, TEN_MAU_HINH)

st.subheader(f"Biểu đồ {r.symbol} – {ten_mau}")

fig = go.Figure(
    go.Candlestick(
        x=sub.trading_date,
        open=sub.open,
        high=sub.high,
        low=sub.low,
        close=sub.close,
        name="Giá cổ phiếu"
    )
)

fig.add_vline(
    x=r.available_date,
    line_dash="dot",
    line_color="orange",
    annotation_text="Ngày nhận diện"
)

if r.status_date in set(sub.trading_date):
    fig.add_vline(
        x=r.status_date,
        line_dash="dash",
        line_color="blue",
        annotation_text="Ngày trạng thái"
    )

try:
    aux = json.loads(r.attributes_json or "{}")
except (ValueError, TypeError):
    aux = {}

if not isinstance(aux, dict):
    aux = {}

# Đường xu hướng, hỗ trợ, kháng cự, neckline
def ve_duong(key, label, color):
    pts = aux.get(key)

    if not isinstance(pts, list) or len(pts) != 2:
        return False

    try:
        (x0, y0), (x1, y1) = pts
        x0, x1 = int(x0), int(x1)
        y0, y1 = float(y0), float(y1)

        if not (0 <= x0 < len(g) and 0 <= x1 < len(g)):
            return False

        end_idx = min(len(g) - 1, end - 1)

        if x0 == x1:
            end_y = y1
        else:
            end_y = (
                y0 + (y1 - y0) * (end_idx - x0) / (x1 - x0)
            )

        fig.add_trace(
            go.Scatter(
                x=[
                    g.at[x0, "trading_date"],
                    g.at[end_idx, "trading_date"]
                ],
                y=[y0, end_y],
                mode="lines+markers",
                name=label,
                line=dict(color=color, width=2, dash="dash"),
                marker=dict(size=7)
            )
        )
        return True

    except (TypeError, ValueError, IndexError, KeyError):
        return False

ve_tren = ve_duong(
    "upper_points", "Đường kháng cự", "#e08b26"
)
ve_duoi = ve_duong(
    "lower_points", "Đường hỗ trợ", "#21855b"
)
ve_co = ve_duong(
    "neck_points", "Đường cổ (Neckline)", "#914cb4"
)

if not ve_tren and not ve_co and pd.notna(r.upper_level):
    fig.add_hline(
        y=float(r.upper_level),
        line_dash="dot",
        line_color="#e08b26",
        annotation_text="Ngưỡng trên"
    )

if not ve_duoi and not ve_co and pd.notna(r.lower_level):
    fig.add_hline(
        y=float(r.lower_level),
        line_dash="dot",
        line_color="#21855b",
        annotation_text="Ngưỡng dưới"
    )

# Vùng hình thành mẫu hình
if r.start_date in mp and r.available_date in mp:
    fig.add_vrect(
        x0=r.start_date,
        x1=r.available_date,
        fillcolor="orange",
        opacity=0.08,
        line_width=0,
        annotation_text="Vùng mẫu hình",
        annotation_position="top left"
    )

fig.update_layout(
    height=560,
    title=f"{r.symbol} – {ten_mau}",
    xaxis_rangeslider_visible=False,
    xaxis_title="Ngày giao dịch",
    yaxis_title="Giá theo dữ liệu SSI"
)

st.plotly_chart(fig, width="stretch")

# Giải thích mẫu hình bằng tiếng Việt
st.subheader("Thông tin và giải thích")

st.write(f"**Mẫu hình:** {ten_mau}")
st.write(
    f"**Nhóm:** {'Nến Nhật (S7)' if r.category == 'S7' else 'Mẫu hình giá (S8)'}"
)
st.write(
    f"**Thời gian hình thành:** {int(r.duration_sessions)} phiên – "
    f"{dich(r.duration_group, TEN_THOI_HAN)}"
)
st.write(
    f"**Trạng thái:** {dich(r.latest_status, TEN_TRANG_THAI)}"
)
st.write(f"**Ngày nhận diện:** {r.available_date}")
st.write(f"**Ngày trạng thái:** {r.status_date}")
st.write(f"**Hướng phân tích:** {dich(r.direction, TEN_HUONG)}")
st.write(f"**Kết quả lịch sử:** {dich(r.outcome_20, TEN_KET_QUA)}")

st.info(
    "Đánh giá lịch sử: giá chạm ngưỡng thuận chiều +3% trước "
    "ngưỡng ngược chiều −3% được phân loại Thành công. "
    "Nếu ngược lại là Thất bại. Chạm cả hai mức trong cùng "
    "một phiên được xếp vào nhóm Chưa xác định rõ."
)

st.caption(
    "Đây là kết quả nghiên cứu lịch sử, không phải khuyến nghị "
    "đầu tư. Chưa tính phí, trượt giá; chính sách điều chỉnh giá "
    "của SSI vẫn chưa được xác minh."
)

if pd.notna(r.note) and str(r.note).strip():
    st.caption("Ghi chú nhận diện: " + str(r.note))
