"""SmartSignal – sandbox visual preview of D3 shape connections. READ-ONLY SQLite.
Run from project root: python -m streamlit run scripts/chart_pattern_preview.py
No writes to D1–D8 and no change to existing smart_radar_app.py.
"""
from __future__ import annotations
import json
import math
import sqlite3
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

ROOT=Path(__file__).resolve().parent.parent
DB=ROOT/'data'/'smartsignal.db'
SHAPES=('DESCENDING_TRIANGLE','ASCENDING_TRIANGLE','SYMMETRICAL_TRIANGLE',
        'DOUBLE_BOTTOM','DOUBLE_TOP','TRIPLE_BOTTOM','TRIPLE_TOP',
        'HEAD_SHOULDERS','INVERSE_HEAD_SHOULDERS','RECTANGLE',
        'RISING_WEDGE','FALLING_WEDGE')
NAME={
 'DESCENDING_TRIANGLE':'Tam giác rào chắn giảm', 'ASCENDING_TRIANGLE':'Tam giác rào chắn tăng',
 'SYMMETRICAL_TRIANGLE':'Tam giác cân', 'DOUBLE_BOTTOM':'Hai đáy', 'DOUBLE_TOP':'Hai đỉnh',
 'TRIPLE_BOTTOM':'Ba đáy','TRIPLE_TOP':'Ba đỉnh','HEAD_SHOULDERS':'Vai–Đầu–Vai',
 'INVERSE_HEAD_SHOULDERS':'Vai–Đầu–Vai ngược','RECTANGLE':'Hình chữ nhật',
 'RISING_WEDGE':'Nêm tăng','FALLING_WEDGE':'Nêm giảm'}
WHITE='#f8fafc'; UPPER='#aa7cff'; LOWER='#48d6ba'; BG='#101827'

@st.cache_data(show_spinner=False)
def load_events(db_mtime):
    with sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro',uri=True) as con:
        return pd.read_sql_query(
            "SELECT event_id,symbol,pattern,start_date,end_date,available_date,latest_status,"
            "status_date,attributes_json FROM pattern_events WHERE category='S8' ORDER BY available_date DESC",con)

@st.cache_data(show_spinner=False)
def load_bars(symbol,db_mtime):
    with sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro',uri=True) as con:
        g=pd.read_sql_query('SELECT trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',con,params=(symbol,))
    g['trading_date']=g['trading_date'].astype(str)
    return g.reset_index(drop=True)

def get_nodes(meta,bars):
    out=[]
    for item in meta.get('anchors',[]):
        try:
            index=int(item['index']); price=float(item['price'])
            if 0<=index<len(bars) and math.isfinite(price):
                out.append((index,str(bars.at[index,'trading_date']),price,str(item.get('label',''))))
        except (TypeError,KeyError,ValueError):
            pass
    # Only 1 node per index, always chronological.
    return list({i:(i,date,price,label) for i,date,price,label in sorted(out)}.values())

def draw_real_points(fig, nodes, show_zigzag=True, show_points=True):
    if not nodes: return
    x=[x[1] for x in nodes];y=[x[2] for x in nodes]
    if show_zigzag and len(nodes)>=2:
        fig.add_trace(go.Scatter(x=x,y=y,mode='lines',line=dict(color='#17243a',width=10),
            hoverinfo='skip',showlegend=False),row=1,col=1)
        fig.add_trace(go.Scatter(x=x,y=y,mode='lines',line=dict(color=WHITE,width=5),
            name='Nối điểm A → B → C → D (pivot thực tế)',hoverinfo='skip'),row=1,col=1)
    if show_points:
        for i,(idx,date,price,label) in enumerate(nodes):
            letter=chr(ord('A')+i) if i<26 else str(i+1)
            fig.add_trace(go.Scatter(x=[date],y=[price],mode='markers+text',text=[letter],
               textposition='top center',textfont=dict(size=17,color=WHITE,family='Arial Black'),
               marker=dict(size=11,color='#93c5fd',line=dict(color=BG,width=2)),
               name=f'{letter}: {label}',hovertemplate=f'{letter} · {label}<br>%{{x}}<br>%{{y:,.0f}}<extra></extra>'),row=1,col=1)

def draw_edges(fig,meta,bars,end_idx):
    count=0
    for key,title,color in [('upper_points','Kháng cự',UPPER),('lower_points','Hỗ trợ',LOWER),('neck_points','Neckline','#ffa94d')]:
        pts=meta.get(key)
        if not isinstance(pts,list) or len(pts)!=2: continue
        try:
            (i1,p1),(i2,p2)=pts
            i1,i2=int(i1),int(i2);p1,p2=float(p1),float(p2)
            if i1==i2 or min(i1,i2)<0 or max(i1,i2)>=len(bars):continue
            # Extend only until the last observed anchor / pattern end, never use future point estimates.
            j=max(i1,i2,end_idx)
            j=min(j,len(bars)-1)
            yj=p1+(p2-p1)*(j-i1)/(i2-i1)
            fig.add_trace(go.Scatter(x=[bars.at[i1,'trading_date'],bars.at[j,'trading_date']],
                y=[p1,yj],mode='lines',line=dict(color=color,width=3,dash='dash' if key=='neck_points' else 'solid'),
                name=title,hovertemplate=f'{title}: %{{y:,.0f}}<extra></extra>'),row=1,col=1)
            count+=1
        except (TypeError,ValueError,IndexError,ZeroDivisionError,KeyError):pass
    return count

def render_chart(g,ev,meta,window_before,window_after,show_zigzag,show_edges):
    nodes=get_nodes(meta,g)
    valid_dates=set(g.trading_date)
    start_pos=int(g.index[g.trading_date==ev['start_date']][0]) if ev['start_date'] in valid_dates else max(0,len(g)-100)
    end_pos=int(g.index[g.trading_date==ev['available_date']][0]) if ev['available_date'] in valid_dates else len(g)-1
    lo=max(0,min(start_pos,*([n[0] for n in nodes] or [start_pos]))-window_before)
    hi=min(len(g)-1,max(end_pos,*([n[0] for n in nodes] or [end_pos]))+window_after)
    d=g.iloc[lo:hi+1].copy()
    x=d.trading_date.astype(str).tolist()
    fig=make_subplots(rows=4,cols=1,shared_xaxes=True,vertical_spacing=.035,
        row_heights=[.60,.13,.14,.13],subplot_titles=('Giá cổ phiếu · Điểm cấu trúc A–B–C–D','Khối lượng','RSI (14)','MACD (12,26,9)'))
    fig.add_trace(go.Candlestick(x=x,open=d.open,high=d.high,low=d.low,close=d.close,
        increasing_line_color='#36d2aa',increasing_fillcolor='#1ba988',
        decreasing_line_color='#fb6577',decreasing_fillcolor='#dd4d66',
        name='Giá 1D'),row=1,col=1)
    close=g.close.astype(float)
    ema20=close.ewm(span=20,adjust=False).mean(); ema50=close.ewm(span=50,adjust=False).mean()
    fig.add_trace(go.Scatter(x=x,y=ema20.iloc[lo:hi+1],line=dict(color='#fbbf24',width=1.7),name='EMA20'),row=1,col=1)
    fig.add_trace(go.Scatter(x=x,y=ema50.iloc[lo:hi+1],line=dict(color='#9f89ff',width=1.7),name='EMA50'),row=1,col=1)
    node_visible=[n for n in nodes if lo<=n[0]<=hi]
    draw_real_points(fig,node_visible,show_zigzag)
    if show_edges:draw_edges(fig,meta,g,max([n[0] for n in nodes] or [end_pos]))
    colors=['#1ba988' if c>=o else '#dd4d66' for o,c in zip(d.open,d.close)]
    fig.add_trace(go.Bar(x=x,y=d.volume,marker_color=colors,name='Khối lượng'),row=2,col=1)
    delta=close.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean();loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+gain/loss.replace(0,float('nan')))
    fig.add_trace(go.Scatter(x=x,y=rsi.iloc[lo:hi+1],line=dict(color='#b49cff',width=2),name='RSI'),row=3,col=1)
    for r in [30,70]:fig.add_hline(y=r,line=dict(color='#718096',dash='dot',width=1),row=3,col=1)
    macd=close.ewm(span=12,adjust=False).mean()-close.ewm(span=26,adjust=False).mean()
    sig=macd.ewm(span=9,adjust=False).mean()
    fig.add_trace(go.Bar(x=x,y=(macd-sig).iloc[lo:hi+1],marker_color='#768aa9',name='MACD Histogram'),row=4,col=1)
    fig.add_trace(go.Scatter(x=x,y=macd.iloc[lo:hi+1],line=dict(color='#39a4ff',width=1.5),name='MACD'),row=4,col=1)
    fig.add_trace(go.Scatter(x=x,y=sig.iloc[lo:hi+1],line=dict(color='#ffb347',width=1.5),name='Signal'),row=4,col=1)
    fig.update_layout(height=900,paper_bgcolor=BG,plot_bgcolor=BG,font=dict(color='#e4ebf6',size=15),
        legend=dict(orientation='h',y=-.08,x=0,font=dict(size=13)),
        margin=dict(t=62,l=35,r=20,b=45),xaxis_rangeslider_visible=False,
        hovermode='x unified')
    fig.update_xaxes(type='category',showgrid=True,gridcolor='#28334b',nticks=12,
                     showline=True,linecolor='#3b465e')
    fig.update_yaxes(gridcolor='#29344b',zerolinecolor='#42506b')
    fig.update_annotations(font=dict(size=16,color='#e4ebf6'))
    return fig,nodes

st.set_page_config(page_title='SmartSignal · Demo đường nối mẫu hình',page_icon='📈',layout='wide')
st.markdown('''<style>
html,body,[class*="css"],.stApp{font-family:Arial,sans-serif!important;font-size:17px!important}
.stApp{background:#f3f4ff;color:#17223b}
h1,h2,h3{color:#23194f!important}
[data-testid="stWidgetLabel"] p{font-size:17px!important;font-weight:700!important}
</style>''',unsafe_allow_html=True)
st.title('Chart Analyzer · Xem thử đường nối A–B–C–D')
st.write('**Đường trắng:** nối pivot D3 theo thứ tự thời gian. **Đường tím / xanh:** kháng cự / hỗ trợ. Không thêm điểm giả để ép hình tam giác.')
if not DB.exists():
    st.error(f'Không thấy database: {DB}. Chép file preview vào scripts trong dự án SmartSignal thật và chạy từ thư mục gốc.')
    st.stop()
mtime=DB.stat().st_mtime
all_events=load_events(mtime)
pattern_options=[k for k in SHAPES if k in set(all_events.pattern)]
if not pattern_options:
    st.warning('Chưa tìm thấy mẫu hình giá D3 có đủ dữ liệu.');st.stop()
c1,c2,c3=st.columns([1.3,1,1])
with c1:
    kind=st.selectbox('Loại mẫu hình giá',pattern_options,index=pattern_options.index('DESCENDING_TRIANGLE') if 'DESCENDING_TRIANGLE' in pattern_options else 0,
                      format_func=lambda k:NAME.get(k,k))
    sub=all_events[all_events.pattern==kind]
with c2:
    syms=sorted(sub.symbol.unique().tolist())
    sym=st.selectbox('Mã cổ phiếu',syms,index=syms.index('DPM') if 'DPM' in syms else 0)
with c3:
    se=sub[sub.symbol==sym].reset_index(drop=True)
    ix=st.selectbox('Sự kiện D3',list(range(len(se))),format_func=lambda i:f"{se.at[i,'available_date']} · {se.at[i,'latest_status']} · từ {se.at[i,'start_date']}")
ev=se.iloc[ix].to_dict()
try:meta=json.loads(ev.get('attributes_json') or '{}')
except (ValueError,TypeError):meta={}
g=load_bars(sym,mtime)
c4,c5,c6,c7=st.columns([1.1,1.1,1.2,1.2])
with c4:before=st.slider('Số phiên trước mẫu hình',5,70,22,5)
with c5:after=st.slider('Số phiên sau ngày nhận diện',0,70,15,5)
with c6:zig=st.checkbox('Nối A–B–C–D bằng nét trắng',value=True)
with c7:edges=st.checkbox('Hiện kháng cự / hỗ trợ',value=True)
fig,nodes=render_chart(g,ev,meta,before,after,zig,edges)
st.plotly_chart(fig,use_container_width=True)
st.subheader('Giải thích từng điểm neo thực tế')
if not nodes:
    st.warning('D3 chưa lưu điểm cấu thành (anchors). Không thể nối đường hợp lệ.')
else:
    for i,(_,date,price,label) in enumerate(nodes):
        st.write(f"**{chr(65+i)} · {label or 'Pivot'}** — Ngày {date}, giá {price:,.0f} VND")
    if kind.endswith('TRIANGLE') and len(nodes)<4:
        st.warning('Cần kiểm tra thêm: ít hơn 4 pivot hợp lệ để dựng đủ 2 đường biên tam giác.')
    elif kind.endswith('TRIANGLE'):
        st.info('Đường nối A–B–C–D là zigzag giữa các pivot đã lưu. Tính đúng/sai của mô hình vẫn cần kiểm định riêng theo độ dốc hai đường biên, số lần chạm và breakout.')
st.caption('BẢN DEMO CHỈ ĐỌC SQLite. Không dùng nhãn D4 Thành công/Thất bại để vẽ đường, không dựa vào dữ liệu tương lai để dựng pivot.')
