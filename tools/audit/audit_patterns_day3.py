"""SmartSignal Day 3 audit. Place in SmartSignal_Setup/scripts/.
Run: python -m scripts.audit_patterns_day3
Read-only checks; does not modify SQLite.
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'


def main():
    if not DB.exists():
        raise FileNotFoundError(f'Khong thay SQLite: {DB}')
    con = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
    try:
        p = con.execute('SELECT COUNT(*) FROM pattern_events').fetchone()[0]
        hist = con.execute('SELECT COUNT(*) FROM pattern_status_history').fetchone()[0]
        bad_dates = con.execute('''SELECT COUNT(*) FROM pattern_events
             WHERE start_date>end_date OR end_date>available_date
                OR available_date>status_date''').fetchone()[0]
        bad_hist = con.execute('''SELECT COUNT(*) FROM pattern_status_history h
            JOIN pattern_events e ON h.event_id=e.event_id
            WHERE h.status_date < e.available_date OR h.status_date>e.status_date''').fetchone()[0]
        orphan = con.execute('''SELECT COUNT(*) FROM pattern_status_history h
            LEFT JOIN pattern_events e ON e.event_id=h.event_id WHERE e.event_id IS NULL''').fetchone()[0]
        missing = con.execute('''SELECT COUNT(*) FROM pattern_events e
            WHERE NOT EXISTS (SELECT 1 FROM pattern_status_history h WHERE h.event_id=e.event_id)''').fetchone()[0]
        mismatches = con.execute('''SELECT COUNT(*) FROM pattern_events e WHERE
          (SELECT h.status FROM pattern_status_history h WHERE h.event_id=e.event_id
           ORDER BY h.status_date DESC,h.sequence DESC LIMIT 1)<>e.latest_status''').fetchone()[0]
        bad_status = con.execute('''SELECT COUNT(*) FROM pattern_status_history
          WHERE status NOT IN ('FORMING','CANDIDATE','CONFIRMED','INVALIDATED','BREAKOUT_WEAK','EXPIRED')''').fetchone()[0]
        bad_availability = con.execute('''SELECT COUNT(*) FROM pattern_events e
          WHERE NOT EXISTS (SELECT 1 FROM daily_bars b WHERE b.symbol=e.symbol
             AND b.trading_date=e.available_date)''').fetchone()[0]
        total_bars = con.execute('SELECT COUNT(*) FROM daily_bars').fetchone()[0]
        print('SMARTSIGNAL - DAY 3 AUDIT')
        print(f'Daily bars: {total_bars} | Pattern events: {p} | Status history: {hist}')
        for label,n in [('Invalid chronology',bad_dates),('History before availability',bad_hist),('Orphan history',orphan),('Missing history',missing),('Status mismatch',mismatches),('Unknown status',bad_status),('Invalid available date',bad_availability)]:
            print(f'{label}: {n}')
        print('By category/status:')
        for cat,status,n in con.execute('SELECT category,latest_status,COUNT(*) FROM pattern_events GROUP BY category,latest_status ORDER BY category,latest_status'):
            print(f'  {cat} {status}: {n}')
        passed=(p>0 and hist>=p and sum((bad_dates,bad_hist,orphan,missing,mismatches,bad_status,bad_availability))==0)
        print('KET LUAN:', 'PASS' if passed else 'FAIL')
        if not passed:raise SystemExit(1)
    finally:
        con.close()


if __name__ == '__main__':
    main()
