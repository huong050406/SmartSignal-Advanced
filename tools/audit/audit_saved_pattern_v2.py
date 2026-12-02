"""Audit bang thu nghiem V2; khong chinh sua SQLite."""
import json
import sqlite3
import pandas as pd
from scripts.pattern_review_v2 import DB, Rule, detect_double_patterns


def main(db=DB):
    issues = []
    with sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro', uri=True) as con:
        present = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pattern_events_v2'").fetchone()
        if not present:
            print('KET LUAN: FAIL - Chua co bang pattern_events_v2. Chay python -m scripts.save_pattern_v2')
            raise SystemExit(1)
        saved = pd.read_sql_query('SELECT * FROM pattern_events_v2 ORDER BY event_id_v2', con)
        symbols = [r[0] for r in con.execute('SELECT DISTINCT symbol FROM daily_bars ORDER BY symbol')]
        expected = []
        for symbol in symbols:
            bars = pd.read_sql_query('SELECT trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date', con, params=(symbol,))
            piv = pd.read_sql_query('SELECT pivot_date,confirmed_date,direction,price FROM pivot_events WHERE symbol=? ORDER BY pivot_date', con, params=(symbol,))
            cases = detect_double_patterns(bars, piv, Rule())
            if not cases.empty:
                for rec in cases.to_dict('records'):
                    rec['symbol'] = symbol
                    rec['event_id_v2'] = '|'.join([symbol, rec['pattern'], rec['start_date'], rec['middle_date'], rec['second_date']])
                    expected.append(rec)
        actual_ids = saved.event_id_v2.tolist()
        expected_ids = [r['event_id_v2'] for r in expected]
        if len(actual_ids) != len(set(actual_ids)):
            issues.append('Trung ID')
        if set(actual_ids) != set(expected_ids):
            issues.append('Khong khop ID nhan dien')
        by_id = {r['event_id_v2']:r for r in expected}
        for r in saved.to_dict('records'):
            exp = by_id.get(r['event_id_v2'])
            if exp is None:
                continue
            for k in ('pattern','direction','start_date','middle_date','second_date','available_date','status','breakout_date','invalid_date'):
                a,b = r[k],exp[k]
                if pd.isna(a): a=None
                if pd.isna(b): b=None
                if a!=b:
                    issues.append(f'{r["event_id_v2"]}: {k}')
            for k in ('p1','pmid','p2','neckline','similarity_pct','depth_pct','prior_trend_pct','breakout_rvol'):
                a,b = r[k],exp[k]
                if pd.isna(a) and pd.isna(b):
                    continue
                if pd.isna(a) or pd.isna(b) or abs(float(a)-float(b))>1e-8:
                    issues.append(f'{r["event_id_v2"]}: {k}')
            if not(r['start_date'] < r['middle_date'] < r['second_date'] <= r['available_date']):
                issues.append(f'{r["event_id_v2"]}: Ngay pivot khong hop le')
            if pd.notna(r['breakout_date']) and str(r['breakout_date']) < str(r['available_date']):
                issues.append(f'{r["event_id_v2"]}: Breakout truoc ngay nhan dien')
            if json.loads(r['rules_json']) != Rule().__dict__:
                issues.append(f'{r["event_id_v2"]}: Nguong khong dong bo')
        print('SMARTSIGNAL - PATTERN V2 SQLITE AUDIT')
        print('Rows saved:', len(saved), '| Rows recalculated:', len(expected))
        print('Issues:', len(issues), issues[:10])
        print('KET LUAN:', 'PASS' if not issues else 'FAIL')
        if issues: raise SystemExit(1)

if __name__ == '__main__':
    main()
