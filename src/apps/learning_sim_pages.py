"""Beginner-focused educational pages; ONLY use bars already collected from SSI."""
from __future__ import annotations
import math, sqlite3
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
try:
    from engine import simulator_engine as sim
except ImportError:
    import simulator_engine as sim


def _list_symbols(db):
    with sqlite3.connect(f'file:{Path(db).resolve().as_posix()}?mode=ro',uri=True) as con:
        return [r[0] for r in con.execute('''SELECT symbol FROM daily_bars GROUP BY symbol
            HAVING COUNT(*)>=80 ORDER BY symbol''')]


def _bars(db,symbol):
    rows=sim.load_bars(db,symbol)
    return pd.DataFrame(rows)


def _candles(df,height=510,levels=None):
    fig=go.Figure()
    fig.add_trace(go.Candlestick(x=df.trading_date,open=df.open,high=df.high,low=df.low,close=df.close,
                                increasing_line_color='#158f72',decreasing_line_color='#db6071',name='Giá SSI'))
    fig.update_layout(height=height,template='plotly_white',xaxis_rangeslider_visible=False,margin=dict(l=10,r=10,t=25,b=10),
                      legend=dict(orientation='h',y=1.02),dragmode='pan',xaxis_title='Ngày giao dịch',yaxis_title='Giá (đơn vị theo dữ liệu SSI)')
    if levels:
        for name,price,color,dash in levels:
            fig.add_hline(y=price,line_dash=dash,line_color=color,line_width=1.6,
                          annotation_text=f'{name} {price:,.0f}',annotation_position='top left')
    st.plotly_chart(fig,use_container_width=True,config={'displaylogo':False})


def _indicators(close,vol):
    ma20=close.rolling(20,min_periods=20).mean()
    ma50=close.rolling(50,min_periods=50).mean()
    delta=close.diff(); up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean();dn=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+(up/dn.replace(0,float('nan'))))
    macd=close.ewm(span=12,adjust=False).mean()-close.ewm(span=26,adjust=False).mean()
    signal=macd.ewm(span=9,adjust=False).mean()
    v20=vol.rolling(20,min_periods=20).mean()
    return ma20,ma50,rsi,macd,signal,v20


def render_scenarios(db, events=None):
    """KBG 2.0: Ba kịch bản tăng, đi ngang, giảm."""
    st.markdown("### Kịch bản giá — KBG 2.0")
    st.caption("Phân tích theo dữ liệu OHLCV, ATR, EMA, RSI, MACD, RVOL và VN-Index. Không phải dự đoán chắc chắn.")

    syms = _list_symbols(db)
    if not syms:
        st.warning("Chưa có dữ liệu cổ phiếu.")
        return

    st.markdown("#### 1. Chọn cổ phiếu và phạm vi dữ liệu")

    c1, c2 = st.columns(2)

    with c1:
        sym = st.selectbox(
            "Cổ phiếu cần phân tích",
            syms,
            key="sc_sym",
            help="Chọn mã cổ phiếu muốn xây dựng kịch bản giá."
        )
        st.caption("Chọn mã để tải dữ liệu giá và các chỉ báo tương ứng.")

    with c2:
        window = st.select_slider(
            "Số phiên nhìn lại",
            options=[20, 30, 40, 60],
            value=20,
            key="sc_lookback",
            help="Số phiên lịch sử dùng để tính hỗ trợ và kháng cự."
        )
        st.caption("Phạm vi dữ liệu dùng để xác định đỉnh và đáy lịch sử khi không sử dụng vùng giá D3.")

    df = _bars(db, sym)
    required = {"trading_date", "open", "high", "low", "close", "volume"}
    if df.empty or not required.issubset(df.columns):
        st.error("Thiếu dữ liệu OHLCV.")
        return

    df = df.copy().sort_values("trading_date")
    df = df.drop_duplicates("trading_date").reset_index(drop=True)

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
    df["volume"] = df["volume"].fillna(0)

    if len(df) < max(60, window + 2):
        st.warning("Chưa đủ dữ liệu.")
        return

    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    volume = df["volume"].astype(float)

    ema20_s, ema50_s, rsi_s, macd_s, sig_s, v20_s = _indicators(close, volume)

    last = float(close.iloc[-1])
    ema20 = float(ema20_s.iloc[-1])
    ema50 = float(ema50_s.iloc[-1])
    rsi = float(rsi_s.iloc[-1]) if pd.notna(rsi_s.iloc[-1]) else 50
    macd = float(macd_s.iloc[-1]) if pd.notna(macd_s.iloc[-1]) else 0
    macd_sig = float(sig_s.iloc[-1]) if pd.notna(sig_s.iloc[-1]) else 0
    avg_vol = float(v20_s.iloc[-1]) if pd.notna(v20_s.iloc[-1]) else 0
    rvol = float(volume.iloc[-1] / avg_vol) if avg_vol > 0 else 0

    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs()
    ], axis=1).max(axis=1)

    atr_s = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    atr = float(atr_s.iloc[-1]) if pd.notna(atr_s.iloc[-1]) else 0

    if atr <= 0 or ema20 <= 0 or ema50 <= 0:
        st.warning("Không tính được ATR hoặc EMA.")
        return

    prior = df.iloc[-window-1:-1]
    resistance = float(prior["high"].max())
    support = float(prior["low"].min())
    level_source = f"Biên {window} phiên"

    # Ưu tiên biên giá mẫu hình D3 nếu có.
    d3 = []
    if events is not None and hasattr(events, "empty") and not events.empty:
        if "symbol" in events.columns:
            ev = (events.loc[events["symbol"].astype(str) == str(sym)].copy() if isinstance(events, pd.DataFrame) else events[str(sym)].copy())
            for row in ev.to_dict("records"):
                try:
                    hi = float(row["upper_level"])
                    lo = float(row["lower_level"])
                    if math.isfinite(hi) and math.isfinite(lo) and hi > lo > 0:
                        d3.append(row)
                except (KeyError, TypeError, ValueError):
                    pass

    if d3:
        labels = [
            f"{x.get('pattern', 'D3')} - {x.get('available_date', x.get('start_date', '?'))}"
            for x in d3[:20]
        ]
        st.markdown("#### 2. Mẫu hình kỹ thuật tham chiếu")

        pick = st.selectbox(
            "Chọn sự kiện mẫu hình D3",
            range(min(20, len(d3))),
            format_func=lambda i: labels[i],
            key="sc_d3_event",
            help="Chọn mẫu hình D3 đã được phát hiện trên cổ phiếu đang phân tích."
        )

        st.caption("Mẫu hình tham chiếu cung cấp biên giá trên và biên giá dưới để xây dựng vùng hỗ trợ/kháng cự.")

        use_d3 = st.checkbox(
            "Sử dụng vùng giá của mẫu hình D3",
            value=True,
            key="sc_use_d3",
            help="Bật để sử dụng upper_level và lower_level của mẫu hình đã chọn."
        )

        st.caption("BẬT: Lấy vùng giá từ mẫu hình D3. TẮT: Tính vùng giá từ OHLCV theo số phiên nhìn lại.")

        if use_d3:
            resistance = float(d3[pick]["upper_level"])
            support = float(d3[pick]["lower_level"])
            level_source = "Biên mẫu hình D3"

    if resistance <= support or support <= 0:
        st.warning("Vùng hỗ trợ/kháng cự không hợp lệ.")
        return

    # Bối cảnh VN-Index.
    market_state = "UNKNOWN"
    market_text = "Chưa có dữ liệu VN-Index"

    for index_symbol in ("VNINDEX", "VN-INDEX", "^VNINDEX"):
        try:
            ix = _bars(db, index_symbol)
            if ix.empty or "close" not in ix.columns:
                continue

            ix = ix.sort_values("trading_date").drop_duplicates("trading_date")
            ic = pd.to_numeric(ix["close"], errors="coerce").dropna()

            if len(ic) < 50:
                continue

            i20 = ic.ewm(span=20, adjust=False).mean().iloc[-1]
            i50 = ic.ewm(span=50, adjust=False).mean().iloc[-1]
            ilast = float(ic.iloc[-1])

            if ilast > i20 > i50:
                market_state = "UP"
                market_text = "VN-Index tích cực"
            elif ilast < i20 < i50:
                market_state = "DOWN"
                market_text = "VN-Index tiêu cực"
            else:
                market_state = "SIDE"
                market_text = "VN-Index trung tính"
            break
        except Exception:
            continue

    # Chấm điểm ba kịch bản.
    bull = (
        15 * (last > ema20)
        + 15 * (ema20 > ema50)
        + 10 * (50 <= rsi <= 70)
        + 10 * (macd > macd_sig)
        + 10 * (rvol >= 1.2)
        + 15 * (last >= resistance - 0.35 * atr)
        + 20 * (market_state == "UP")
        + 5 * (market_state == "SIDE")
    )

    bear = (
        15 * (last < ema20)
        + 15 * (ema20 < ema50)
        + 10 * (30 <= rsi <= 50)
        + 10 * (macd < macd_sig)
        + 10 * (rvol >= 1.2)
        + 15 * (last <= support + 0.35 * atr)
        + 20 * (market_state == "DOWN")
        + 5 * (market_state == "SIDE")
    )

    sideways = (
        30 * (abs(ema20 / ema50 - 1) <= 0.01)
        + 25 * (45 <= rsi <= 55)
        + 20 * (abs(last / ema20 - 1) <= 0.01)
        + 15 * (rvol < 1.1)
        + 10 * (market_state == "SIDE")
    )

    scores = {
        "Tăng": int(bull),
        "Đi ngang": int(sideways),
        "Giảm": int(bear)
    }
    best = max(scores, key=scores.get)

    # Ngưỡng xác nhận.
    trigger_up = resistance + 0.25 * atr
    trigger_down = max(0, support - 0.25 * atr)

    # Kịch bản tăng.
    buy_low = resistance + 0.10 * atr
    buy_high = resistance + 0.50 * atr
    buy = (buy_low + buy_high) / 2
    bull_stop = max(0, resistance - 0.80 * atr)
    bull_t1 = buy + 1.5 * atr
    bull_t2 = buy + 3.0 * atr
    bull_risk = buy - bull_stop

    # Kịch bản đi ngang.
    range_low = support + 0.10 * atr
    range_high = support + 0.40 * atr
    range_buy = (range_low + range_high) / 2
    range_stop = max(0, support - 0.60 * atr)
    range_t1 = (support + resistance) / 2
    range_t2 = max(0, resistance - 0.20 * atr)
    range_risk = range_buy - range_stop

    # Kịch bản giảm.
    sell_low = max(0, support - 0.50 * atr)
    sell_high = max(0, support - 0.10 * atr)
    sell = (sell_low + sell_high) / 2
    bear_stop = support + 0.80 * atr
    bear_t1 = max(0, sell - 1.5 * atr)
    bear_t2 = max(0, sell - 3.0 * atr)
    bear_risk = bear_stop - sell

    rr = lambda target, entry, risk: (abs(target-entry)/risk if risk > 0 else 0)

    st.caption(
        f"Dữ liệu đến {df.trading_date.iloc[-1]} | "
        f"Nguồn vùng giá: {level_source} | {market_text}"
    )

    a, b, c, d = st.columns(4)
    a.metric("Giá đóng cửa", f"{last:,.2f}")
    b.metric("ATR14", f"{atr:,.2f}", f"{atr/last*100:.2f}%")
    c.metric("EMA20 / EMA50", f"{ema20:,.2f} / {ema50:,.2f}")
    d.metric("RVOL20", f"{rvol:.2f} lần")

    st.markdown("#### Điểm đánh giá kịch bản")
    a, b, c = st.columns(3)
    a.metric("🟢 Tăng", f"{scores['Tăng']}/100")
    b.metric("🟡 Đi ngang", f"{scores['Đi ngang']}/100")
    c.metric("🔴 Giảm", f"{scores['Giảm']}/100")

    st.info(
        f"Kịch bản có điểm quy tắc cao nhất: {best}. "
        "Điểm số không phải xác suất xảy ra."
    )

    # Hiển thị ba kịch bản trước biểu đồ.
    st.markdown("#### Ba kịch bản giao dịch")

    a, b, c = st.columns(3)

    with a:
        with st.container(border=True):
            st.markdown("### 🟢 TĂNG")
            st.write(f"**Điều kiện xác nhận:** trên {trigger_up:,.2f}")
            st.write(f"**Vùng tham chiếu:** {buy_low:,.2f} – {buy_high:,.2f}")
            st.write(f"**Dừng lỗ:** {bull_stop:,.2f}")
            st.write(f"**Mục tiêu 1:** {bull_t1:,.2f}")
            st.write(f"**Mục tiêu 2:** {bull_t2:,.2f}")
            st.write(f"**R/R:** {rr(bull_t1,buy,bull_risk):.2f} / {rr(bull_t2,buy,bull_risk):.2f}")

    with b:
        with st.container(border=True):
            st.markdown("### 🟡 ĐI NGANG")
            st.write(f"**Biên dao động:** {support:,.2f} – {resistance:,.2f}")
            st.write(f"**Vùng quan sát:** {range_low:,.2f} – {range_high:,.2f}")
            st.write(f"**Dừng lỗ:** {range_stop:,.2f}")
            st.write(f"**Mục tiêu 1:** {range_t1:,.2f}")
            st.write(f"**Mục tiêu 2:** {range_t2:,.2f}")
            st.write(f"**R/R:** {rr(range_t1,range_buy,range_risk):.2f} / {rr(range_t2,range_buy,range_risk):.2f}")

    with c:
        with st.container(border=True):
            st.markdown("### 🔴 GIẢM")
            st.write(f"**Điều kiện xác nhận:** dưới {trigger_down:,.2f}")
            st.write(f"**Vùng theo dõi:** {sell_low:,.2f} – {sell_high:,.2f}")
            st.write(f"**Mức vô hiệu:** {bear_stop:,.2f}")
            st.write(f"**Mục tiêu 1:** {bear_t1:,.2f}")
            st.write(f"**Mục tiêu 2:** {bear_t2:,.2f}")
            st.write(f"**R/R:** {rr(bear_t1,sell,bear_risk):.2f} / {rr(bear_t2,sell,bear_risk):.2f}")

    if max(scores.values()) < 50:
        st.warning("Chưa có kịch bản đủ rõ ràng. Ưu tiên CHỜ xác nhận.")

    st.markdown("#### Biểu đồ kỹ thuật")

    view = df.tail(115)
    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=view.trading_date,
        open=view.open,
        high=view.high,
        low=view.low,
        close=view.close,
        name=sym
    ))

    fig.add_trace(go.Scatter(
        x=view.trading_date,
        y=ema20_s.tail(len(view)),
        name="EMA20",
        line=dict(color="#2563eb", width=1.5)
    ))

    fig.add_trace(go.Scatter(
        x=view.trading_date,
        y=ema50_s.tail(len(view)),
        name="EMA50",
        line=dict(color="#d97706", width=1.5)
    ))

    for name, price, color in [
        ("Hỗ trợ", support, "#0f9d8a"),
        ("Kháng cự", resistance, "#8b5cf6"),
        ("Xác nhận tăng", trigger_up, "#15803d"),
        ("Xác nhận giảm", trigger_down, "#dc2626")
    ]:
        fig.add_hline(
            y=price,
            line_dash="dash",
            line_color=color,
            annotation_text=f"{name}: {price:,.2f}"
        )

    fig.update_layout(
        height=560,
        template="plotly_white",
        xaxis_rangeslider_visible=False,
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", y=1.02),
        dragmode="pan",
        xaxis_title="Ngày giao dịch",
        yaxis_title="Giá"
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displaylogo": False}
    )

    with st.expander("Chi tiết các chỉ báo"):
        st.write(f"- RSI14: {rsi:.2f}")
        st.write(f"- MACD: {macd:.4f}")
        st.write(f"- MACD Signal: {macd_sig:.4f}")
        st.write(f"- RVOL20: {rvol:.2f}")
        st.write(f"- ATR14: {atr:.2f}")
        st.write(f"- VN-Index: {market_text}")
        st.write(f"- Hỗ trợ: {support:,.2f}")
        st.write(f"- Kháng cự: {resistance:,.2f}")

    st.caption(
        "KBG 2.0 chỉ phân tích dữ liệu và xây dựng kịch bản tham chiếu. "
        "Không tự động đặt lệnh, không ghi dữ liệu vào database và không "
        "thay đổi D3–D8."
    )




def render_paper(db):
    st.markdown('### 🎮 Phòng giao dịch ảo — học từng phiên')
    st.write('Bắt đầu với **100 triệu đồng tiền ảo**, chọn mã cổ phiếu, đặt lệnh sau khi xem phiên hiện tại. Bấm **Sang phiên tiếp theo** để biết giá và kết quả khớp. Không kết nối tài khoản giao dịch thật.')
    symbols=_list_symbols(db)
    if not symbols:st.warning('Chưa có đủ dữ liệu nến SSI để bắt đầu.');return
    sim.init(db)
    s_id=st.session_state.get('ss_paper_run')
    if s_id:
        try:s=sim.state(db,s_id)
        except (ValueError,sqlite3.Error):s_id=None;st.session_state.pop('ss_paper_run',None)
    if not s_id:
        a,b=st.columns(2)
        symbol=a.selectbox('Cổ phiếu để luyện tập',symbols,key='paper_new_sym')
        bars=sim.load_bars(db,symbol)
        max_start=len(bars)-2
        default=min(max_start,max(40,len(bars)-80))
        st.caption(f'Giá đóng cửa gốc trong SQLite: {bars[default]["close"]:,.2f}. Hãy kiểm tra đơn vị trước khi mô phỏng tiền ảo.')
        idx=b.select_slider('Ngày bắt đầu',options=list(range(25,max_start+1)),value=default,
                            format_func=lambda i:bars[i]['trading_date'],key='paper_start_index')
        unit=st.radio('Đơn vị giá trong SQLite (bắt buộc xác nhận)', ['Đồng/cổ phiếu', 'Nghìn đồng/cổ phiếu'], horizontal=True, key='paper_price_unit', help='Ví dụ giá 25.4 trong SQLite có nghĩa 25,4 nghìn đồng nếu chọn Nghìn đồng. Không đoán đơn vị để tránh sai vốn/lợi nhuận.')
        st.caption('Mỗi phiên luyện tập chỉ giao dịch một mã, không cho bán khống hoặc mua quá tiền ảo.')
        if st.button('Bắt đầu luyện tập',type='primary'):
            st.session_state['ss_paper_run']=sim.start(db,symbol,int(idx),1000 if unit.startswith('Nghìn') else 1);st.rerun()
        return
    s=sim.state(db,s_id)
    bars=sim.load_bars(db,s['symbol']);idx=int(s['cursor']);bar=bars[idx];mult=float(s['price_multiplier'])
    b1,b2,b3,b4=st.columns(4)
    b1.metric('Tiền mặt',f'{s["cash"]:,.0f} đ')
    b2.metric('Đang giữ',f'{s["shares"]:,} cp')
    b3.metric('Giá đóng cửa',f'{bar["close"]*mult:,.0f} đ')
    equity=float(s['cash'])+int(s['shares'])*bar['close']*mult
    b4.metric('Tổng tài sản ảo',f'{equity:,.0f} đ',delta=f'{100*(equity/sim.INITIAL_CASH-1):+.2f}%')
    st.caption(f'**{s["symbol"]} · phiên {bar["trading_date"]}** · giá đã quy đổi sang VND theo đơn vị m xác nhận. Mới xem đến ngày này, chưa biết giá các phiên sau. Lệnh chờ khớp ở MỞ CỬA phiên kế tiếp.')
    view=pd.DataFrame(bars[max(0,idx-75):idx+1])
    _candles(view,levels=[(n,float(s[n])/mult,'#b149ad' if n=='stop' else '#1b9f75','dash') for n in ('stop','target') if s[n] is not None])
    if s['pending_action']:
        st.warning(f'Đang có lệnh chờ: {"MUA" if s["pending_action"]=="BUY" else "BÁN"} {s["pending_qty"]:,} cp. Chưa được tính là đã khớp.')
        if st.button('Hủy lệnh chờ',key='paper_cancel'):
            sim.cancel_order(db,s_id);st.rerun()
    else:
        with st.form('paper_order'):
            st.markdown('**Tạo lệnh cho phiên giao dịch tiếp theo**')
            act=st.radio('Loại lệnh',['MUA','BÁN'],horizontal=True)
            col1,col2,col3=st.columns(3)
            qty=int(col1.number_input('Số lượng (lô 100)',min_value=100,step=100,value=100))
            stop=float(col2.number_input('Dừng lỗ dự kiến (0 = không đặt)',min_value=0.,value=0.,step=100.,format='%.0f',disabled=act=='BÁN'))
            target=float(col3.number_input('Chốt lời dự kiến (0 = không đặt)',min_value=0.,value=0.,step=100.,format='%.0f',disabled=act=='BÁN'))
            st.caption('Mua cộng 0,15% phí + 0,1% trượt giá; bán trừ 0,15% phí, 0,1% thuế bán và 0,1% trượt giá (giả định bài tập).')
            submitted=st.form_submit_button('Đặt lệnh ảo',type='primary')
        if submitted:
            try:
                if act=='MUA' and ((stop==0)!=(target==0)):
                    raise ValueError('Nhập cả Stop và Target hoặc để cả hai bằng 0')
                if act=='MUA' and stop>0 and not(stop<bar['close']*mult<target):
                    raise ValueError('Với lệnh mua, cần Stop < giá hiện tại < Target')
                sim.queue_order(db,s_id,'BUY' if act=='MUA' else 'SELL',qty,
                                stop if stop else None,target if target else None)
                st.success('Đã ghi nhận lệnh ảo, chưa khớp. Nhấn Sang phiên tiếp theo.')
                st.rerun()
            except (ValueError,sqlite3.Error) as ex:st.error(str(ex))
    c1,c2=st.columns([2,1])
    if c1.button('▶ Sang phiên tiếp theo',type='primary',use_container_width=True,disabled=idx>=len(bars)-1):
        try:
            notes=sim.advance(db,s_id)
            st.session_state['paper_last_notes']=notes
            st.rerun()
        except (ValueError,sqlite3.Error) as ex:st.error(str(ex))
    if c2.button('Kết thúc bài và tạo phiên mới',use_container_width=True):
        st.session_state.pop('ss_paper_run',None);st.session_state.pop('paper_last_notes',None);st.rerun()
    for note in st.session_state.get('paper_last_notes',[]):st.info(note)
    fills=sim.history(db,s_id)
    st.markdown('**Nhật ký khớp lệnh ảo**')
    if fills:
        t=pd.DataFrame(fills)
        st.dataframe(t[['trading_date','action','qty','fill_price','fee','tax','realized_pnl','reason']].rename(columns={
            'trading_date':'Ngày','action':'Lệnh','qty':'SL','fill_price':'Giá khớp mô phỏng','fee':'Phí','tax':'Thuế','realized_pnl':'Lãi/lỗ thực hiện','reason':'Lý do'}),hide_index=True,use_container_width=True)
    else:st.caption('Chưa có lệnh khớp.')
    with st.expander('Quy tắc và giới hạn của bài tập'):
        st.markdown('''- Dùng dữ liệu nến ngày SSI đã lưu; không biết thứ tự giao dịch trong ngày, do đó nếu cùng chạm stop và target sẽ ưu tiên stop.
- Lệnh được khớp mô phỏng tại giá mở cửa phiên sau, có trượt giá; giá thực tế có thể khác.
- Chỉ cho bán sau ít nhất hai phiên giao dịch kể từ phiên mua (mô phỏng giản lược T+2, chưa mô phỏng giờ thanh toán thực tế).
- Không có sổ lệnh, độ sâu thị trường, giới hạn biên độ, giao dịch lô lẻ và quy tắc khớp HOSE/HNX/UPCoM đầy đủ.
- Không đặt lệnh SSI, không phản ánh giao dịch thật và không dùng dữ liệu BCTC/nguồn ngoài SSI.''')


LESSONS=[
 ('Đọc nến','Một cây nến thể hiện giá mở, cao nhất, thấp nhất và đóng cửa của một phiên. Nến đơn lẻ không đủ xác định xu hướng.',
  'Nến Doji tự nó có chắc chắn báo đảo chiều không?',['Có','Không'],'Không','Doji chủ yếu phản ánh sự lưỡng lự; cần xu hướng trước đó và xác nhận.'),
 ('Xu hướng','Trong xu hướng tăng, giá thường hình thành các đỉnh và đáy cao dần. Xu hướng phải được kiểm tra trên nhiều phiên.',
  'Một phiên giá tăng có đủ kết luận xu hướng tăng không?',['Có','Không'],'Không','Cần chuỗi đỉnh-đáy và bối cảnh, không chỉ một phiên.'),
 ('Hỗ trợ và kháng cự','Hỗ trợ là vùng từng có lực mua đáng chú ý; kháng cự là vùng từng có lực bán đáng chú ý. Đây là vùng giá, không phải đường giá tuyệt đối.',
  'Giá vừa vượt kháng cự có chắc tiếp tục tăng không?',['Có','Không'],'Không','Có thể phá vỡ giả; nên xem đóng cửa, khối lượng và diễn biến sau đó.'),
 ('Mẫu hình giá','Hai đáy, Hai đỉnh, Tam giác... cần nhiều điểm neo và điều kiện xác nhận. Hình vẽ giống nhau chưa chắc cho tín hiệu như nhau.',
  'Hai đáy chưa vượt neckline thì đã xác nhận đảo chiều chưa?',['Rồi','Chưa'],'Chưa','Thông thường cần phá neckline theo bộ quy tắc đã chọn.'),
 ('Chỉ báo kỹ thuật','EMA, RSI và MACD đo các khía cạnh khác nhau của xu hướng/động lượng; nhiều chỉ báo có thể cùng dùng dữ liệu giá nên không hoàn toàn độc lập.',
  'RSI dưới 30 có chắc giá sẽ tăng ngay không?',['Có','Không'],'Không','Trong xu hướng giảm mạnh, RSI có thể ở vùng thấp lâu.'),
 ('Quản trị vốn','Mọi lệnh đều có rủi ro. Sử dụng stop, tỷ lệ lời/lỗ dự kiến và tỷ trọng vốn giúp tránh đặt cược toàn bộ vào một mẫu hình.',
  'Dừng lỗ đặt 5% có đảm bảo lỗ tối đa đúng 5% không?',['Có','Không'],'Không','Khoảng trống giá và trượt giá có thể khiến lỗ lớn hơn.'),
 ('Backtest','Backtest dùng quá khứ để kiểm tra quy tắc. Cần tính chi phí, tránh dùng dữ liệu tương lai, kiểm tra ngoài mẫu và rủi ro chọn lọc quá mức.',
  'Backtest có lãi có đảm bảo tương lai có lãi không?',['Có','Không'],'Không','Kết quả lịch sử không đảm bảo hiệu quả tương lai.')
]

def render_lessons():
    st.markdown('### 📚 Lộ trình nhập môn chứng khoán')
    st.write('Học từng khái niệm ngắn, kiểm tra hiểu bài, rồi chuyển sang Thư viện 32 mẫu hình và giao dịch ảo.')
    choices=[x[0] for x in LESSONS]
    lesson=st.selectbox('Chọn bài học',choices,key='learn_topic')
    i=choices.index(lesson);title,body,question,options,answer,explain=LESSONS[i]
    st.progress((i+1)/len(LESSONS),text=f'Bài {i+1}/{len(LESSONS)}')
    st.info(body)
    with st.form(f'quiz_{i}'):
        st.markdown('**Câu hỏi kiểm tra**')
        st.write(question)
        choice=st.radio('Đáp án',options,index=None,key=f'quiz_choice_{i}')
        submitted=st.form_submit_button('Kiểm tra đáp án')
    if submitted:
        if choice is None:st.warning('Hãy chọn một đáp án.')
        elif choice==answer:st.success('Đúng rồi! '+explain)
        else:st.error('Chưa đúng. '+explain)
    st.caption('Sau bài học, mở Thư viện 32 mẫu hình để xem từng cấu trúc, ví dụ và điều kiện xác nhận; mở Giao dịch ảo để luyện tập với giá SSI.')



def render_explainer(db,events=None):
    st.markdown('### 💬 Trợ lý giải thích bằng dữ liệu')
    st.write('Trợ lý quy tắc giúp đọc thị trường **không cần AI ngoài hay nguồn tin thứ ba**. Chỉ giải thích điều giá/khối lượng SSI và các chỉ báo tính ra thực sự hỗ trợ; không suy đoán nguyên nhân kinh tế.')
    syms=_list_symbols(db)
    if not syms:st.warning('Chưa có đủ dữ liệu SSI.');return
    sym=st.selectbox('Cổ phiếu muốn hiểu',syms,key='explainer_sym')
    df=_bars(db,sym);c=df.close.astype(float);v=df.volume.astype(float)
    ma20,ma50,rsi,macd,sig,v20=_indicators(c,v)
    vnow=float(v.iloc[-1]);last=float(c.iloc[-1]);prev=float(c.iloc[-2])
    delta=100*(last/prev-1) if prev else 0.
    a,b,c_col=st.columns(3)
    a.metric('Đóng cửa SSI',f'{last:,.0f}',delta=f'{delta:+.2f}%')
    b.metric('MA20',f'{ma20.iloc[-1]:,.0f}' if pd.notna(ma20.iloc[-1]) else 'Chưa đủ dữ liệu')
    c_col.metric('RSI (14)',f'{rsi.iloc[-1]:.1f}' if pd.notna(rsi.iloc[-1]) else 'Chưa đủ dữ liệu')
    st.caption(f'Ngày cuối: {df.trading_date.iloc[-1]}. Không có tin tức, không có BCTC, không có dữ liệu ngoài SSI.')
    with st.container(border=True):
        st.markdown('**Điều quan sát được**')
        if pd.notna(ma20.iloc[-1]):
            st.write('• Giá đang **trên** đường trung bình MA20, cho thấy mạnh hơn trung bình ngắn hạn.' if last>ma20.iloc[-1] else '• Giá đang **dưới** MA20, cho thấy yếu hơn trung bình ngắn hạn.')
        if pd.notna(rsi.iloc[-1]):
            r=float(rsi.iloc[-1]); msg=('RSI trên 70: động lượng đang mạnh, không có nghĩa giá chắc chắn giảm.' if r>70 else 'RSI dưới 30: động lượng đang yếu, không có nghĩa giá chắc chắn tăng.' if r<30 else 'RSI trong vùng 30–70: chưa nằm ở hai cực trị thường dùng.')
            st.write('• '+msg)
        st.write('• MACD đang **trên** đường tín hiệu.' if macd.iloc[-1]>sig.iloc[-1] else '• MACD đang **dưới** đường tín hiệu.')
        if pd.notna(v20.iloc[-1]) and v20.iloc[-1]>0:
            ratio=vnow/v20.iloc[-1]
            st.write(f'• Khối lượng phiên mới nhất bằng **{ratio:.2f} lần** trung bình 20 phiên.')
        st.write('**Điều chưa thể kết luận:** Không thể khẳng định nguyên nhân biến động, giá tương lai hoặc lệnh nên mua/bán chỉ từ những số này.')
    if events is not None and hasattr(events,'empty') and not events.empty and 'symbol' in events.columns:
        related=events[events.symbol==sym]
        if 'available_date' in related:related=related.sort_values('available_date',ascending=False)
        if not related.empty:
            st.write(f'SmartSignal đã lưu **{len(related):,}** lần nhận diện mẫu hình lịch sử trên mã này. Hãy qua Chart Analyzer để kiểm tra các điểm pivot và trạng thái thay vì chỉ nhìn tên mẫu hình.')
