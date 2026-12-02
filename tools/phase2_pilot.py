"""Run from project root. Read-only pilot using existing D2/D3 algorithms."""
import argparse, json, sqlite3, time
from pathlib import Path
from collections import Counter
from contextlib import closing
import numpy as np
import pandas as pd
from scripts import indicators_day2 as d2, patterns_day3 as d3

def run(db, limit):
    results=[]
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        con.execute('PRAGMA query_only=ON'); con.execute('BEGIN')
        symbols=con.execute('''SELECT b.symbol, count(*) FROM daily_bars b
        WHERE NOT EXISTS (SELECT 1 FROM daily_indicators i WHERE i.symbol=b.symbol)
        GROUP BY b.symbol HAVING count(*)>=252 ORDER BY b.symbol''').fetchall()
        if not symbols: raise RuntimeError('No new symbols with >=252 bars')
        # Evenly spaced alphabetic sample; not selected by outcomes.
        selected=[symbols[i] for i in np.linspace(0,len(symbols)-1,min(limit,len(symbols)),dtype=int)]
        for k,(sym,n) in enumerate(selected,1):
            t=time.monotonic()
            g=pd.read_sql_query('SELECT symbol,trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',con,params=(sym,))
            d3.validate_bars(g)
            if not np.isfinite(g[['open','high','low','close','volume']].to_numpy(float)).all() or (g.volume<0).any(): raise ValueError(sym+' invalid OHLCV')
            g=d2.indicators(g); piv=d2.detect_pivots(g); div=d2.detect_divergences(piv)
            ps=[dict(idx=p['pivot_idx'],available=p['pivot_idx']+d2.PIVOT_RIGHT,side=p['direction'],price=p['price']) for p in piv]
            ps.sort(key=lambda p:p['idx'])
            ev,hist=d3.detect_one(sym,g,ps)
            assert len({e[0] for e in ev})==len(ev)
            dates={e[0]:e[6] for e in ev}
            assert all(e[4]<=e[5]<=e[6]<=e[8] for e in ev)
            assert all(h[1]>=dates[h[0]] for h in hist)
            # Prefix replay: events available by cutoff and their histories must match.
            cut=len(g)*3//4; short=g.iloc[:cut].copy(); day=str(short.trading_date.iloc[-1])
            pg=d2.indicators(short); pp=d2.detect_pivots(pg)
            pps=[dict(idx=p['pivot_idx'],available=p['pivot_idx']+d2.PIVOT_RIGHT,side=p['direction'],price=p['price']) for p in pp]
            pe,ph=d3.detect_one(sym,pg,pps)
            full_ids={e[0] for e in ev if e[6]<=day}; prefix_ids={e[0] for e in pe}
            full_hist={tuple(h) for h in hist if h[1]<=day}; prefix_hist={tuple(h) for h in ph}
            results.append(dict(symbol=sym,bars=n,pivots=len(piv),divergences=len(div),patterns=dict(Counter(e[2] for e in ev)),categories=dict(Counter(e[3] for e in ev)),statuses=dict(Counter(e[7] for e in ev)),prefix_event_diff=len(full_ids^prefix_ids),prefix_history_diff=len(full_hist^prefix_hist),seconds=round(time.monotonic()-t,2)))
            print(f'{k}/{len(selected)} {sym}: {len(ev)} events; prefix diff {results[-1]["prefix_event_diff"]}/{results[-1]["prefix_history_diff"]}',flush=True)
    return results

def main():
    p=argparse.ArgumentParser(); p.add_argument('--limit',type=int,default=30); p.add_argument('--db',type=Path,default=Path('data/smartsignal.db')); a=p.parse_args()
    if a.limit<1: p.error('limit must be positive')
    rows=run(a.db,a.limit); out=Path('phase2_pilot_report.json'); out.write_text(json.dumps({'symbols':len(rows),'results':rows,'prefix_pass':all(not r['prefix_event_diff'] and not r['prefix_history_diff'] for r in rows)},indent=2),encoding='utf-8'); print('Report:',out.resolve())
if __name__=='__main__': main()
