"""Bản thử kiểm chứng Hai đỉnh/Hai đáy theo S8; chỉ đọc, KHÔNG ghi SQLite.
Dùng pivot_events đã xác nhận, không dùng dữ liệu tương lai để xác nhận tín hiệu.
Các ngưỡng là giả định lập trình có thể hiệu chỉnh, KHÔNG phải ngưỡng tác giả/giảng viên.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import sqlite3
import pandas as pd
import plotly.graph_objects as go

DB = Path(__file__).resolve().parent.parent / 'data' / 'smartsignal.db'

# Tên ưu tiên slide S7/S8; map mã trong DB giữ nguyên.
TERMS = {
    'DOUBLE_TOP':'Mô hình Hai đỉnh', 'DOUBLE_BOTTOM':'Mô hình Hai đáy',
    'TRIPLE_TOP':'Mô hình Ba đỉnh', 'TRIPLE_BOTTOM':'Mô hình Ba đáy',
    'HEAD_SHOULDERS':'Mô hình Vai – Đầu – Vai',
    'INVERSE_HEAD_SHOULDERS':'Mô hình Vai – Đầu – Vai nghịch đảo',
    'ASCENDING_TRIANGLE':'Mô hình Tam giác rào chắn tăng',
    'DESCENDING_TRIANGLE':'Mô hình Tam giác rào chắn giảm',
    'SYMMETRICAL_TRIANGLE':'Mô hình Tam giác cân',
    'RECTANGLE':'Mô hình Hình chữ nhật',
    'BULL_FLAG':'Mô hình Cờ tăng', 'BEAR_FLAG':'Mô hình Cờ giảm',
    'BULL_PENNANT':'Mô hình Cờ đuôi nheo tăng',
    'BEAR_PENNANT':'Mô hình Cờ đuôi nheo giảm',
    'RISING_WEDGE':'Mô hình Nêm tăng', 'FALLING_WEDGE':'Mô hình Nêm giảm',
    'CUP_HANDLE':'Mô hình Cái cốc và Tay cầm',
    'ROUNDING_TOP':'Mô hình Đỉnh vòm', 'ROUNDING_BOTTOM':'Mô hình Đáy chén',
    'DOJI':'Nến Doji', 'HAMMER':'Nến Búa',
    'INVERTED_HAMMER':'Nến Búa ngược', 'HANGING_MAN':'Nến Người treo cổ',
    'SHOOTING_STAR':'Nến Sao băng',
    'BULLISH_ENGULFING':'Nến Nhấn chìm tăng (Bullish Engulfing)',
    'BEARISH_ENGULFING':'Nến Nhấn chìm giảm (Bearish Engulfing)',
    'BULLISH_HARAMI':'Nến Harami tăng', 'BEARISH_HARAMI':'Nến Harami giảm',
    'MORNING_STAR':'Nến Sao Mai', 'EVENING_STAR':'Nến Sao Hôm',
    'PIERCING':'Nến Xuyên thấu tăng (Piercing)',
    'DARK_CLOUD_COVER':'Nến Mây đen bao phủ'
}

@dataclass(frozen=True)
class Rule:
    min_gap: int = 5
    max_gap: int = 55
    max_similarity: float = 0.035   # hai đỉnh/đáy không lệch hơn 3,5%
    min_depth: float = 0.045       # đáy giữa/đỉnh giữa cách tối thiểu 4,5%
    trend_window: int = 18
    min_prior_trend: float = 0.04  # 4% trong cửa sổ nhìn lại
    breakout_buffer: float = 0.003
    invalid_buffer: float = 0.015
    min_rvol_breakout: float = 1.2
    max_wait: int = 50


def load_symbol(symbol: str, db=DB):
    """Chỉ dùng bản ghi pivot đã có confirmed_date hợp lệ."""
    with sqlite3.connect(f'file:{Path(db).resolve().as_posix()}?mode=ro', uri=True) as con:
        bars = pd.read_sql_query('''SELECT trading_date,open,high,low,close,volume FROM daily_bars
            WHERE symbol=? ORDER BY trading_date''', con, params=(symbol,))
        piv = pd.read_sql_query('''SELECT pivot_date,confirmed_date,direction,price FROM pivot_events
            WHERE symbol=? ORDER BY pivot_date''', con, params=(symbol,))
    return bars, piv


def detect_double_patterns(bars: pd.DataFrame, piv: pd.DataFrame, rule=Rule()):
    """Dữ liệu input có thể thay bằng mẫu giả lập. Kết quả KHÔNG ghi DB."""
    if bars.empty or piv.empty:
        return pd.DataFrame()
    b = bars.sort_values('trading_date').reset_index(drop=True).copy()
    days = b.trading_date.astype(str).tolist()
    index = {d:i for i,d in enumerate(days)}
    for c in ('open','high','low','close','volume'):
        b[c] = pd.to_numeric(b[c], errors='raise')
    p = piv.copy()
    p['idx'] = p.pivot_date.astype(str).map(index)
    p['confirmed_idx'] = p.confirmed_date.astype(str).map(index)
    p = p.dropna(subset=['idx','confirmed_idx']).copy()
    p['idx'] = p.idx.astype(int)
    p['confirmed_idx'] = p.confirmed_idx.astype(int)
    p = p[(p.confirmed_idx >= p.idx) & p.direction.isin(['HIGH','LOW'])]
    p = p.sort_values(['idx','confirmed_idx']).reset_index(drop=True)
    results = []
    for i in range(2, len(p)):
        tri = p.iloc[i-2:i+1]
        t0, tm, t2 = [int(x) for x in tri.idx]
        a, mid, c = [float(x) for x in tri.price]
        if not (t0 < tm < t2):
            continue
        if not (rule.min_gap <= tm-t0 <= rule.max_gap and
                rule.min_gap <= t2-tm <= rule.max_gap):
            continue
        sequence = tuple(tri.direction)
        if sequence == ('HIGH','LOW','HIGH'):
            kind, side = 'DOUBLE_TOP', 'DOWN'
            similarity = abs(a-c)/max(a,c)
            depth = (min(a,c)-mid)/min(a,c)
            neck, extreme = mid, max(a,c)
        elif sequence == ('LOW','HIGH','LOW'):
            kind, side = 'DOUBLE_BOTTOM', 'UP'
            similarity = abs(a-c)/max(abs(a),abs(c))
            depth = (mid-max(a,c))/mid
            neck, extreme = mid, min(a,c)
        else:
            continue
        # Xu hướng phải tồn tại TRƯỚC pivot thứ nhất, không tự cho pass khi thiếu.
        if t0 < rule.trend_window:
            continue
        prev = float(b.at[t0-rule.trend_window, 'close'])
        prior = (float(b.at[t0,'close']) / prev - 1) if prev > 0 else 0
        trend_ok = prior >= rule.min_prior_trend if side == 'DOWN' else prior <= -rule.min_prior_trend
        if not trend_ok or similarity > rule.max_similarity or depth < rule.min_depth:
            continue
        # Bắt đầu nhận diện khi pivot thứ hai ĐÃ ĐƯỢC XÁC NHẬN.
        available = max(int(x) for x in tri.confirmed_idx)
        if available >= len(b):
            continue
        # Nếu giá đã phá neckline khi pivot cuối vẫn chưa được biết, loại vì không giao dịch kịp.
        if side == 'DOWN' and (b.iloc[t2+1:available].close < neck*(1-rule.breakout_buffer)).any():
            continue
        if side == 'UP' and (b.iloc[t2+1:available].close > neck*(1+rule.breakout_buffer)).any():
            continue
        status, breakout_idx, invalid_idx, rvol_at_break = 'CANDIDATE', None, None, None
        last = min(len(b), available + rule.max_wait + 1)
        for t in range(available, last):
            price = float(b.at[t,'close'])
            if (side == 'DOWN' and price > extreme*(1+rule.invalid_buffer)) or (side == 'UP' and price < extreme*(1-rule.invalid_buffer)):
                status, invalid_idx = 'INVALIDATED', t
                break
            crossed = price < neck*(1-rule.breakout_buffer) if side == 'DOWN' else price > neck*(1+rule.breakout_buffer)
            if crossed:
                ref = b.iloc[max(0,t-20):t].volume
                avgvol = float(ref.mean()) if len(ref) >= 10 else 0
                rvol = float(b.at[t,'volume']) / avgvol if avgvol > 0 else 0
                rvol_at_break = round(rvol, 2)
                if rvol >= rule.min_rvol_breakout:
                    status, breakout_idx = 'CONFIRMED', t
                else:
                    status, breakout_idx = 'BREAKOUT_WEAK', t
                break
        else:
            if last < len(b):
                status = 'EXPIRED'
        results.append({
            'pattern':kind, 'label':TERMS[kind], 'direction':side,
            'start_date':days[t0], 'middle_date':days[tm], 'second_date':days[t2],
            'available_date':days[available], 'status':status,
            'breakout_date':days[breakout_idx] if breakout_idx is not None else None,
            'invalid_date':days[invalid_idx] if invalid_idx is not None else None,
            'p1':a, 'pmid':mid, 'p2':c, 'neckline':neck,
            'similarity_pct':round(100*similarity,2),
            'depth_pct':round(100*depth,2),
            'prior_trend_pct':round(100*prior,2),
            'breakout_rvol':rvol_at_break
        })
    return pd.DataFrame(results)


def plot_double_pattern(bars: pd.DataFrame, event: dict):
    """Biểu đồ một sự kiện duy nhất: 3 pivot, đường cổ có giới hạn, breakout và volume.

    Không suy ra điểm neo mới từ đường giá; sử dụng đúng các điểm detector đã lưu.
    """
    from plotly.subplots import make_subplots

    b = bars.sort_values('trading_date').reset_index(drop=True).copy()
    b['trading_date'] = b['trading_date'].astype(str)
    days = b.trading_date.tolist()
    pos = {date: i for i, date in enumerate(days)}
    required = ('start_date', 'middle_date', 'second_date', 'available_date')
    if any(str(event.get(c)) not in pos for c in required):
        raise ValueError('Không tìm thấy các điểm neo của mẫu hình trong dữ liệu giá')

    start = pos[str(event['start_date'])]
    mid = pos[str(event['middle_date'])]
    second = pos[str(event['second_date'])]
    available = pos[str(event['available_date'])]
    assert start < mid < second <= available, 'Thứ tự các điểm neo không hợp lệ'

    breakout = event.get('breakout_date')
    invalid = event.get('invalid_date')
    bdate = str(breakout) if pd.notna(breakout) and str(breakout) in pos else None
    idate = str(invalid) if pd.notna(invalid) and str(invalid) in pos else None
    end_anchor = pos[bdate] if bdate else (pos[idate] if idate else available)
    left = max(0, start - 18)
    right = min(len(b), max(second + 9, end_anchor + 13))
    sub = b.iloc[left:right]
    x = sub.trading_date.tolist()

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.025,
                        row_heights=[0.78, 0.22])
    fig.add_trace(go.Candlestick(x=x, open=sub.open, high=sub.high, low=sub.low,
                                 close=sub.close, name='Nến OHLC',
                                 increasing_line_color='#159b83',
                                 decreasing_line_color='#e34f50'), row=1, col=1)
    is_top = str(event['pattern']) == 'DOUBLE_TOP'
    labels = ('Đỉnh 1', 'Đáy giữa', 'Đỉnh 2') if is_top else ('Đáy 1', 'Đỉnh giữa', 'Đáy 2')
    coords = [(str(event['start_date']), float(event['p1'])),
              (str(event['middle_date']), float(event['pmid'])),
              (str(event['second_date']), float(event['p2']))]
    fig.add_trace(go.Scatter(x=[z[0] for z in coords], y=[z[1] for z in coords],
                             text=labels, textposition=('top center' if is_top else 'bottom center'),
                             mode='lines+markers+text', name='Các điểm cấu thành',
                             line=dict(color='#c58c1c', width=3),
                             marker=dict(size=10, color='#c58c1c'),
                             hovertemplate='%{text}: %{y:,.2f}<extra></extra>'), row=1, col=1)

    neck = float(event['neckline'])
    # Đường cổ chỉ kéo từ đáy/đỉnh giữa đến ngày phá vỡ hoặc ngày kết thúc.
    neck_end = max(mid + 1, end_anchor)
    fig.add_trace(go.Scatter(x=[days[mid], days[neck_end]], y=[neck, neck],
                             mode='lines', name='Đường viền cổ',
                             line=dict(color='#ab4db4', width=2.6, dash='dash'),
                             hovertemplate='Đường viền cổ: %{y:,.2f}<extra></extra>'), row=1, col=1)

    if bdate:
        px = float(b.at[pos[bdate], 'close'])
        weak = str(event.get('status')) == 'BREAKOUT_WEAK'
        label = 'Phá vỡ - KL yếu' if weak else 'Phá vỡ viền cổ'
        fig.add_trace(go.Scatter(x=[bdate], y=[px], mode='markers+text', text=[label],
                                 textposition='bottom center' if is_top else 'top center',
                                 name='Điểm phá vỡ',
                                 marker=dict(symbol='diamond', size=13,
                                             color='#d97706' if weak else '#b64252')), row=1, col=1)
    if idate:
        px = float(b.at[pos[idate], 'close'])
        fig.add_trace(go.Scatter(x=[idate], y=[px], mode='markers+text',
                                 text=['Mất hiệu lực'], textposition='top center',
                                 name='Mất hiệu lực', marker=dict(symbol='x', size=12,
                                                                color='#d64545')), row=1, col=1)

    vol = pd.to_numeric(sub.volume, errors='coerce')
    color = ['#159b83' if float(c) >= float(o) else '#e34f50'
             for o, c in zip(sub.open, sub.close)]
    fig.add_trace(go.Bar(x=x, y=vol, marker_color=color,
                         opacity=0.65, name='Khối lượng'), row=2, col=1)
    avg20 = vol.rolling(window=20, min_periods=10).mean()
    fig.add_trace(go.Scatter(x=x, y=avg20, name='KL trung bình 20 phiên',
                             line=dict(color='#d19a35', width=1.8)), row=2, col=1)

    min_y = float(pd.to_numeric(sub.low).min())
    max_y = float(pd.to_numeric(sub.high).max())
    fig.add_trace(go.Scatter(x=[days[available], days[available]],
                             y=[min_y, max_y], mode='lines', name='Ngày có thể nhận diện',
                             line=dict(color='#687989', width=1.6, dash='dot')),
                  row=1, col=1)
    label = TERMS.get(str(event['pattern']), str(event['pattern']))
    fig.update_layout(height=665, title=f"{label} · {event['status']} · {event['available_date']}",
                      xaxis_rangeslider_visible=False, hovermode='x unified',
                      margin=dict(l=12, r=15, t=66, b=20),
                      legend=dict(orientation='h', y=-0.12))
    fig.update_xaxes(type='category', tickangle=-35)
    fig.update_yaxes(title_text='Giá', row=1, col=1)
    fig.update_yaxes(title_text='KL', row=2, col=1)
    return fig

if __name__ == '__main__':
    print('Bản thử chỉ đọc. Mở Chart Analyzer trong SmartSignal để xem biểu đồ kiểm chứng.')
