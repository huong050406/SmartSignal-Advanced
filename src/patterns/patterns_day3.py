"""SmartSignal: 32 S7/S8 pattern detectors (research rules, no future leakage).

Use: python -m scripts.patterns_day3 --dry-run
     python -m scripts.audit_patterns_day3
     python -m scripts.patterns_day3 --apply

All 32 codes from the existing Day3 catalog are preserved. Anchors & confirm
rules are model assumptions, not fixed numerical criteria quoted from slides.
No investment recommendation. --apply backs up the SQLite database and rewrites
ONLY pattern_events and pattern_status_history. Recompute D4-D8 afterwards.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import shutil
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
REPORT = ROOT / 'data' / 'reports'

# 19 S8 patterns, 13 S7 patterns.
S8 = ('DOUBLE_TOP','DOUBLE_BOTTOM','TRIPLE_TOP','TRIPLE_BOTTOM',
      'HEAD_SHOULDERS','INVERSE_HEAD_SHOULDERS','ASCENDING_TRIANGLE',
      'DESCENDING_TRIANGLE','SYMMETRICAL_TRIANGLE','RECTANGLE',
      'BULL_FLAG','BEAR_FLAG','BULL_PENNANT','BEAR_PENNANT',
      'RISING_WEDGE','FALLING_WEDGE','CUP_HANDLE','ROUNDING_TOP','ROUNDING_BOTTOM')
S7 = ('DOJI','HAMMER','INVERTED_HAMMER','HANGING_MAN','SHOOTING_STAR',
      'BULLISH_ENGULFING','BEARISH_ENGULFING','BULLISH_HARAMI',
      'BEARISH_HARAMI','MORNING_STAR','EVENING_STAR','PIERCING',
      'DARK_CLOUD_COVER')
TERMS = {
 'DOUBLE_TOP':'Mô hình Hai đỉnh','DOUBLE_BOTTOM':'Mô hình Hai đáy',
 'TRIPLE_TOP':'Mô hình Ba đỉnh','TRIPLE_BOTTOM':'Mô hình Ba đáy',
 'HEAD_SHOULDERS':'Mô hình Vai – Đầu – Vai',
 'INVERSE_HEAD_SHOULDERS':'Mô hình Vai – Đầu – Vai nghịch đảo',
 'ASCENDING_TRIANGLE':'Mô hình Tam giác rào chắn tăng',
 'DESCENDING_TRIANGLE':'Mô hình Tam giác rào chắn giảm',
 'SYMMETRICAL_TRIANGLE':'Mô hình Tam giác cân',
 'RECTANGLE':'Mô hình Hình chữ nhật',
 'BULL_FLAG':'Mô hình Cờ tăng','BEAR_FLAG':'Mô hình Cờ giảm',
 'BULL_PENNANT':'Mô hình Cờ đuôi nheo tăng',
 'BEAR_PENNANT':'Mô hình Cờ đuôi nheo giảm',
 'RISING_WEDGE':'Mô hình Nêm tăng','FALLING_WEDGE':'Mô hình Nêm giảm',
 'CUP_HANDLE':'Mô hình Cái cốc và Tay cầm',
 'ROUNDING_TOP':'Mô hình Đỉnh vòm','ROUNDING_BOTTOM':'Mô hình Đáy chén',
 'DOJI':'Nến Doji','HAMMER':'Nến Búa','INVERTED_HAMMER':'Nến Búa ngược',
 'HANGING_MAN':'Nến Người treo cổ','SHOOTING_STAR':'Nến Sao băng',
 'BULLISH_ENGULFING':'Nến Nhấn chìm tăng (Bullish Engulfing)',
 'BEARISH_ENGULFING':'Nến Nhấn chìm giảm (Bearish Engulfing)',
 'BULLISH_HARAMI':'Nến Harami tăng','BEARISH_HARAMI':'Nến Harami giảm',
 'MORNING_STAR':'Nến Sao Mai','EVENING_STAR':'Nến Sao Hôm',
 'PIERCING':'Nến Xuyên thấu tăng','DARK_CLOUD_COVER':'Nến Mây đen bao phủ'
}
assert len(S7)==13 and len(S8)==19 and len(TERMS)==32

# These are configurable experimental coding assumptions, NOT textbook constants.
CFG = dict(trend_bars=18, min_trend_pct=.04, swing_gap=4, max_swing_gap=48,
           top_similarity=.035, depth_min=.045, triple_similarity=.05,
           breakout_buffer=.003, invalid_buffer=.015,
           breakout_rvol=1.2, max_wait=50, line_flat=.0015,
           min_pattern_bars=12, max_pattern_bars=100,
           shape_r2=.68, max_pattern_overlap=0.75)
VERSION = 'slide_s7_s8_32_rules_2026_11'


def flt(x, default=None):
    try:
        y=float(x)
        return y if math.isfinite(y) else default
    except (TypeError,ValueError):
        return default


def make_id(symbol, kind, start, end):
    return hashlib.sha1(f'{symbol}|{kind}|{start}|{end}'.encode()).hexdigest()[:24]


def trend(close, t, direction, window=None):
    """Require evidence BEFORE starting pivot/candle; never pass unknown trend."""
    w = window or CFG['trend_bars']
    if t < w or close[t-w] <= 0: return False
    change=close[t-1]/close[t-w]-1
    return change>=CFG['min_trend_pct'] if direction=='UP' else change<=-CFG['min_trend_pct']


def anchor(idx, price, label, role='swing'):
    return dict(index=int(idx), price=float(price), label=label, role=role)


def ev(symbol, kind, begin, end, available, direction, upper, lower, anchors,
       note='', aux=None, category='S8'):
    if available<end or begin>end: return None
    # S7 may intentionally have no levels
    if category=='S8' and (upper is None or lower is None or upper<=lower or lower<=0):
        return None
    meta=dict(aux or {})
    meta.update(anchors=anchors, detector='research_rules',
                parameters=CFG, source='slide S7/S8, Achelis reference')
    return dict(event_id=make_id(symbol,kind,begin,end),symbol=symbol,
        pattern=kind,category=category,start_idx=int(begin),end_idx=int(end),
        available_idx=int(available),upper=flt(upper),lower=flt(lower),
        direction=direction,note=note,aux=meta,version=VERSION)


def line(points, x):
    (x1,y1),(x2,y2)=points
    return float(y1+(y2-y1)*(x-x1)/(x2-x1)) if x2!=x1 else float(y2)


def volume_ratio(volume,t):
    v=volume[max(0,t-20):t]
    return float(volume[t]/np.mean(v)) if len(v)>=10 and np.mean(v)>0 else None


def get_pivots(con, symbol, dates):
    mp={date:i for i,date in enumerate(dates)}
    ps=[]
    for d, conf, side, value in con.execute(
        'SELECT pivot_date,confirmed_date,direction,price FROM pivot_events '
        'WHERE symbol=? ORDER BY pivot_date',(symbol,)):
        if d not in mp or conf not in mp or side not in ('HIGH','LOW'):continue
        i,j=mp[d],mp[conf]
        if j<i:continue
        ps.append(dict(idx=i,available=j,side=side,price=float(value)))
    return ps


def swing_patterns(symbol, close, pivots):
    out=[]
    for width in (3,5):
        for j in range(width-1,len(pivots)):
            q=pivots[j-width+1:j+1]
            ix=[p['idx'] for p in q]
            if any(not CFG['swing_gap']<=b-a<=CFG['max_swing_gap'] for a,b in zip(ix,ix[1:])):continue
            if ix[-1]-ix[0]>CFG['max_pattern_bars']:continue
            seq=''.join('H' if p['side']=='HIGH' else 'L' for p in q)
            v=[p['price'] for p in q]
            first,last=ix[0],ix[-1]; known=max(p['available'] for p in q)
            if width==3 and seq in ('HLH','LHL'):
                top=seq=='HLH'; levels=(v[0],v[2]); base=v[1]
                sim=abs(levels[0]-levels[1])/max(levels)
                depth=((min(levels)-base)/min(levels) if top else
                       (base-max(levels))/base)
                if sim>CFG['top_similarity'] or depth<CFG['depth_min']:continue
                if not trend(close,first,'UP' if top else 'DOWN'):continue
                kind='DOUBLE_TOP' if top else 'DOUBLE_BOTTOM'
                names=['Đỉnh 1','Đáy giữa','Đỉnh 2'] if top else ['Đáy 1','Đỉnh giữa','Đáy 2']
                levels_up=max(levels) if top else base
                levels_lo=base if top else min(levels)
                row=ev(symbol,kind,first,last,known,'DOWN' if top else 'UP',
                  levels_up,levels_lo,[anchor(i,p,n) for i,p,n in zip(ix,v,names)],
                  'Hai cực trị tương đồng; điều chỉnh đủ sâu; có xu hướng trước',
                  {'similarity_pct':round(100*sim,2),'depth_pct':round(100*depth,2),
                   'neckline':base,'neck_points':[[ix[1],v[1]],[ix[1]+1,v[1]]]})
                if row:out.append(row)
            if width==5 and seq in ('HLHLH','LHLHL'):
                top=seq=='HLHLH'; extrem=[v[0],v[2],v[4]]
                gaps=[v[1],v[3]]
                if not trend(close,first,'UP' if top else 'DOWN'):continue
                names=(['Đỉnh 1','Đáy 1','Đỉnh 2','Đáy 2','Đỉnh 3'] if top else
                       ['Đáy 1','Đỉnh 1','Đáy 2','Đỉnh 2','Đáy 3'])
                anchors=[anchor(i,p,n) for i,p,n in zip(ix,v,names)]
                sim=(max(extrem)-min(extrem))/max(extrem)
                depth=((min(extrem)-min(gaps))/min(extrem) if top else
                       (max(gaps)-max(extrem))/max(gaps))
                if sim<=CFG['triple_similarity'] and depth>=CFG['depth_min']:
                    kind='TRIPLE_TOP' if top else 'TRIPLE_BOTTOM'
                    upper=max(extrem) if top else max(gaps)
                    lower=min(gaps) if top else min(extrem)
                    r=ev(symbol,kind,first,last,known,'DOWN' if top else 'UP',upper,lower,
                        anchors,'Ba đỉnh/đáy và hai nhịp hồi rõ ràng',
                        {'neck_points':[[ix[1],v[1]],[ix[3],v[3]]],
                         'similarity_pct':round(sim*100,2)})
                    if r:out.append(r)
                shoulders_sim=abs(v[0]-v[4])/max(v[0],v[4])
                head_ok=(v[2]>max(v[0],v[4])*1.035 if top else
                         v[2]<min(v[0],v[4])*.965)
                if head_ok and shoulders_sim<=.065:
                    neck=[[ix[1],v[1]],[ix[3],v[3]]]
                    neck_end=line(neck,known)
                    upper=max(extrem) if top else max(max(gaps),neck_end)
                    lower=min(min(gaps),neck_end) if top else min(extrem)
                    r=ev(symbol,'HEAD_SHOULDERS' if top else 'INVERSE_HEAD_SHOULDERS',
                         first,last,known,'DOWN' if top else 'UP',upper,lower,
                         [anchor(i,p,n) for i,p,n in zip(ix,v,
                          (['Vai trái','Đáy cổ trái','Đầu','Đáy cổ phải','Vai phải'] if top else
                           ['Vai trái','Đỉnh cổ trái','Đầu','Đỉnh cổ phải','Vai phải']))],
                         'Đầu vượt hai vai, đường viền cổ xác định bằng hai pivot',
                         {'neck_points':neck,'neckline':neck_end,'similarity_pct':shoulders_sim*100})
                    if r:out.append(r)
    return out


def geometry_patterns(symbol,close,pivots):
    out=[]
    # Geometry requires two separately confirmed highs and lows and converging / parallel bounds.
    for j in range(3,len(pivots)):
        p=pivots[j-3:j+1]
        highs=sorted([x for x in p if x['side']=='HIGH'], key=lambda z:z['idx'])
        lows=sorted([x for x in p if x['side']=='LOW'], key=lambda z:z['idx'])
        if len(highs)!=2 or len(lows)!=2:continue
        beg=min(x['idx'] for x in p);end=max(x['idx'] for x in p)
        known=max(x['available'] for x in p)
        if not CFG['min_pattern_bars']<=end-beg<=CFG['max_pattern_bars']:continue
        if any(b['idx']==a['idx'] for a,b in zip(p,p[1:])):continue
        hp=[[x['idx'],x['price']] for x in highs]
        lp=[[x['idx'],x['price']] for x in lows]
        hi_start=line(hp,beg);lo_start=line(lp,beg)
        hi_end=line(hp,known);lo_end=line(lp,known)
        if min(hi_start,lo_start,hi_end,lo_end)<=0 or hi_end<=lo_end:continue
        first_w=hi_start-lo_start;last_w=hi_end-lo_end
        mid=(hi_end+lo_end)/2
        if not (.02<first_w/mid<.5 and .005<last_w/mid<.4):continue
        su=(hp[1][1]-hp[0][1])/(hp[1][0]-hp[0][0])/mid
        sl=(lp[1][1]-lp[0][1])/(lp[1][0]-lp[0][0])/mid
        flat=CFG['line_flat'];kind=None;direction='BOTH'
        narrowing=last_w<first_w*.90
        if abs(su)<flat and abs(sl)<flat and abs(last_w-first_w)/first_w<.3:
            kind='RECTANGLE'
        elif abs(su)<flat and sl>flat and narrowing:
            kind='ASCENDING_TRIANGLE'
        elif su<-flat and abs(sl)<flat and narrowing:
            kind='DESCENDING_TRIANGLE'
        elif su<-flat and sl>flat and narrowing:
            kind='SYMMETRICAL_TRIANGLE'
        elif su>flat and sl>su*1.2 and narrowing:
            kind='RISING_WEDGE'
        elif sl<-flat and su<sl*1.2 and narrowing:
            kind='FALLING_WEDGE'
        if kind is None:continue
        # Triangles can break both ways (slide S8). Wedges also need breakout direction.
        anchors=[anchor(x['idx'],x['price'],
                  ('Đỉnh kháng cự' if x['side']=='HIGH' else 'Đáy hỗ trợ'),x['side'])
                 for x in sorted(p,key=lambda z:z['idx'])]
        row=ev(symbol,kind,beg,end,known,direction,hi_end,lo_end,anchors,
               'Hai đường giới hạn từ pivot đã xác nhận; hướng phụ thuộc phá vỡ',
               {'upper_points':hp,'lower_points':lp,'slope_upper':su,'slope_lower':sl})
        if row:out.append(row)
    return out


def line_fit(series):
    xx=np.arange(len(series),dtype=float)
    coeff=np.polyfit(xx,series,1)
    pred=np.polyval(coeff,xx)
    return float(coeff[0]),float(pred[-1]),float(np.mean(abs(series-pred)))


def rolling_patterns(symbol,high,low,close,volume):
    out=[];last_seen={}
    # Flags / pennants: impulse followed by brief countertrend or convergent correction.
    for t in range(44,len(close),3):
        span=13;start=t-span;pole=start-12
        if pole<20:continue
        impulse=close[start]/close[pole]-1
        if abs(impulse)<.10:continue
        if not trend(close,pole,'UP' if impulse>0 else 'DOWN'):continue
        highs=high[start:t+1];lows=low[start:t+1]
        su,up,erru=line_fit(highs);sl,lo,errl=line_fit(lows)
        width=up-lo
        if width<=0 or not (.012<width/close[t]<.15):continue
        # Reject noisy series for which straight boundaries explain little.
        if (erru+errl)/close[t]>.065:continue
        drift=(su+sl)/(2*close[t]); narrowing=(su-sl)/close[t]
        typ=None
        if impulse>0:
            if -.005<drift<0 and abs(narrowing)<.0025:
                typ='BULL_FLAG'
            elif su<0<sl and narrowing<-.0006:
                typ='BULL_PENNANT'
        else:
            if 0<drift<.005 and abs(narrowing)<.0025:
                typ='BEAR_FLAG'
            elif su<0<sl and narrowing<-.0006:
                typ='BEAR_PENNANT'
        if typ and t-last_seen.get(typ,-500)>22:
            last_seen[typ]=t
            upper_points=[[start,float(highs[0])],[t,float(up)]]
            lower_points=[[start,float(lows[0])],[t,float(lo)]]
            nodes=[anchor(pole,close[pole],'Chân cột cờ'),
                   anchor(start,close[start],'Đỉnh cột cờ' if impulse>0 else 'Đáy cột cờ'),
                   anchor(t,close[t],'Cuối vùng điều chỉnh')]
            row=ev(symbol,typ,pole,t,t,'UP' if impulse>0 else 'DOWN',
                up,lo,nodes,'Cột cờ + điều chỉnh ngược hướng + phá vỡ về xu hướng cũ',
                {'upper_points':upper_points,'lower_points':lower_points,
                 'pole_points':[[pole,float(close[pole])],[start,float(close[start])]]})
            if row:out.append(row)
    # Rounded tops/bottoms: smooth quadratic shape over 70 bars with prior trend.
    win=70
    for t in range(win+28,len(close),8):
        start=t-win+1
        if start<CFG['trend_bars']:continue
        y=np.asarray(close[start:t+1]); ys=pd.Series(y).rolling(7,center=True,min_periods=1).mean().to_numpy()
        xx=np.linspace(-1,1,len(ys))
        coef=np.polyfit(xx,ys,2);pred=np.polyval(coef,xx)
        ss_tot=float(np.sum((ys-np.mean(ys))**2))
        r2=1-float(np.sum((ys-pred)**2))/ss_tot if ss_tot>0 else 0
        rim=(ys[0]+ys[-1])/2
        depth=abs(float(coef[0]))/rim if rim>0 else 0
        if r2<CFG['shape_r2'] or not .09<depth<.45:continue
        if abs(ys[0]-ys[-1])/max(ys[0],ys[-1])>.085:continue
        bottom=coef[0]>0
        if not trend(close,start,'DOWN' if bottom else 'UP'):continue
        kind='ROUNDING_BOTTOM' if bottom else 'ROUNDING_TOP'
        if t-last_seen.get(kind,-500)<win:continue
        last_seen[kind]=t
        # Chi so cua ys la 0..win-1; anchor can chi so toan cuc tren bieu do.
        mid_local=int(np.argmin(ys) if bottom else np.argmax(ys))
        mid=start+mid_local
        upper=max(float(ys[0]),float(ys[-1]),float(ys[mid_local]))
        lower=min(float(ys[0]),float(ys[-1]),float(ys[mid_local]))
        nodes=[anchor(start,ys[0],'Vành trái'),anchor(mid,ys[mid_local],
               'Đáy chén' if bottom else 'Đỉnh vòm'),anchor(t,ys[-1],'Vành phải')]
        row=ev(symbol,kind,start,t,t,'UP' if bottom else 'DOWN',upper,lower,nodes,
               'Kiểm tra hình cong bằng hồi quy bậc hai trên giá làm mượt',
               {'r2_shape':round(r2,3),'curve_depth':round(depth,3)})
        if row:out.append(row)
    # Cup and handle: cup as rounded basin, subsequent shallow pullback.
    for t in range(125,len(close),7):
        start=t-109
        if start<CFG['trend_bars'] or not trend(close,start,'UP'):continue
        cup=np.asarray(close[start:t-14]);handle=np.asarray(close[t-13:t+1])
        if len(cup)<60:continue
        left=float(np.mean(cup[:8]));right=float(np.mean(cup[-8:]))
        center=float(np.mean(cup[len(cup)//2-6:len(cup)//2+6]))
        if min(left,right,center)<=0:continue
        depth=(min(left,right)-center)/min(left,right)
        if not (.12<depth<.42 and abs(left-right)/max(left,right)<.08):continue
        midx=start+int(np.argmin(cup))
        # Cup should spend meaningful time near low, no single V spike.
        if np.sum(cup<min(left,right)*(1-depth*.75))<12:continue
        handle_low=float(np.min(handle))
        handle_drop=(right-handle_low)/right
        if not (.015<handle_drop<depth*.45):continue
        if t-last_seen.get('CUP_HANDLE',-500)<80:continue
        last_seen['CUP_HANDLE']=t
        nodes=[anchor(start,left,'Vành trái'),anchor(midx,close[midx],'Đáy cốc'),
               anchor(t-14,right,'Vành phải'),
               anchor(t-13+int(np.argmin(handle)),handle_low,'Đáy tay cầm')]
        row=ev(symbol,'CUP_HANDLE',start,t,t,'UP',max(left,right),handle_low,
            nodes,'Cốc tròn, hai vành tương tự, tay cầm điều chỉnh nông',
            {'cup_depth_pct':round(depth*100,2),'handle_depth_pct':round(handle_drop*100,2)})
        if row:out.append(row)
    return out


def candles_s7(symbol,open_,high,low,close):
    """13 candle codes. Trend evaluated before candle 1. No post-candle data."""
    out=[];n=len(close)
    def add(kind, t, span, direction, description):
        start=t-span+1
        if start<0:return
        nodes=[anchor(k,close[k],f'Nến {k-start+1}','candle') for k in range(start,t+1)]
        blended={'open':float(open_[start]),'close':float(close[t]),
                 'high':float(max(high[start:t+1])),
                 'low':float(min(low[start:t+1]))}
        r=ev(symbol,kind,start,t,t,direction,None,None,nodes,
             description,{'candle_indices':list(range(start,t+1)),
                          'blended_candle':blended},'S7')
        if r:out.append(r)
    def metrics(i):
        o,c,h,l=open_[i],close[i],high[i],low[i]
        spread=max(h-l,1e-12)
        return dict(body=abs(c-o),upper=h-max(o,c),lower=min(o,c)-l,
                    spread=spread,bull=c>o,bear=c<o)
    for i in range(2,n):
        m=metrics(i);p=metrics(i-1);a=metrics(i-2)
        o,c=open_[i],close[i];po,pc=open_[i-1],close[i-1]
        oo,cc=open_[i-2],close[i-2]
        down1=trend(close,i,'DOWN');up1=trend(close,i,'UP')
        down2=trend(close,i-1,'DOWN');up2=trend(close,i-1,'UP')
        down3=trend(close,i-2,'DOWN');up3=trend(close,i-2,'UP')
        if m['body']/m['spread']<=.08:
            add('DOJI',i,1,'BOTH','Doji trung lập khi đứng riêng; cần bối cảnh')
        small=m['body']/m['spread']<=.34
        if small and m['lower']>=2.0*max(m['body'],m['spread']*.035) and m['upper']<=m['spread']*.15:
            if down1:add('HAMMER',i,1,'UP','Búa sau xu hướng giảm; đảo chiều tiềm năng')
            if up1:add('HANGING_MAN',i,1,'DOWN','Người treo cổ sau xu hướng tăng; cần xác nhận tiếp')
        if small and m['upper']>=2.0*max(m['body'],m['spread']*.035) and m['lower']<=m['spread']*.15:
            if down1:add('INVERTED_HAMMER',i,1,'UP','Búa ngược sau xu hướng giảm; cần xác nhận tiếp')
            if up1:add('SHOOTING_STAR',i,1,'DOWN','Sao băng sau xu hướng tăng')
        # Engulfing: bodies overlap, not necessarily the wicks. Require prior trend.
        bull_eng=(p['bear'] and m['bull'] and o<=pc and c>=po and m['body']>=p['body']*1.05)
        bear_eng=(p['bull'] and m['bear'] and o>=pc and c<=po and m['body']>=p['body']*1.05)
        if down2 and bull_eng:add('BULLISH_ENGULFING',i,2,'UP','Thân nến tăng bao trùm thân nến giảm trước')
        if up2 and bear_eng:add('BEARISH_ENGULFING',i,2,'DOWN','Thân nến giảm bao trùm thân nến tăng trước')
        # Harami: small real body completely inside prior real body.
        inside=(min(po,pc)<min(o,c) and max(o,c)<max(po,pc)
                and m['body']<=p['body']*.60 and p['body']>=p['spread']*.50)
        if down2 and p['bear'] and inside:add('BULLISH_HARAMI',i,2,'UP','Nến nhỏ bên trong thân nến giảm dài')
        if up2 and p['bull'] and inside:add('BEARISH_HARAMI',i,2,'DOWN','Nến nhỏ bên trong thân nến tăng dài')
        pmid=(po+pc)/2
        if down2 and p['bear'] and m['bull'] and o<=pc and pmid<c<po:
            add('PIERCING',i,2,'UP','Nến tăng xuyên quá 50% thân nến giảm trước')
        if up2 and p['bull'] and m['bear'] and o>=pc and po<c<pmid:
            add('DARK_CLOUD_COVER',i,2,'DOWN','Nến giảm đóng dưới 50% thân nến tăng trước')
        # Stars: strong first candle, small second body, large third body closing past midpoint.
        first_long=a['body']/a['spread']>=.55
        star_small=p['body']<=a['body']*.42
        third_long=m['body']/m['spread']>=.45
        first_mid=(oo+cc)/2
        # Slide S7: nến giữa nhỏ phải nằm gần đầu thấp (morning) hoặc
        # đầu cao (evening) của nến đầu, tránh gắn nhãn mọi bộ ba bất kỳ.
        star_low=max(po,pc)<=min(oo,cc)+.30*a['body']
        star_high=min(po,pc)>=max(oo,cc)-.30*a['body']
        if down3 and first_long and a['bear'] and star_small and star_low and third_long and m['bull'] and c>first_mid:
            add('MORNING_STAR',i,3,'UP','Ba nến: giảm mạnh – nến nhỏ gần đáy – phục hồi qua 50% thân đầu')
        if up3 and first_long and a['bull'] and star_small and star_high and third_long and m['bear'] and c<first_mid:
            add('EVENING_STAR',i,3,'DOWN','Ba nến: tăng mạnh – nến nhỏ gần đỉnh – giảm qua 50% thân đầu')
    return out


def levels(e,t):
    a=e['aux']; upper=e['upper'];lower=e['lower']
    if a.get('upper_points'):upper=line(a['upper_points'],t)
    if a.get('lower_points'):lower=line(a['lower_points'],t)
    if a.get('neck_points'):
        neck=line(a['neck_points'],t)
        if e['direction']=='DOWN':lower=neck
        elif e['direction']=='UP':upper=neck
    return upper,lower


def transitions(e,close,volume,dates):
    """Store status history from the first publicly knowable bar only."""
    a=e['available_idx'];n=len(close)
    if a>=n:return []
    if e['category']=='S7':return [(a,'CONFIRMED','Hình dạng nến hoàn tất tại giá đóng cửa')]
    out=[(a,'CANDIDATE','Cấu trúc và pivot đủ điều kiện tại phiên này')]
    maxwait=CFG['max_wait']
    for t in range(a,min(n,a+maxwait+1)):
        hi,lo=levels(e,t)
        if hi is None or lo is None or hi<=lo:
            out.append((t,'INVALIDATED','Hai đường biên không còn hợp lệ'));return out
        p=float(close[t]);side=e['direction']
        up=p>hi*(1+CFG['breakout_buffer'])
        down=p<lo*(1-CFG['breakout_buffer'])
        if e['pattern'] in ('DOUBLE_TOP','TRIPLE_TOP','HEAD_SHOULDERS','ROUNDING_TOP'):
            if p>e['upper']*(1+CFG['invalid_buffer']):
                out.append((t,'INVALIDATED','Giá vượt đỉnh mẫu hình'));return out
        if e['pattern'] in ('DOUBLE_BOTTOM','TRIPLE_BOTTOM','INVERSE_HEAD_SHOULDERS','ROUNDING_BOTTOM','CUP_HANDLE'):
            if p<e['lower']*(1-CFG['invalid_buffer']):
                out.append((t,'INVALIDATED','Giá phá đáy mẫu hình'));return out
        # Confirm only on close breakout + enough volume; otherwise no confirmed signal.
        confirmed=(down if side=='DOWN' else up if side=='UP' else up or down)
        opposite=(up if side=='DOWN' else down if side=='UP' else False)
        if opposite and e['pattern'] not in ('ROUNDING_TOP','ROUNDING_BOTTOM'):
            out.append((t,'INVALIDATED','Giá phá ngược hướng mẫu hình'));return out
        if confirmed:
            rv=volume_ratio(volume,t)
            if rv is not None and rv>=CFG['breakout_rvol']:
                out.append((t,'CONFIRMED',f'Giá đóng cửa phá đường biên; RVOL {rv:.2f}'))
            else:
                out.append((t,'BREAKOUT_WEAK','Giá phá biên nhưng chưa đủ bằng chứng khối lượng'))
            return out
    if a+maxwait<n:
        out.append((a+maxwait,'EXPIRED','Quá thời hạn mà chưa phá vỡ'))
    return out


def detect_one(symbol,bars,pivots):
    g=bars.sort_values('trading_date').reset_index(drop=True)
    o=g.open.to_numpy(float);hi=g.high.to_numpy(float)
    lo=g.low.to_numpy(float);c=g.close.to_numpy(float);v=g.volume.to_numpy(float)
    dates=g.trading_date.astype(str).tolist()
    raw=(swing_patterns(symbol,c,pivots)+geometry_patterns(symbol,c,pivots)
         +rolling_patterns(symbol,hi,lo,c,v)+candles_s7(symbol,o,hi,lo,c))
    # Avoid very close duplicate event locations for the same pattern & symbol.
    # Prefer earliest fully formed structure; maintain deterministic ids.
    raw=[r for r in raw if r is not None]
    chosen={}
    for r in sorted(raw,key=lambda x:(x['available_idx'],x['pattern'],x['start_idx'])):
        key=(r['pattern'],r['end_idx'])
        if key not in chosen:chosen[key]=r
    events=[];history=[]
    for e in chosen.values():
        # Không gắn nhãn muộn cho một phá vỡ đã xảy ra trước ngày pivot cuối
        # được xác nhận. Nếu có giá đóng cửa vượt ngưỡng trong giai đoạn chưa
        # thể nhận diện thì loại sự kiện (ngăn hồi tố một tín hiệu quá khứ).
        if e['category']=='S8' and e['available_idx']>e['end_idx']+1:
            already=False
            for early_t in range(e['end_idx']+1,e['available_idx']):
                early_hi,early_lo=levels(e,early_t)
                if early_hi is None or early_lo is None or early_hi<=early_lo:
                    already=True;break
                price_early=float(c[early_t])
                if (price_early>early_hi*(1+CFG['breakout_buffer']) or
                    price_early<early_lo*(1-CFG['breakout_buffer'])):
                    already=True;break
            if already:continue
        tr=transitions(e,c,v,dates)
        if not tr:continue
        status_idx,status,_=tr[-1]
        events.append((e['event_id'],symbol,e['pattern'],e['category'],
          dates[e['start_idx']],dates[e['end_idx']],dates[e['available_idx']],
          status,dates[status_idx],e['direction'],e['upper'],e['lower'],
          e['version'],e['note'],json.dumps(e['aux'],ensure_ascii=False)))
        for seq,(idx,s,reason) in enumerate(tr):
            history.append((e['event_id'],dates[idx],seq,s,reason))
    return events,history


def validate_bars(df):
    if df.empty:raise ValueError('daily_bars trống')
    if df.duplicated(['symbol','trading_date']).any():raise ValueError('Trùng ngày/mã')
    if df[['open','high','low','close','volume']].isna().any().any():raise ValueError('OHLCV trống')
    if (df[['open','high','low','close']]<=0).any().any():raise ValueError('Giá không dương')
    if (df.high<df[['open','close','low']].max(axis=1)).any():raise ValueError('High nhỏ hơn OHLC')
    if (df.low>df[['open','close','high']].min(axis=1)).any():raise ValueError('Low lớn hơn OHLC')


def compute(db=DB):
    with sqlite3.connect(f'file:{Path(db).resolve().as_posix()}?mode=ro',uri=True) as con:
        from pipeline.daily_pipeline import ACTIVE_UNIVERSE

        selected = tuple(ACTIVE_UNIVERSE)

        if len(selected) != 300 or len(set(selected)) != 300:
            raise ValueError("Invalid active universe")

        marks = ",".join("?" for _ in selected)

        bars = pd.read_sql_query(
            "SELECT symbol,trading_date,open,high,low,close,volume "
            "FROM daily_bars WHERE symbol IN (" + marks + ") "
            "ORDER BY symbol,trading_date",
            con, params=selected
        )

        missing = set(selected) - set(bars.symbol)

        if missing:
            raise ValueError(
                "Missing stocks: " + ", ".join(sorted(missing))
            )

        print("D3 ACTIVE UNIVERSE:", len(selected))
        validate_bars(bars)
        events=[];history=[]
        for sym,g in bars.groupby('symbol',sort=True):
            dates=g.trading_date.astype(str).tolist()
            pivots=get_pivots(con,sym,dates)
            evs,hist=detect_one(sym,g,pivots)
            events.extend(evs);history.extend(hist)
    if not events:raise RuntimeError('Không tạo được mẫu hình; không ghi dữ liệu')
    assert len({e[0] for e in events})==len(events),'Trùng mã sự kiện'
    return events,history,len(bars),bars.symbol.nunique()


def create_tables(con):
    con.executescript('''
    CREATE TABLE IF NOT EXISTS pattern_events (
       event_id TEXT PRIMARY KEY,symbol TEXT NOT NULL,pattern TEXT NOT NULL,
       category TEXT NOT NULL,start_date TEXT NOT NULL,end_date TEXT NOT NULL,
       available_date TEXT NOT NULL,latest_status TEXT NOT NULL,
       status_date TEXT NOT NULL,direction TEXT NOT NULL,
       upper_level REAL,lower_level REAL,detector_version TEXT NOT NULL,
       note TEXT,attributes_json TEXT);
    CREATE TABLE IF NOT EXISTS pattern_status_history (
       event_id TEXT NOT NULL,status_date TEXT NOT NULL,sequence INTEGER NOT NULL,
       status TEXT NOT NULL,reason TEXT NOT NULL,
       PRIMARY KEY(event_id,status_date,sequence));
    CREATE INDEX IF NOT EXISTS idx_pattern_symbol_date ON pattern_events(symbol,available_date);
    CREATE INDEX IF NOT EXISTS idx_pattern_status ON pattern_events(latest_status,pattern);
    ''')


def apply(db,events,history):
    db=Path(db)
    backup=db.with_name(db.stem+'_backup_before_32_patterns_'+datetime.now().strftime('%Y%m%d_%H%M%S')+db.suffix)
    with sqlite3.connect(db) as con:
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    shutil.copy2(db,backup)
    with sqlite3.connect(db) as con:
        create_tables(con)
        with con:
            from pipeline.daily_pipeline import ACTIVE_UNIVERSE

            selected = tuple(ACTIVE_UNIVERSE)

            if len(selected) != 300 or len(set(selected)) != 300:
                raise ValueError("Invalid active universe")

            if not events or any(e[1] not in selected for e in events):
                raise ValueError("Invalid event scope")

            event_ids = {e[0] for e in events}

            if len(event_ids) != len(events):
                raise ValueError("Duplicate events")

            if any(h[0] not in event_ids for h in history):
                raise ValueError("Orphan pattern history")

            marks = ",".join("?" for _ in selected)

            con.execute(
                "DELETE FROM pattern_status_history "
                "WHERE event_id IN ("
                "SELECT event_id FROM pattern_events "
                "WHERE symbol IN (" + marks + "))",
                selected
            )

            con.execute(
                "DELETE FROM pattern_events "
                "WHERE symbol IN (" + marks + ")",
                selected
            )
            con.executemany('INSERT INTO pattern_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',events)
            con.executemany('INSERT INTO pattern_status_history VALUES (?,?,?,?,?)',history)
    return backup


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--apply',action='store_true',help='Backup and replace D3 pattern tables')
    p.add_argument('--dry-run',action='store_true',help='Compute without editing SQLite (default)')
    args=p.parse_args()
    if not DB.exists():raise FileNotFoundError(DB)
    events,history,bars,symbols=compute(DB)
    counter=Counter(x[2] for x in events)
    status=Counter(x[7] for x in events)
    REPORT.mkdir(parents=True,exist_ok=True)
    names=('event_id','symbol','pattern','category','start_date','end_date',
           'available_date','latest_status','status_date','direction',
           'upper_level','lower_level','detector_version','note','attributes_json')
    pd.DataFrame(events,columns=names).drop(columns=['attributes_json']).to_csv(
       REPORT/'day3_32_patterns_preview.csv',index=False,encoding='utf-8-sig')
    print('SMARTSIGNAL - FULL S7/S8 (32 CODES)')
    print('Symbols:',symbols,'Bars:',bars,'Events:',len(events),'Histories:',len(history))
    print('Patterns represented in data:',len(counter),'out of 32 possible codes')
    print('By category:',dict(Counter(x[3] for x in events)))
    print('By status:',dict(status))
    print('By kind:',dict(counter))
    if args.apply:
        backup=apply(DB,events,history)
        print('BACKUP:',backup)
        print('KET LUAN: SAVED - D4/D5/D6/D7/D8 ARE NOW STALE, RECOMPUTE')
    else:
        print('KET LUAN: DRY RUN - DATABASE UNCHANGED')

if __name__=='__main__':main()
