"""SmartSignal D4 - Historical Pattern Academy data builder.
Place inside SmartSignal_Setup/scripts/academy_day4.py.
Run: python -m scripts.academy_day4
Uses ONLY local Day1/Day3 SQLite tables. Does not call external APIs.
All forward metrics are retrospective; they are NOT available at signal time.
"""
from __future__ import annotations
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
REPORT = ROOT / 'data' / 'reports'
HORIZONS = (5, 10, 20)
TARGET = .03
STOP = .03
MAX_H = max(HORIZONS)
ALLOWED = {'UP', 'DOWN', 'BOTH'}


def _finite(v):
    return v is not None and math.isfinite(float(v))


def _return(entry, exit_price, direction):
    # Percent, directional: down patterns benefit from falling prices.
    return (exit_price / entry - 1) * 100 * (1 if direction == 'UP' else -1)


def _direction(e, bars, ix):
    direction = e['direction']
    if direction in ('UP', 'DOWN'):
        return direction
    # A two-sided breakout must have evidence of the actual first confirming break.
    # Direction cannot be guessed from subsequent returns.
    if e['category'] == 'S8' and e['latest_status'] == 'CONFIRMED':
        upper = e['upper_level']; lower = e['lower_level']
        try:
            aux=json.loads(e.get('attributes_json') or '{}')
        except (TypeError,ValueError):
            aux={}
        # Reconstruct Day3's time-varying boundaries on confirmation day.
        date_pos={d:i for i,d in enumerate(bars['trading_date'])}
        start_date=e['start_date']
        if start_date not in date_pos:return None
        avail_idx=date_pos.get(e['status_date'])
        if avail_idx is None:return None
        def line(p1,p2,t):
            a,b=p1,p2
            return float(b[1]) if a[0]==b[0] else float(a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0]))
        if 'upper_points' in aux and 'lower_points' in aux:
            upper=line(*aux['upper_points'],avail_idx)
            lower=line(*aux['lower_points'],avail_idx)
        if 'neck_points' in aux:
            neck=line(*aux['neck_points'],avail_idx)
            # Fixed direction already returned above; included for completeness.
            lower=neck if direction=='DOWN' else lower
            upper=neck if direction=='UP' else upper
        if not _finite(upper) or not _finite(lower):
            return None
        cp=float(bars.at[ix,'close'])
        if cp>float(upper)*1.003:return 'UP'
        if cp<float(lower)*.997:return 'DOWN'
        return None
    return None


def _base_record(e, direction, entry_date, entry_price, eligible):
    rec = {'event_id':e['event_id'], 'symbol':e['symbol'], 'pattern':e['pattern'],
           'category':e['category'], 'start_date':e['start_date'],
           'available_date':e['available_date'], 'status_date':e['status_date'],
           'latest_status':e['latest_status'], 'direction':direction,
           'entry_date':entry_date, 'entry_close':entry_price,
           'eligible':int(eligible), 'evaluation_note':'', 'outcome_20':'NOT_EVALUATED',
           'target_pct':TARGET * 100, 'stop_pct':STOP * 100}
    for h in HORIZONS:
        rec.update({f'return_{h}d_pct':None,f'mfe_{h}d_pct':None,
                    f'mae_{h}d_pct':None,f'outcome_{h}d':'NOT_EVALUATED',
                    f'exit_{h}d_date':None})
    rec['first_touch_20d'] = 'NOT_EVALUATED'
    rec['first_touch_date'] = None
    return rec


def _first_touch(g, ix, direction, horizon):
    """Compare future OHLC, bars strictly AFTER the event date.
    When target and stop both touched in a single OHLC bar, label AMBIGUOUS,
    not a fictitious favorable order of execution.
    """
    entry = float(g.at[ix, 'close'])
    end = min(ix+horizon, len(g)-1)
    for j in range(ix+1, end+1):
        hi, lo = float(g.at[j, 'high']), float(g.at[j, 'low'])
        if direction == 'UP':
            win = hi >= entry * (1+TARGET)
            loss = lo <= entry * (1-STOP)
        else:
            win = lo <= entry * (1-TARGET)
            loss = hi >= entry * (1+STOP)
        if win and loss:
            return 'AMBIGUOUS',str(g.at[j, 'trading_date'])
        if win:
            return 'SUCCESS',str(g.at[j, 'trading_date'])
        if loss:
            return 'FAILURE',str(g.at[j, 'trading_date'])
    return 'NO_TOUCH',None


def measure(e, g, date_pos):
    """Return one row per pattern; NO return after the final available bar is invented."""
    # S8 broken before breakout: useful failed formation, not a confirmed trade.
    if e['category']=='S8' and e['latest_status'] != 'CONFIRMED':
        r=_base_record(e,None,None,None,False)
        r['evaluation_note']='S8 formation not confirmed: no forward breakout evaluation'
        r['outcome_20']='FORMATION_INVALIDATED' if e['latest_status']=='INVALIDATED' else 'FORMATION_PENDING'
        return r
    if e['status_date'] not in date_pos:
        raise ValueError(f"Status date missing in daily_bars: {e['symbol']} {e['status_date']}")
    ix = date_pos[e['status_date']]
    if e['available_date'] > e['status_date']:
        raise ValueError('Look-ahead: status_date earlier than availability')
    direction=_direction(e,g,ix)
    price=float(g.at[ix, 'close'])
    rec=_base_record(e,direction,e['status_date'],price,direction in ('UP','DOWN'))
    if direction is None:
        rec['evaluation_note']='Direction BOTH/undetermined; do not infer direction from future prices'
        rec['outcome_20']='DIRECTION_UNKNOWN'
        return rec
    remain = len(g)-ix-1
    if remain<=0:
        rec['evaluation_note']='No future sessions after confirmation date'
        rec['outcome_20']='CENSORED'
        for h in HORIZONS:
            rec[f'outcome_{h}d']='CENSORED'
        return rec
    for h in HORIZONS:
        # full horizon required; do not treat incomplete observations as failures.
        if remain < h:
            rec[f'outcome_{h}d']='CENSORED'
            continue
        future=g.iloc[ix+1:ix+h+1]
        end_close=float(future.iloc[-1]['close'])
        rec[f'return_{h}d_pct']=_return(price,end_close,direction)
        high=float(future['high'].max()); low=float(future['low'].min())
        if direction=='UP':
            rec[f'mfe_{h}d_pct']=(high/price-1)*100
            rec[f'mae_{h}d_pct']=(low/price-1)*100
        else:
            rec[f'mfe_{h}d_pct']=(1-low/price)*100
            rec[f'mae_{h}d_pct']=(1-high/price)*100
        rec[f'exit_{h}d_date']=str(future.iloc[-1]['trading_date'])
        outcome, touch=_first_touch(g,ix,direction,h)
        rec[f'outcome_{h}d']=outcome
        if h==20:
            rec['outcome_20']=outcome
            rec['first_touch_20d']=outcome
            rec['first_touch_date']=touch
    if remain<MAX_H:
        rec['evaluation_note']=f'Only {remain} future sessions; partial horizons censored'
        if rec['outcome_20']=='NOT_EVALUATED':rec['outcome_20']='CENSORED'
    else:
        rec['evaluation_note']='Historical forward evaluation; no fees, slippage, corporate-action validation'
    return rec


def _schema(con):
    tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    req={'daily_bars','pattern_events','pattern_status_history'}
    if not req <= tables:raise RuntimeError(f'Missing Day1/Day3 tables: {req-tables}')
    cols={r[1] for r in con.execute('PRAGMA table_info(pattern_events)')}
    need={'event_id','symbol','pattern','category','start_date','available_date','status_date','latest_status','direction','upper_level','lower_level'}
    if not need<=cols:raise RuntimeError(f'Unexpected Day3 schema: {need-cols}')


def build(db=DB, report=REPORT, verbose=True):
    db=Path(db);report=Path(report)
    if not db.exists():raise FileNotFoundError(f'Cannot find database: {db}')
    con=sqlite3.connect(db)
    con.row_factory=sqlite3.Row
    try:
        _schema(con)
        from pipeline.daily_pipeline import ACTIVE_UNIVERSE

        selected = tuple(ACTIVE_UNIVERSE)

        if len(selected) != 300 or len(set(selected)) != 300:
            raise ValueError("Invalid active universe")

        marks = ",".join("?" for _ in selected)

        events = [
            dict(r) for r in con.execute(
                "SELECT * FROM pattern_events "
                "WHERE symbol IN (" + marks + ") "
                "ORDER BY symbol,available_date,event_id",
                selected
            )
        ]

        print("D4 ACTIVE UNIVERSE:", len(selected))
        if not events:raise ValueError('No pattern_events found: run Day3 first')
        # read-only derivation until all validation and transformation complete
        bars = pd.read_sql_query(
            "SELECT symbol,trading_date,open,high,low,close,volume "
            "FROM daily_bars WHERE symbol IN (" + marks + ") "
            "ORDER BY symbol,trading_date",
            con, params=selected
        )

        if set(bars.symbol) != set(selected):
            raise ValueError("Incomplete active universe data")
        if bars.empty or bars.duplicated(['symbol','trading_date']).any():raise ValueError('Empty/duplicate bars')
        for col in ('open','high','low','close','volume'):
            bars[col]=pd.to_numeric(bars[col],errors='raise')
        data={s:g.reset_index(drop=True) for s,g in bars.groupby('symbol',sort=True)}
        positions={s:{d:i for i,d in enumerate(g.trading_date)} for s,g in data.items()}
        result=[]
        for e in events:
            if e['symbol'] not in data:raise ValueError(f'Missing symbol: {e["symbol"]}')
            result.append(measure(e,data[e['symbol']],positions[e['symbol']]))
        out=pd.DataFrame(result)
        # Historical session-count duration, from pattern start through the
        # day its latest status became knowable (inclusive).
        durations=[]
        buckets=[]
        for e in events:
            mp=positions[e['symbol']]
            if e['start_date'] not in mp or e['status_date'] not in mp:
                raise ValueError(f'Missing start/status date: {e["symbol"]} {e["event_id"]}')
            sessions=mp[e['status_date']]-mp[e['start_date']]+1
            if sessions < 1:
                raise ValueError(f'Nonpositive duration: {e["event_id"]}')
            durations.append(sessions)
            buckets.append('NGAN_1_20' if sessions<=20 else ('TRUNG_21_60' if sessions<=60 else 'DAI_TREN_60'))
        out['duration_sessions']=durations
        out['duration_group']=buckets
        if out.event_id.duplicated().any():raise ValueError('Duplicate event_id')
        # Deterministic example selection. Not best-returns cherry-picking.
        chosen=[]
        for (kind, outcome), part in out.groupby(['pattern','outcome_20'],sort=True):
            eligible=part.sort_values(['available_date','symbol','event_id'])
            chosen.extend(eligible.head(2).event_id.tolist())
        out['academy_example'] = out.event_id.isin(chosen).astype(int)
        # Store all D4 rows in separate derived table, not the Day3 source tables.
        cols=['event_id','symbol','pattern','category','start_date','available_date','status_date','latest_status',
              'direction','entry_date','entry_close','eligible','evaluation_note','outcome_20',
              'target_pct','stop_pct','first_touch_20d','first_touch_date','academy_example','duration_sessions','duration_group']
        for h in HORIZONS:
            cols += [f'return_{h}d_pct',f'mfe_{h}d_pct',f'mae_{h}d_pct',f'outcome_{h}d',f'exit_{h}d_date']
        ddl=['event_id TEXT PRIMARY KEY','symbol TEXT NOT NULL','pattern TEXT NOT NULL','category TEXT NOT NULL',
             'start_date TEXT NOT NULL','available_date TEXT NOT NULL','status_date TEXT NOT NULL',
             'latest_status TEXT NOT NULL','direction TEXT','entry_date TEXT','entry_close REAL',
             'eligible INTEGER NOT NULL','evaluation_note TEXT','outcome_20 TEXT',
             'target_pct REAL','stop_pct REAL','first_touch_20d TEXT','first_touch_date TEXT',
             'academy_example INTEGER NOT NULL','duration_sessions INTEGER NOT NULL','duration_group TEXT NOT NULL']
        for h in HORIZONS:
            ddl.extend([f'return_{h}d_pct REAL',f'mfe_{h}d_pct REAL',f'mae_{h}d_pct REAL',
                        f'outcome_{h}d TEXT',f'exit_{h}d_date TEXT'])
        with con:
            # Migrate table previously built by D4 v1 without duration columns.
            old_tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'academy_evaluations' in old_tables:
                old_cols={r[1] for r in con.execute('PRAGMA table_info(academy_evaluations)')}
                if not {'duration_sessions','duration_group'} <= old_cols:
                    raise RuntimeError(
                        "Legacy Academy schema: migration required. "
                        "Existing table preserved."
                    )
            con.execute('CREATE TABLE IF NOT EXISTS academy_evaluations ('+', '.join(ddl)+')')
            if not set(out.symbol).issubset(selected):
                raise ValueError("Academy scope mismatch")

            con.execute(
                "DELETE FROM academy_evaluations "
                "WHERE symbol IN (" + marks + ")",
                selected
            )
            def val(v):
                if pd.isna(v):return None
                if isinstance(v,(int,float,str)):return v
                return int(v) if hasattr(v,'__int__') else float(v)
            con.executemany('INSERT INTO academy_evaluations ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',
                [tuple(val(r[c]) for c in cols) for _,r in out.iterrows()])
            con.execute('CREATE INDEX IF NOT EXISTS idx_academy_pattern ON academy_evaluations(pattern,outcome_20)')
        report.mkdir(parents=True,exist_ok=True)
        out.to_csv(report/'day4_evaluations.csv',index=False,encoding='utf-8-sig')
        agg=(out.groupby(['category','pattern','outcome_20'],dropna=False).agg(events=('event_id','size'),
             mean_ret_20d_pct=('return_20d_pct','mean')).reset_index())
        agg.to_csv(report/'day4_pattern_summary.csv',index=False,encoding='utf-8-sig')
        out[out.academy_example==1].to_csv(report/'day4_academy_examples.csv',index=False,encoding='utf-8-sig')
        count=Counter(out.outcome_20)
        if verbose:
            print('\nSMARTSIGNAL - DAY 4')
            print(f'Symbols: {len(data)} | Events: {len(out)} | Examples: {int(out.academy_example.sum())}')
            print(f'S7: {sum(out.category=="S7")} | S8: {sum(out.category=="S8")}')
            print('Duration groups:',dict(Counter(out.duration_group)))
            print('Outcome 20d:', dict(count))
            print('SQLite: academy_evaluations')
            print('Reports:',report)
            print('NOTE: A pattern that is CONFIRMED is not necessarily SUCCESS.')
            print('NOTE: Future outcomes are historical labels only; never use as same-day features.')
            print('NOTE: SSI price adjustment unverified. All returns are gross, without fees/slippage.')
        return out
    finally:
        con.close()


if __name__=='__main__':build()
