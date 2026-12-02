"""G2.4 read-only technical audit; run from SmartSignal project root."""
import argparse, json, sqlite3, sys, math, ast
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(); p.add_argument('--sample',type=int,default=30); a=p.parse_args()
    if a.sample<1: p.error('sample must be positive')
    db=ROOT/'data/phase23_staging.db'; scripts=ROOT/'data/phase23_candidate_scripts'; out=ROOT/'data/phase24_report.json'
    if not db.is_file() or not scripts.is_dir(): raise RuntimeError('Missing G2.3 staging database or scripts')
    if out.exists(): raise RuntimeError('Preserve or rename existing phase24_report.json before retry')
    sys.path.insert(0,str(scripts)); sys.path.insert(0,str(ROOT))
    # Load exact candidate modules as scripts package, without using production scripts.
    import types
    pkg=types.ModuleType('scripts'); pkg.__path__=[str(scripts)]; sys.modules['scripts']=pkg
    from scripts import indicators_day2 as d2, patterns_day3 as d3, trade_lab_day7 as d7
    # Some legacy imports use bare module names; all resolve from candidate directory.
    import pandas as pd
    import numpy as np
    r={'status':'FAIL','checks':{},'prefix':[],'trade_replay_errors':[],'production_changed':False,'scope':'technical audit; not full validation or integration'}
    try:
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('PRAGMA query_only=ON'); c.execute('BEGIN')
            r['checks']['integrity']=0 if c.execute('PRAGMA integrity_check').fetchall()==[('ok',)] else 1
            queries={
            'missing_indicator':"SELECT count(*) FROM daily_bars b LEFT JOIN daily_indicators i USING(symbol,trading_date) WHERE i.symbol IS NULL",
            'extra_indicator':"SELECT count(*) FROM daily_indicators i LEFT JOIN daily_bars b USING(symbol,trading_date) WHERE b.symbol IS NULL",
            'pivot_time':"SELECT count(*) FROM pivot_events WHERE confirmed_date<=pivot_date",
            'divergence_time':"SELECT count(*) FROM divergence_events WHERE pivot1_date>=pivot2_date OR confirmed_date<=pivot2_date",
            'event_time':"SELECT count(*) FROM pattern_events WHERE NOT(start_date<=end_date AND end_date<=available_date AND available_date<=status_date)",
            'history_orphan_or_early':"SELECT count(*) FROM pattern_status_history h LEFT JOIN pattern_events e USING(event_id) WHERE e.event_id IS NULL OR h.status_date<e.available_date",
            'd6_non_s8_trade':"SELECT count(*) FROM signal_scores_day6 s LEFT JOIN pattern_events e USING(event_id) WHERE s.decision IN ('MUA','BAN') AND coalesce(e.category,'')!='S8'",
            'd7_invalid_gate':"SELECT count(*) FROM trade_lab_day7 t LEFT JOIN pattern_events e USING(event_id) WHERE coalesce(e.category,'')!='S8' OR NOT ((t.direction='UP' AND t.historical_d6_decision='MUA') OR (t.direction='DOWN' AND t.historical_d6_decision='BAN')) OR t.score_asof_date!=t.confirmed_date OR NOT(t.available_date<=t.confirmed_date AND t.confirmed_date<t.entry_date AND t.entry_date<=t.exit_date)",
            'd7_confirm_mismatch':"SELECT count(*) FROM trade_lab_day7 t WHERE t.confirmed_date!=coalesce((SELECT min(h.status_date) FROM pattern_status_history h WHERE h.event_id=t.event_id AND h.status='CONFIRMED'),'')"}
            for k,q in queries.items():
                r['checks'][k]=c.execute(q).fetchone()[0]; print(k,r['checks'][k],flush=True)
            r['pattern_stats']=[dict(zip(['pattern','direction','trades','win_pct','avg_net_pct'],x)) for x in c.execute("SELECT pattern,direction,count(*),100.0*avg(net_return_pct>0),avg(net_return_pct) FROM trade_lab_day7 GROUP BY pattern,direction ORDER BY pattern,direction")]
            syms=[x[0] for x in c.execute('SELECT symbol FROM daily_bars GROUP BY symbol HAVING count(*)>=252 ORDER BY symbol')]
            if not syms: raise RuntimeError('No eligible symbols')
            chosen=[syms[i] for i in np.linspace(0,len(syms)-1,min(a.sample,len(syms)),dtype=int)]
            def bars(s): return pd.read_sql_query('SELECT symbol,trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',c,params=(s,))
            def detect(s,g):
                g=d2.indicators(g.copy()); ps=[dict(idx=v['pivot_idx'],available=v['pivot_idx']+d2.PIVOT_RIGHT,side=v['direction'],price=v['price']) for v in d2.detect_pivots(g)]; ps.sort(key=lambda v:v['idx']); return d3.detect_one(s,g,ps)
            for s in chosen:
                g=bars(s); ev,h=detect(s,g); cut=len(g)*3//4; day=str(g.trading_date.iloc[cut-1]); pe,ph=detect(s,g.iloc[:cut]);
                diff=len({e[0] for e in ev if e[6]<=day}^{e[0] for e in pe}); hd=len({tuple(x) for x in h if x[1]<=day}^{tuple(x) for x in ph}); stored={x[0] for x in c.execute('SELECT event_id FROM pattern_events WHERE symbol=?',(s,))}; sd=len(stored^{e[0] for e in ev}); r['prefix'].append(dict(symbol=s,event_diff=diff,history_diff=hd,stored_id_diff=sd)); print('prefix',s,diff,hd,sd,flush=True)
            r['checks']['prefix_diffs']=sum(x['event_diff']+x['history_diff']+x['stored_id_diff'] for x in r['prefix'])
            trades=pd.read_sql_query('SELECT * FROM trade_lab_day7 ORDER BY symbol,confirmed_date',c)
            for s,group in trades.groupby('symbol'):
                g=bars(s); pos={d:i for i,d in enumerate(g.trading_date)}; inds=dict(c.execute('SELECT trading_date,atr14 FROM daily_indicators WHERE symbol=?',(s,)))
                for t in group.to_dict('records'):
                    try:
                        ix=pos[t['confirmed_date']]; atr=inds[t['confirmed_date']]; assert math.isclose(atr,t['atr14_at_signal'],rel_tol=1e-7,abs_tol=1e-7)
                        replay,err=d7.simulate_one(g,ix,1 if t['direction']=='UP' else -1,atr,horizon=int(t['horizon_sessions']),stop_atr=float(t['stop_atr_multiplier']),reward_r=float(t['target_rr']),fee_bps=float(t['fee_bps_per_side']))
                        if err or replay is None: raise ValueError(str(err))
                        for k,v in replay.items():
                            if isinstance(v,(int,float)): assert math.isclose(v,t[k],rel_tol=1e-7,abs_tol=1e-7),k
                            else: assert v==t[k],k
                    except Exception as e: r['trade_replay_errors'].append(dict(event_id=t['event_id'],error=str(e)))
            r['checks']['trade_replay']=len(r['trade_replay_errors']); r['trades_replayed']=len(trades)
            r['status']='PASS' if len(trades)>0 and not any(r['checks'].values()) else 'FAIL'
    except Exception as e:
        r['error']=repr(e); raise
    finally:
        out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8'); print(r['status'],out,flush=True)
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__': sys.exit(main())
