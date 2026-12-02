"""Audit historical trade timing, data lineage, and OHLC exit rules.
Run: python -m scripts.audit_day7
"""
import math
import sqlite3
import pandas as pd
from apps.radar_day5 import DB
from contextlib import closing
from apps.trade_lab_day7 import simulate_one, VERSION


def eq(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-7, abs_tol=1e-6)


def main():
    with sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro', uri=True) as con:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'trade_lab_day7' not in tables:
            raise SystemExit('FAIL: Chua co bang trade_lab_day7; chay trade_lab_day7 truoc')
        df = pd.read_sql_query('SELECT * FROM trade_lab_day7', con)
        events = pd.read_sql_query(
            "SELECT e.* FROM pattern_events e "
            "WHERE EXISTS (SELECT 1 FROM trade_lab_day7 t "
            "WHERE t.event_id=e.event_id)",
            con
        )

        hist = pd.read_sql_query(
            "SELECT h.* FROM pattern_status_history h "
            "WHERE h.status='CONFIRMED' AND EXISTS ("
            "SELECT 1 FROM trade_lab_day7 t "
            "WHERE t.event_id=h.event_id)",
            con
        )

        ind = pd.read_sql_query(
            "SELECT i.symbol,i.trading_date,i.atr14 "
            "FROM daily_indicators i WHERE EXISTS ("
            "SELECT 1 FROM trade_lab_day7 t "
            "WHERE t.symbol=i.symbol "
            "AND t.confirmed_date=i.trading_date)",
            con
        )

        newest = str(con.execute(
            "SELECT MAX(trading_date) FROM daily_bars"
        ).fetchone()[0])

    issues = []
    if df.empty:
        issues.append('No trades')
    if df.event_id.duplicated().any():
        issues.append('Duplicate events')
    confirm = (hist[hist.status == 'CONFIRMED']
               .sort_values(['status_date', 'sequence'])
               .drop_duplicates('event_id', keep='first')
               .set_index('event_id')['status_date'].to_dict())
    event_index = events.set_index('event_id').to_dict('index')
    current_symbol = None
    positions = {}
    g = None
    indmap = {(str(x['symbol']), str(x['trading_date'])): x
              for x in ind.to_dict('records')}
    replayed = 0

    for r in df.sort_values(
        ['symbol', 'confirmed_date']
    ).to_dict('records'):
        key = r['event_id']
        if key not in confirm or key not in event_index:
            issues.append((key, 'Event not in confirmed D3 history'))
            continue
        e = event_index[key]
        if r['confirmed_date'] != confirm[key] or r['confirmed_date'] < e['available_date']:
            issues.append((key, 'Wrong historical confirm date'))
        if r['confirmed_date'] != r['score_asof_date']:
            issues.append((key, 'Score uses later date'))
        if not (r['available_date'] <= r['confirmed_date'] < r['entry_date'] <= r['exit_date'] <= newest):
            issues.append((key, 'Lookahead/timing violation'))
        if r['model_version'] != VERSION:
            issues.append((key, 'Model version mismatch'))
        symbol = r['symbol']
        if symbol != current_symbol:

            with closing(sqlite3.connect(
                DB.resolve().as_uri() + "?mode=ro",
                uri=True
            )) as price_con:

                g = pd.read_sql_query(
                    "SELECT * FROM daily_bars "
                    "WHERE symbol=? ORDER BY trading_date",
                    price_con, params=(symbol,)
                ).reset_index(drop=True)

            positions = {
                d: i for i, d in enumerate(g.trading_date)
            }

            current_symbol = symbol

        if r['confirmed_date'] not in positions:
            issues.append((key, 'Missing dates'))
            continue

        signal_idx = positions[r['confirmed_date']]
        if signal_idx + 1 >= len(g) or g.iloc[signal_idx+1]['trading_date'] != r['entry_date']:
            issues.append((key, 'Entry not next trading open'))
        expected_entry = float(g.iloc[signal_idx+1]['open']) if signal_idx+1<len(g) else None
        if expected_entry is not None and not eq(expected_entry, r['entry_price']):
            issues.append((key, 'Wrong entry open price'))
        signal_ind = indmap.get((symbol, r['confirmed_date']))
        if signal_ind is None or not eq(signal_ind['atr14'], r['atr14_at_signal']):
            issues.append((key, 'ATR not from signal date'))
            continue
        side = 1 if r['direction'] == 'UP' else -1
        result, err = simulate_one(
            g, signal_idx, side, float(r['atr14_at_signal']),
            horizon=int(r['horizon_sessions']),
            stop_atr=float(r['stop_atr_multiplier']),
            reward_r=float(r['target_rr']),
            fee_bps=float(r['fee_bps_per_side']))
        if err or result is None:
            issues.append((key, 'Cannot replay: ' + str(err)))
            continue
        replayed += 1

        for field in ('entry_date', 'exit_date', 'exit_reason', 'holding_sessions'):
            if r[field] != result[field]:
                issues.append((key, field))
        for field in ('entry_price', 'stop_price', 'target_price',
                      'exit_price', 'gross_return_pct', 'net_return_pct',
                      'r_multiple', 'risk_per_share'):
            if not eq(r[field], result[field]):
                issues.append((key, field))
        if r['historical_d6_decision'] not in ('MUA', 'BAN', 'CHO'):
            issues.append((key, 'Invalid historical D6 decision'))
        if len(issues) >= 100:
            break
    print('\nSMARTSIGNAL - DAY 7 AUDIT')
    print('As-of:', newest, '| Trades:', len(df))
    print('Issues:', len(issues), issues[:12])
    print("REPLAYED TRADES:", replayed)
    print("EXPECTED TRADES:", len(df))

    passed = (
        not issues
        and len(df) > 0
        and replayed == len(df)
    )
    print('KET LUAN:', 'PASS' if passed else 'FAIL')
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
