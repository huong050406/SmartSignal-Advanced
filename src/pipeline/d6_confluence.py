"""SmartSignal D6: conservative multi-pattern confluence (event-level).

Runs AFTER scores_day6 has rebuilt signal_scores_day6. The original D6
signals/decisions remain the source of trade gating; this module adds
explainable non-duplicated contextual scoring. No D4 labels are read.
"""
from __future__ import annotations
import argparse
import json
import shutil
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
LOOKBACK = 5
BONUS_CONFIRMED = 8.0
BONUS_PENDING = 5.0
LABEL = 'Đồng thuận mẫu hình'


def _columns(con, table):
    return {x[1] for x in con.execute(f'PRAGMA table_info({table})')}


def _trading_distance(index, a, b):
    if a not in index or b not in index:
        return None
    return abs(index[a]-index[b])


def compute(con, window=LOOKBACK):
    cols = _columns(con, 'signal_scores_day6')
    required = {'event_id','symbol','bull_score','bear_score','decision','explanation_json','score_margin'}
    if not required <= cols:
        raise RuntimeError('D6 thiếu trường bắt buộc: '+', '.join(sorted(required-cols)))
    if not {'event_id','symbol','pattern','direction','latest_status','end_date'} <= _columns(con, 'pattern_events'):
        raise RuntimeError('D3 không tương thích: thiếu các trường sự kiện mẫu hình')
    con.row_factory = sqlite3.Row
    scores = [dict(x) for x in con.execute('SELECT * FROM signal_scores_day6')]
    if not scores:
        raise RuntimeError('Bảng D6 trống. Chạy scripts.scores_day6 trước')
    bar_dates = defaultdict(list)
    for symbol,dt in con.execute('SELECT DISTINCT symbol,trading_date FROM daily_bars ORDER BY symbol,trading_date'):
        bar_dates[symbol].append(dt)
    indexes = {s:{d:i for i,d in enumerate(ds)} for s,ds in bar_dates.items()}
    events = {x['event_id']:dict(x) for x in con.execute(
        'SELECT event_id,symbol,pattern,direction,category,latest_status,end_date,available_date,status_date FROM pattern_events')}
    grouped = defaultdict(list)
    for row in scores:
        ev = events.get(row['event_id'])
        if ev is not None and ev['symbol'] == row['symbol']:
            grouped[row['symbol']].append((row,ev))
    outputs = []
    accepted = {'CONFIRMED','CANDIDATE','FORMING','BREAKOUT_WEAK'}
    for row in scores:
        ev = events.get(row['event_id'])
        # If D6 has been freshly rebuilt, its current scores differ from our
        # previously adjusted scores; use fresh raw values instead of stale base.
        prior_bull = row.get('base_bull_score')
        prior_bear = row.get('base_bear_score')
        prior_bb = float(row.get('confluence_bonus_bull') or 0)
        prior_ba = float(row.get('confluence_bonus_bear') or 0)
        same_adjusted = (prior_bull is not None and prior_bear is not None
                         and abs(float(row['bull_score'])-min(100.0,float(prior_bull)+prior_bb)) < 0.0001
                         and abs(float(row['bear_score'])-min(100.0,float(prior_bear)+prior_ba)) < 0.0001)
        base_bull = float(prior_bull) if same_adjusted else float(row['bull_score'])
        base_bear = float(prior_bear) if same_adjusted else float(row['bear_score'])
        original_decision = (row.get('base_decision') or row['decision']) if same_adjusted else row['decision']
        direction = (ev or {}).get('direction','BOTH')
        corroborating, contradicting = [], []
        if ev and direction in ('UP','DOWN') and ev['latest_status'] in accepted:
            for other_row,other in grouped[row['symbol']]:
                if other['event_id'] == ev['event_id'] or other['latest_status'] not in accepted:
                    continue
                if other['direction'] not in ('UP','DOWN'):
                    continue  # Doji/BOTH do not add directional score
                if other['category'] == ev['category']:
                    continue  # Same-family evidence is not independent
                distance = _trading_distance(indexes.get(row['symbol'],{}),ev['end_date'],other['end_date'])
                if distance is None or distance > window:
                    continue
                item = {'event_id':other['event_id'],'pattern':other['pattern'],
                        'status':other['latest_status'],'distance_sessions':distance,
                        'direction':other['direction']}
                (corroborating if other['direction']==direction else contradicting).append(item)
        corroborating.sort(key=lambda x:(x['distance_sessions'],x['event_id']))
        contradicting.sort(key=lambda x:(x['distance_sessions'],x['event_id']))
        # At most ONE independent supporting evidence; no piling up dozens of candles.
        peer = corroborating[0] if corroborating and not contradicting else None
        bonus = 0.0
        if peer:
            bonus = BONUS_CONFIRMED if (ev['latest_status']=='CONFIRMED' and peer['status']=='CONFIRMED') else BONUS_PENDING
        bull_bonus = bonus if direction=='UP' else 0.0
        bear_bonus = bonus if direction=='DOWN' else 0.0
        bull = min(100.0,base_bull+bull_bonus)
        bear = min(100.0,base_bear+bear_bonus)
        decision = 'CHO' if contradicting and original_decision in ('MUA','BAN') else original_decision
        # Do NOT auto-upgrade CHO -> MUA/BAN: the original D6 has additional gates.
        if contradicting:
            status = 'MÂU THUẪN'
            note = 'Có mẫu hình khác hướng gần nhau; không cộng điểm đồng thuận. Cần xem xét thủ công.'
        elif peer:
            status = 'ĐỒNG THUẬN'
            note = (f"{ev['pattern']} và {peer['pattern']} cùng hướng {('tăng' if direction=='UP' else 'giảm')}; "
                    f"cách nhau {peer['distance_sessions']} phiên. +{bonus:g} điểm; "
                    'không thay thế điều kiện xác nhận và các bộ lọc D6.')
        elif direction=='BOTH':
            status = 'TRUNG LẬP'
            note = 'Mẫu hình không có hướng dự báo độc lập, không cộng điểm.'
        else:
            status = 'KHÔNG ĐỒNG THUẬN'
            note = f'Không có mẫu hình khác nhóm, cùng hướng trong {window} phiên.'
        try:
            explanation = json.loads(row.get('explanation_json') or '[]')
            if not isinstance(explanation,list): explanation=[]
        except (TypeError,ValueError):
            explanation=[]
        explanation = [x for x in explanation if not (isinstance(x,dict) and x.get('group')==LABEL)]
        explanation.append({'group':LABEL,'bullish':bull_bonus,'bearish':bear_bonus,'explanation':note})
        outputs.append({'event_id':row['event_id'],'bull_score':bull,'bear_score':bear,
                        'score_margin':round(abs(bull-bear),3),'decision':decision,
                        'base_bull_score':base_bull,'base_bear_score':base_bear,
                        'base_decision':original_decision,
                        'confluence_bonus_bull':bull_bonus,'confluence_bonus_bear':bear_bonus,
                        'confluence_status':status,'confluence_note':note,
                        'confluence_peers_json':json.dumps({'agree':corroborating[:5],'oppose':contradicting[:5]},ensure_ascii=False),
                        'explanation_json':json.dumps(explanation,ensure_ascii=False)})
    return outputs


def apply(db=DB, *, window=LOOKBACK, dry_run=False):
    db=Path(db)
    if not db.is_file():raise RuntimeError(f'Không tìm thấy database: {db}')
    with closing(sqlite3.connect(db)) as con:
        result=compute(con,window=window)
        if dry_run:
            return {'rows':len(result),'confluence':sum(x['confluence_status']=='ĐỒNG THUẬN' for x in result),
                    'conflicts':sum(x['confluence_status']=='MÂU THUẪN' for x in result),'written':False}
        with con:
            extra={'base_bull_score':'REAL','base_bear_score':'REAL','base_decision':'TEXT',
                   'confluence_bonus_bull':'REAL','confluence_bonus_bear':'REAL',
                   'confluence_status':'TEXT','confluence_note':'TEXT','confluence_peers_json':'TEXT'}
            existing=_columns(con,'signal_scores_day6')
            for c,t in extra.items():
                if c not in existing: con.execute(f'ALTER TABLE signal_scores_day6 ADD COLUMN {c} {t}')
            con.executemany('''UPDATE signal_scores_day6 SET bull_score=:bull_score,bear_score=:bear_score,
                score_margin=:score_margin,decision=:decision,explanation_json=:explanation_json,
                base_bull_score=:base_bull_score,base_bear_score=:base_bear_score,base_decision=:base_decision,
                confluence_bonus_bull=:confluence_bonus_bull,confluence_bonus_bear=:confluence_bonus_bear,
                confluence_status=:confluence_status,confluence_note=:confluence_note,
                confluence_peers_json=:confluence_peers_json WHERE event_id=:event_id''',result)
    return {'rows':len(result),'confluence':sum(x['confluence_status']=='ĐỒNG THUẬN' for x in result),
            'conflicts':sum(x['confluence_status']=='MÂU THUẪN' for x in result),'written':True}


def main():
    ap=argparse.ArgumentParser(description='SmartSignal D6 multi-pattern confirmation')
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true')
    g.add_argument('--apply',action='store_true')
    ap.add_argument('--window',type=int,default=LOOKBACK)
    args=ap.parse_args()
    if not 1<=args.window<=20:ap.error('window phải nằm trong 1..20')
    print('SMARTSIGNAL - D6 CONFLUENCE')
    result=apply(window=args.window,dry_run=args.check)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':main()
