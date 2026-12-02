"""Full-market D2/D3 staging. Never writes the live database."""
import argparse, sqlite3, json, time
from pathlib import Path
from collections import Counter
from contextlib import closing
import pandas as pd
import numpy as np
from scripts import indicators_day2 as d2, patterns_day3 as d3

TABLES=['daily_indicators','pivot_events','divergence_events','pattern_events','pattern_status_history']

def run(source, target):
    if not source.is_file(): raise FileNotFoundError(source)
    if source.resolve()==target.resolve(): raise ValueError('Source and target must differ')
    # Exclusive creation prevents overwriting previous staging or backups.
    with target.open('xb'): pass
    start=time.monotonic(); totals=Counter(); patterns=Counter(); categories=Counter()
    with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as con:
        src.backup(con)
        if con.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise RuntimeError('Snapshot integrity failed')
        symbols=con.execute('SELECT DISTINCT symbol FROM daily_bars ORDER BY symbol').fetchall()
        if not symbols: raise RuntimeError('No bars')
        with con:
            for table in reversed(TABLES): con.execute('DELETE FROM '+table)
            for k,(sym,) in enumerate(symbols,1):
                g=pd.read_sql_query('SELECT symbol,trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',con,params=(sym,))
                d3.validate_bars(g)
                if not np.isfinite(g[['open','high','low','close','volume']].to_numpy(float)).all() or (g.volume<0).any(): raise ValueError(f'Invalid OHLCV: {sym}')
                g=d2.indicators(g); piv=d2.detect_pivots(g); div=d2.detect_divergences(piv)
                indcols=['ema20','ema50','rsi14','macd','macd_signal','macd_hist','rvol20','atr14']
                con.executemany('INSERT INTO daily_indicators VALUES (?,?,?,?,?,?,?,?,?,?)',[(r.symbol,r.trading_date,*[d2.dbnum(getattr(r,c)) for c in indcols]) for r in g.itertuples(index=False)])
                con.executemany('INSERT INTO pivot_events VALUES (?,?,?,?,?,?,?)',[tuple(p[c] for c in ['symbol','pivot_date','direction','confirmed_date','price','rsi14','macd']) for p in piv])
                con.executemany('INSERT INTO divergence_events VALUES (?,?,?,?,?,?,?,?,?,?)',[tuple(d[c] for c in ['symbol','indicator','divergence_type','pivot1_date','pivot2_date','confirmed_date','price1','price2','indicator1','indicator2']) for d in div])
                ps=d3.get_pivots(con,sym,g.trading_date.astype(str).tolist())
                ev,hist=d3.detect_one(sym,g,ps)
                dates={e[0]:e[6] for e in ev}
                if len(dates)!=len(ev) or any(not e[4]<=e[5]<=e[6]<=e[8] for e in ev) or any(h[1]<dates[h[0]] for h in hist): raise RuntimeError(f'Invalid event chronology: {sym}')
                con.executemany('INSERT INTO pattern_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',ev)
                con.executemany('INSERT INTO pattern_status_history VALUES (?,?,?,?,?)',hist)
                totals.update(dict(bars=len(g),pivots=len(piv),divergences=len(div),events=len(ev),history=len(hist))); patterns.update(e[2] for e in ev); categories.update(e[3] for e in ev)
                print(f'{k}/{len(symbols)} {sym}: {len(g)} bars, S8={sum(e[3]=="S8" for e in ev)}',flush=True)
            if con.execute('SELECT count(*) FROM daily_indicators').fetchone()[0]!=con.execute('SELECT count(*) FROM daily_bars').fetchone()[0]: raise RuntimeError('Coverage mismatch')
            if not totals['events']: raise RuntimeError('No patterns')
        if con.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise RuntimeError('Staging integrity failed')
    report=dict(status='STAGED_ONLY',symbols=len(symbols),totals=dict(totals),patterns=dict(patterns),categories=dict(categories),seconds=round(time.monotonic()-start,2),database=str(target.resolve()),downstream_stale=True)
    target.with_suffix('.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); print('Report:',target.with_suffix('.json').resolve())

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--db',type=Path,default=Path('data/smartsignal.db')); p.add_argument('--out',type=Path,default=Path('data/phase2_staging.db')); a=p.parse_args(); run(a.db,a.out)
