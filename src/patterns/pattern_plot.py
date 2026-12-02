"""Plotly views of the SAME event data detected by patterns_day3; no extra detector.
Use from smart_radar_app.py within the existing Chart Analyzer.
"""
import json
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

try:
    from .patterns_day3 import TERMS, S7, line
except ModuleNotFoundError:
    from .patterns_day3 import TERMS, S7, line


def detailed_chart(bars, event, history=None):
    if isinstance(event, pd.Series):event=event.to_dict()
    b=bars.sort_values('trading_date').reset_index(drop=True).copy()
    b['trading_date']=b.trading_date.astype(str)
    dates=b.trading_date.tolist();pos={d:i for i,d in enumerate(dates)}
    for k in ('start_date','end_date','available_date'):
        if str(event.get(k)) not in pos:
            raise ValueError(f'Không tìm thấy ngày {k} của mẫu hình trong nến')
    begin=pos[str(event['start_date'])];end=pos[str(event['end_date'])]
    available=pos[str(event['available_date'])]
    status_end=pos.get(str(event.get('status_date')),available)
    x0=max(0,begin-25);x1=min(len(b),max(end+15,status_end+12))
    g=b.iloc[x0:x1].copy()
    aux=event.get('attributes_json') or '{}'
    aux=json.loads(aux) if isinstance(aux,str) else aux
    aux=aux if isinstance(aux,dict) else {}
    fig=make_subplots(rows=2,cols=1,shared_xaxes=True,vertical_spacing=.05,
        row_heights=[.76,.24],subplot_titles=('Giá và điểm cấu thành','Khối lượng'))
    fig.add_trace(go.Candlestick(x=g.trading_date,open=g.open,high=g.high,
       low=g.low,close=g.close,name='Nến OHLC',
       increasing_line_color='#149f83',decreasing_line_color='#e04c50'),row=1,col=1)
    fig.add_trace(go.Bar(x=g.trading_date,y=g.volume,name='Khối lượng',
       marker_color=['#149f83' if c>=o else '#e04c50'
                     for o,c in zip(g.open,g.close)]),row=2,col=1)
    fig.add_trace(go.Scatter(x=g.trading_date,y=g.volume.rolling(20,min_periods=1).mean(),
       mode='lines',line=dict(color='#d99a21',width=1.5),name='KL trung bình 20'),row=2,col=1)
    anchors=aux.get('anchors',[])
    points=[p for p in anchors if isinstance(p,dict) and 0<=int(p.get('index',-1))<len(b)]
    points.sort(key=lambda p:int(p['index']))
    if points:
        fig.add_trace(go.Scatter(x=[dates[int(p['index'])] for p in points],
          y=[float(p['price']) for p in points],mode=('markers+text' if event['pattern'] in S7 else 'lines+markers+text'),
          name='Điểm cấu thành',text=[p.get('label','') for p in points],
          textposition='top center',line=dict(color='#cd901b',width=2.4),
          marker=dict(size=9,color='#cd901b')),row=1,col=1)
    # S7 highlights exact candle(s) only; no unsupported trendline.
    if event['pattern'] in S7:
        for i in aux.get('candle_indices',[]):
            if x0<=i<x1:
                fig.add_vrect(x0=dates[max(0,i-1)],x1=dates[min(len(b)-1,i+1)],fillcolor='#e8ab45',
                              opacity=.18,line_width=2,line_color='#bd8e28',row=1,col=1)
    else:
        lines=[('upper_points','Kháng cự','#cc6666'),
               ('lower_points','Hỗ trợ','#168e76'),
               ('neck_points','Đường viền cổ','#ac4cbc')]
        drew=set()
        for key,title,color in lines:
            ps=aux.get(key)
            if not isinstance(ps,list) or len(ps)<2:continue
            try:
                a=max(x0,int(ps[0][0]));z=min(x1-1,max(end,status_end))
                if z<a:continue
                xx=list(range(a,z+1))
                yy=[line(ps,k) for k in xx]
                fig.add_trace(go.Scatter(x=[dates[k] for k in xx],y=yy,
                    mode='lines',name=title,
                    line=dict(color=color,width=2,dash='dash')),row=1,col=1)
                drew.add(key)
            except (ValueError,TypeError,IndexError):continue
        if 'neck_points' not in drew and aux.get('neckline') is not None:
            lo=max(x0,begin);hi=min(x1-1,max(end,status_end))
            fig.add_trace(go.Scatter(x=[dates[lo],dates[hi]],
                y=[aux['neckline']]*2,name='Đường viền cổ',mode='lines',
                line=dict(color='#ac4cbc',dash='dash',width=2)),row=1,col=1)
        if not drew and aux.get('neckline') is None:
            if pd.notna(event.get('upper_level')):
                fig.add_trace(go.Scatter(x=[dates[begin],dates[min(x1-1,max(end,status_end))]],
                  y=[event['upper_level']]*2,name='Kháng cự',mode='lines',
                  line=dict(color='#ca6666',dash='dash')),row=1,col=1)
            if pd.notna(event.get('lower_level')):
                fig.add_trace(go.Scatter(x=[dates[begin],dates[min(x1-1,max(end,status_end))]],
                  y=[event['lower_level']]*2,name='Hỗ trợ',mode='lines',
                  line=dict(color='#168e76',dash='dash')),row=1,col=1)
        pole=aux.get('pole_points')
        if pole and len(pole)==2:
            fig.add_trace(go.Scatter(x=[dates[int(z[0])] for z in pole],
               y=[float(z[1]) for z in pole],mode='lines+markers',
               line=dict(color='#df9436',width=3),name='Cột cờ'),row=1,col=1)
    # Distinguish when event becomes knowable and when the breakout was confirmed.
    fig.add_vline(x=dates[available],line_width=1,line_dash='dot',
                  line_color='#536a9e',row=1,col=1)
    st=event.get('latest_status','')
    if st in ('CONFIRMED','BREAKOUT_WEAK') and status_end>=available and status_end<x1:
        fig.add_trace(go.Scatter(x=[dates[status_end]],
          y=[float(b.at[status_end,'close'])],name='Điểm phá vỡ',mode='markers+text',
          text=['Phá vỡ'],textposition='top center',
          marker=dict(color='#a83f48',size=11,symbol='diamond')),row=1,col=1)
    fig.update_layout(height=730,xaxis_rangeslider_visible=False,hovermode='x unified',
       title=f"{event['symbol']} · {TERMS.get(event['pattern'],event['pattern'])} · {st}",
       legend=dict(orientation='h',y=-.13),margin=dict(l=25,r=20,b=20,t=65))
    fig.update_xaxes(type='category',tickangle=-35)
    return fig
