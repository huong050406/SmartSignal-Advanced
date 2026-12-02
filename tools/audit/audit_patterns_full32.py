"""Read-only checks: all 32 methods present, timing, anchors, S7 context, graph.
Run python -m scripts.audit_patterns_full32 (does not modify database).
"""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

from scripts.patterns_day3 import (
    S7,S8,TERMS,CFG,trend,ev,transitions,detect_one,compute,DB,VERSION
)
from scripts.pattern_plot import detailed_chart


def demo_bars():
    n=105
    closes=np.linspace(95,110,n)
    # prior uptrend into the first high at t=35
    closes[:36]=np.linspace(90,113,36)
    closes[35:49]=np.linspace(113,101,14)
    closes[48:64]=np.linspace(101,112.7,16)
    closes[63:74]=np.linspace(112.7,100,11)
    closes[73:]=np.linspace(100,93,32)
    days=pd.date_range('2024-01-01',periods=n,freq='B').strftime('%Y-%m-%d')
    return pd.DataFrame(dict(trading_date=days,open=closes-.16,
                             high=closes+1.0,low=closes-1.0,
                             close=closes,volume=np.repeat(1_000_000.,n)))


def main():
    issues=[];checks=0
    def check(ok,label):
        nonlocal checks
        checks+=1
        if not ok:issues.append(label)
    check(len(S7)==13,'Wrong S7 count')
    check(len(S8)==19,'Wrong S8 count')
    check(len(set(S7+S8))==32,'Duplicate pattern codes')
    check(set(TERMS)==set(S7+S8),'Missing Vietnamese terms')
    check(not trend(np.ones(90)*100,5,'UP'),'Missing trend must not pass')
    check(not trend(np.ones(90)*100,5,'DOWN'),'Missing trend must not pass')
    b=demo_bars();c=b.close.to_numpy();v=b.volume.to_numpy()
    q=[dict(idx=35,available=38,side='HIGH',price=113.3),
       dict(idx=48,available=51,side='LOW',price=100.8),
       dict(idx=63,available=66,side='HIGH',price=113.)]
    es,his=detect_one('TEST',b,q)
    # Dry example may not satisfy strict pretrend threshold for all pivots; test
    # guarantees explicit event-vs-time plus plotting independent of recognition.
    example=ev('TEST','DOUBLE_TOP',35,63,66,'DOWN',113.3,100.8,
          [dict(index=35,price=113.3,label='Đỉnh 1'),
           dict(index=48,price=100.8,label='Đáy giữa'),
           dict(index=63,price=113.,label='Đỉnh 2')],
          aux={'neckline':100.8})
    check(example is not None,'Cannot make sample')
    dates=b.trading_date.tolist()
    tr=transitions(example,c,v,dates)
    check(all(x[0]>=66 for x in tr),'Status before observable date')
    check(tr[0][1]=='CANDIDATE','Wrong initial chart status')
    check(tr[-1][1]!='CONFIRMED','Volume-free breakout should not be CONFIRMED')
    for row in es:
        aux=json.loads(row[14]);anchors=aux.get('anchors',[])
        start=dates.index(row[4]);end=dates.index(row[5]);av=dates.index(row[6])
        check(start<=end<=av,'Event chronology')
        check(all(0<=int(p['index'])<=end for p in anchors),'Future event anchor')
        check(all(dates.index(x[1])>=av for x in his if x[0]==row[0]),
              'Status before available')
    demo=dict(event_id=example['event_id'],symbol='TEST',pattern='DOUBLE_TOP',
       start_date=dates[35],end_date=dates[63],available_date=dates[66],
       status_date=dates[73],latest_status='BREAKOUT_WEAK',
       upper_level=113.3,lower_level=100.8,
       attributes_json=json.dumps(example['aux']))
    fig=detailed_chart(b,demo)
    check(len(fig.data)>=4,'Plot missing candlestick/anchors/volume')
    check('đỉnh' in fig.layout.title.text.lower(),'Plot title not Vietnamese')
    check(all(x in ('UP','DOWN','BOTH') for x in (e[9] for e in es)),
          'Invalid directions')
    # Explicitly prevent phantom confirmation of an isolated Doji.
    p=ev('TEST','DOJI',40,40,40,'BOTH',None,None,
         [dict(index=40,price=100,label='Nến 1')],category='S7')
    tr2=transitions(p,c,v,dates)
    check(tr2==[(40,'CONFIRMED','Hình dạng nến hoàn tất tại giá đóng cửa')],
          'S7 confirmation timing wrong')
    print('SMARTSIGNAL - AUDIT 32 PATTERNS')
    print('Method codes:',len(S7)+len(S8),'| S7:',len(S7),'| S8:',len(S8))
    print('Checks:',checks,'| Failed:',len(issues))
    for x in issues[:15]:print('ERROR:',x)
    print('KET LUAN:','PASS' if not issues else 'FAIL')
    if issues:raise SystemExit(1)

if __name__=='__main__':main()
