"""Kiểm tra độc lập V2 bằng dữ liệu giả lập, không cần mở SQLite."""
from datetime import date, timedelta
import pandas as pd
from scripts.pattern_review_v2 import detect_double_patterns, plot_double_pattern


def make_data(kind='DOUBLE_TOP', valid_prior=True, high_volume=True):
    n=100
    days=[(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(n)]
    if kind=='DOUBLE_TOP':
        close=[100+0.3*i for i in range(n)]
        close[22] = 104 if valid_prior else 123
        close[40],close[50],close[60] = 125,116,124
        for i in range(61,n): close[i]=121-0.08*(i-61)
        close[66]=110
        points=[(40,'HIGH',125),(50,'LOW',116),(60,'HIGH',124)]
    else:
        close=[130-0.25*i for i in range(n)]
        close[22] = 136 if valid_prior else 105
        close[40],close[50],close[60] = 108,117,109
        for i in range(61,n): close[i]=111+0.08*(i-61)
        close[66]=122
        points=[(40,'LOW',108),(50,'HIGH',117),(60,'LOW',109)]
    vols=[100]*n
    vols[66]=170 if high_volume else 75
    bars=pd.DataFrame({'trading_date':days,'open':close,'high':[v+1 for v in close],
                       'low':[v-1 for v in close],'close':close,'volume':vols})
    piv=pd.DataFrame([{'pivot_date':days[i],'confirmed_date':days[i+3],
                       'direction':side,'price':price} for i,side,price in points])
    return bars,piv


def main():
    checks=[]
    for kind in ('DOUBLE_TOP','DOUBLE_BOTTOM'):
        bars,piv=make_data(kind)
        out=detect_double_patterns(bars,piv)
        checks.append((kind+' recognized',len(out)==1 and out.iloc[0].pattern==kind))
        checks.append((kind+' confirmed',len(out)==1 and out.iloc[0].status=='CONFIRMED'
                       and out.iloc[0].breakout_date==bars.iloc[66].trading_date))
        if len(out):
            fig=plot_double_pattern(bars,out.iloc[0].to_dict())
            checks.append((kind+' plot lines',{'Nến OHLC', 'Các điểm cấu thành', 'Đường viền cổ', 'Khối lượng'}.issubset({t.name for t in fig.data})))
        bars,piv=make_data(kind,valid_prior=False)
        checks.append((kind+' rejects no trend',detect_double_patterns(bars,piv).empty))
        bars,piv=make_data(kind,high_volume=False)
        out=detect_double_patterns(bars,piv)
        checks.append((kind+' weak volume',len(out)==1 and out.iloc[0].status=='BREAKOUT_WEAK'))
    failed=[name for name,ok in checks if not ok]
    print('SMARTSIGNAL - PATTERN V2 PILOT AUDIT')
    print('Checks:',len(checks),'| Failed:',len(failed))
    for name in failed:print('FAIL:',name)
    print('KET LUAN:','PASS' if not failed else 'FAIL')
    if failed:raise SystemExit(1)

if __name__=='__main__':main()
