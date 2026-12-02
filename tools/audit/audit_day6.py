"""Audit D6 base scoring + multi-pattern confluence without modifying SQLite.

Checks expected raw score against score_one(), then independently checks stored
bonus/decision/component against the confluence module's deterministic output.
"""
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

from apps.radar_day5 import DB, read_all, build_radar
from engine.scores_day6 import score_one, VERSION
from pipeline.d6_confluence import compute as compute_confluence, LABEL


def close_enough(a, b):
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-7)
    except (TypeError, ValueError, OverflowError):
        return False


def main():
    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    bars, indicators, piv, divergences, events, hist, academy, snapshots = read_all(
        DB, symbols=ACTIVE_UNIVERSE
    )
    asof = str(bars.trading_date.max())
    radar = build_radar(bars, piv, divergences, events, hist, academy, asof, watch=20, confirm=5)
    uri = f"file:{Path(DB).resolve().as_posix()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        con.row_factory = sqlite3.Row
        scores = [dict(r) for r in con.execute('SELECT * FROM signal_scores_day6 ORDER BY event_id')]
        columns = {r[1] for r in con.execute('PRAGMA table_info(signal_scores_day6)')}
        # Reconstruct expected confluence using the same deterministic rule set,
        # then also audit the underlying base score independently via score_one.
        confluence_expected = {r['event_id']: r for r in compute_confluence(con)}

    problems = []
    score_map = {r['event_id']: r for r in scores}
    radar_map = {r['event_id']: r for r in radar.to_dict('records')}
    if len(score_map) != len(scores):
        problems.append('Trung event_id')
    if set(score_map) != set(radar_map):
        problems.append('Khong khop Radar va Score')

    required = {'base_bull_score', 'base_bear_score', 'base_decision',
                'confluence_bonus_bull', 'confluence_bonus_bear',
                'confluence_status', 'confluence_note', 'confluence_peers_json'}
    missing = sorted(required - columns)
    if missing:
        problems.append(('Missing D6 confluence columns', missing))

    bars = bars.sort_values(['symbol', 'trading_date'])
    latest_bars = {}
    previous_bars = {}
    for symbol, g in bars.groupby('symbol'):
        g = g.reset_index(drop=True)
        latest_bars[symbol] = g.iloc[-1].to_dict()
        previous_bars[symbol] = g.iloc[-2].to_dict() if len(g) > 1 else None
    indicator_map = {(str(r['symbol']), str(r['trading_date'])): r
                     for r in indicators[
                         indicators.trading_date == asof
                     ].to_dict('records')}

    for event_id, stored in score_map.items():
        if event_id not in radar_map:
            continue
        event = radar_map[event_id]
        symbol = str(stored['symbol'])
        if symbol not in latest_bars:
            problems.append((event_id, 'Missing symbol'))
            continue
        bar = latest_bars[symbol]
        indicator = indicator_map.get((symbol, str(bar['trading_date'])), {})
        base = score_one(event, bar, previous_bars[symbol], indicator, asof)
        combined = confluence_expected.get(event_id)
        if combined is None:
            problems.append((event_id, 'Missing expected confluence'))
            continue

        # Original seven-score rules are still authoritative for base scoring.
        for stored_col, raw_col in [('base_bull_score','bull_score'),
                                    ('base_bear_score','bear_score')]:
            if not close_enough(stored.get(stored_col), base[raw_col]):
                problems.append((event_id, f'Wrong {stored_col}'))
        if stored.get('base_decision') != base['decision']:
            problems.append((event_id, 'Wrong base_decision'))

        # The recorded final score must be the capped base plus bonus.
        for side in ('bull', 'bear'):
            field = f'{side}_score'
            bonus_field = f'confluence_bonus_{side}'
            expected_total = round(min(100.0, float(base[field]) + float(stored.get(bonus_field) or 0)), 2)
            if not close_enough(stored[field], expected_total):
                problems.append((event_id, f'Wrong {field}'))
        if not close_enough(stored['score_margin'], abs(float(stored['bull_score']) - float(stored['bear_score']))):
            problems.append((event_id, 'Wrong score_margin'))

        # Re-evaluate the current confluence algorithm and all its stored outputs.
        for field in ('confluence_bonus_bull', 'confluence_bonus_bear',
                      'bull_score', 'bear_score', 'score_margin'):
            if not close_enough(stored.get(field), combined[field]):
                problems.append((event_id, f'Confluence mismatch: {field}'))
        for field in ('confluence_status', 'confluence_note', 'decision'):
            if stored.get(field) != combined[field]:
                problems.append((event_id, f'Confluence mismatch: {field}'))
        try:
            if json.loads(stored.get('confluence_peers_json') or 'null') != json.loads(combined['confluence_peers_json']):
                problems.append((event_id, 'Wrong confluence_peers_json'))
        except (ValueError, TypeError):
            problems.append((event_id, 'Invalid confluence_peers_json'))

        for col in ('latest_status', 'bar_date', 'available_date',
                    'status_date', 'pattern_direction', 'model_version'):
            if stored.get(col) != base[col]:
                problems.append((event_id, f'Wrong {col}'))
        if stored.get('model_version') != VERSION:
            problems.append((event_id, 'Unexpected model_version'))
        if stored.get('asof_date') != asof or stored.get('bar_date') != asof:
            problems.append((event_id, 'Wrong as-of/bar date'))
        if stored.get('available_date') and stored['available_date'] > asof:
            problems.append((event_id, 'Future pattern'))
        if stored.get('status_date') and stored['status_date'] > asof:
            problems.append((event_id, 'Future status'))
        if stored.get('decision') not in {'MUA', 'BAN', 'CHO'}:
            problems.append((event_id, 'Unknown decision'))
        if not all(0 <= float(stored[c]) <= 100 for c in ('bull_score','bear_score')):
            problems.append((event_id, 'Invalid score range'))
        if stored.get('latest_status') != 'CONFIRMED' and stored.get('decision') != 'CHO':
            problems.append((event_id, 'Premature signal'))
        if stored['decision'] == 'MUA' and (stored['pattern_direction'] != 'UP'
              or stored['bull_score'] < 65 or stored['bull_score'] - stored['bear_score'] < 15):
            problems.append((event_id, 'Incorrect MUA'))
        if stored['decision'] == 'BAN' and (stored['pattern_direction'] != 'DOWN'
              or stored['bear_score'] < 65 or stored['bear_score'] - stored['bull_score'] < 15):
            problems.append((event_id, 'Incorrect BAN'))
        # Confluence can downgrade a prior MUA/BAN to CHO; never upgrade a prior CHO.
        if base['decision'] == 'CHO' and stored['decision'] != 'CHO':
            problems.append((event_id, 'Confluence upgraded CHO to trade'))

        try:
            parts = json.loads(stored['explanation_json'])
            raw_parts = json.loads(base['explanation_json'])
            if not isinstance(parts, list) or len(parts) != len(raw_parts) + 1:
                problems.append((event_id, 'Wrong component count'))
                continue
            if parts[:-1] != raw_parts:
                problems.append((event_id, 'Base components changed'))
            bonus_parts = [p for p in parts if isinstance(p, dict) and p.get('group') == LABEL]
            if len(bonus_parts) != 1 or parts[-1].get('group') != LABEL:
                problems.append((event_id, 'Wrong confluence component'))
            else:
                p = bonus_parts[0]
                if (not close_enough(p['bullish'], stored.get('confluence_bonus_bull'))
                    or not close_enough(p['bearish'], stored.get('confluence_bonus_bear'))
                    or p.get('explanation') != stored.get('confluence_note')):
                    problems.append((event_id, 'Wrong confluence component values'))
            total_bull = sum(float(p['bullish']) for p in parts)
            total_bear = sum(float(p['bearish']) for p in parts)
            if not close_enough(min(100, total_bull), stored['bull_score']):
                problems.append((event_id, 'Bull components mismatch'))
            if not close_enough(min(100, total_bear), stored['bear_score']):
                problems.append((event_id, 'Bear components mismatch'))
        except (ValueError, TypeError, KeyError, AttributeError):
            problems.append((event_id, 'Invalid explanation JSON'))

    print('\nSMARTSIGNAL - DAY 6 AUDIT (BASE + CONFLUENCE)')
    print('As-of:', asof)
    print('Radar events:', len(radar))
    print('Score records:', len(scores))
    print('Confluence components expected:', 8)
    print('Decisions:', {x: sum(r['decision'] == x for r in scores) for x in ('MUA','BAN','CHO')})
    print('Problems:', len(problems))
    for problem in problems[:20]:
        print(' ', problem)
    passed = not problems and bool(scores)
    print('KET LUAN:', 'PASS' if passed else 'FAIL')
    if not passed:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
