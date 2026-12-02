"""Audit SmartSignal Day4: python -m scripts.audit_academy_day4
Independent read-only checks of dates, end horizons, and event links.
"""
import math
import sqlite3
from pathlib import Path
import pandas as pd

DB=Path(__file__).resolve().parent.parent/'data'/'smartsignal.db'
H=(5,10,20)

def audit(db=DB):
    c=sqlite3.connect(f'file:{Path(db).resolve().as_posix()}?mode=ro',uri=True)
    try:
        events=pd.read_sql_query('SELECT * FROM academy_evaluations ORDER BY symbol,event_id',c)
        bars=pd.read_sql_query('SELECT symbol,trading_date,close FROM daily_bars ORDER BY symbol,trading_date',c)
        if len(events)==0:raise ValueError('No D4 records')
        date_maps={s:{d:i for i,d in enumerate(g.trading_date)} for s,g in bars.groupby('symbol')}
        date_rows={s:g.reset_index(drop=True) for s,g in bars.groupby('symbol')}
        bad=[]
        for e in events.itertuples(index=False):
            mp=date_maps[e.symbol];g=date_rows[e.symbol]
            if e.status_date < e.available_date:bad.append((e.event_id,'invalid chronology'))
            if e.latest_status!='CONFIRMED' and int(e.eligible)==1:bad.append((e.event_id,'eligible non-confirmed'))
            if e.eligible==1 and e.direction not in ('UP','DOWN'):bad.append((e.event_id,'unknown direction eligible'))
            if e.eligible==1 and e.entry_date != e.status_date:bad.append((e.event_id,'wrong entry date'))
            if e.eligible==1 and (e.entry_date not in mp or abs(float(e.entry_close)-float(g.at[mp[e.entry_date],'close']))>1e-7):
                bad.append((e.event_id,'entry price mismatch'))
            for h in H:
                state=getattr(e,f'outcome_{h}d')
                ret=getattr(e,f'return_{h}d_pct')
                end=getattr(e,f'exit_{h}d_date')
                if pd.notna(ret):
                    if e.eligible!=1 or e.entry_date not in mp:
                        bad.append((e.event_id,f'{h}d return without eligible entry'));continue
                    ix=mp[e.entry_date]
                    if ix+h>=len(g) or end!=g.at[ix+h,'trading_date']:
                        bad.append((e.event_id,f'{h}d future horizon mismatch'))
                        continue
                    expected=(float(g.at[ix+h,'close'])/float(e.entry_close)-1)*100*(1 if e.direction=='UP' else -1)
                    if abs(float(ret)-expected)>1e-7:bad.append((e.event_id,f'{h}d incorrect return'))
                elif e.eligible==1 and e.entry_date in mp and len(g)-mp[e.entry_date]-1 <h and state!='CENSORED':
                    bad.append((e.event_id,f'{h}d missing CENSORED'))
        missing=c.execute('SELECT count(*) FROM pattern_events p LEFT JOIN academy_evaluations a ON a.event_id=p.event_id WHERE a.event_id IS NULL').fetchone()[0]
        orphan=c.execute('SELECT count(*) FROM academy_evaluations a LEFT JOIN pattern_events p ON p.event_id=a.event_id WHERE p.event_id IS NULL').fetchone()[0]
        dup=c.execute('SELECT COUNT(*)-COUNT(DISTINCT event_id) FROM academy_evaluations').fetchone()[0]
        print('SMARTSIGNAL - DAY 4 AUDIT')
        print('Events:',len(events),'| Original patterns:',c.execute('SELECT count(*) FROM pattern_events').fetchone()[0])
        print('Missing:',missing,'| Orphan:',orphan,'| Duplicate:',dup,'| Horizon/date/return issues:',len(bad))
        for line in bad[:10]:print('  ',line)
        print('KET LUAN:', 'PASS' if not bad and not(missing or orphan or dup) else 'FAIL')
        if bad or missing or orphan or dup:raise SystemExit(1)
    finally:c.close()

if __name__=='__main__':audit()
