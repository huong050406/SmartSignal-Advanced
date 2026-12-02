"""Read-only database checks and isolated deterministic mock tests for SSI daily sync."""
import json
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, date
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.ssi_daily_sync import DB, SyncError, latest_allowed_day, date_iso, parse_bar, synchronize

TZ=ZoneInfo('Asia/Ho_Chi_Minh')

def demo_db(p):
    with closing(sqlite3.connect(p)) as con:
        con.execute('CREATE TABLE daily_bars(symbol TEXT,trading_date TEXT,open REAL,high REAL,low REAL,close REAL,volume INTEGER,value REAL,PRIMARY KEY(symbol,trading_date))')
        con.execute('INSERT INTO daily_bars VALUES (?,?,?,?,?,?,?,?)',('AAA','2026-11-19',10000,10200,9900,10000,100000,1000000000))
        con.commit()

def fixture(token,symbol,start,end):
    return [dict(symbol='AAA',trading_date='2026-11-19',open=10000,high=10200,low=9900,close=10000,volume=100000,value=1000000000),
            dict(symbol='AAA',trading_date='2026-11-20',open=10000,high=10300,low=9950,close=10200,volume=115000,value=1173000000)]

def main():
    checks=[]
    def ok(label,test):
        checks.append((label,bool(test)))
    pre=datetime(2026,11,20,10,0,tzinfo=TZ)
    post=datetime(2026,11,20,17,0,tzinfo=TZ)
    ok('Friday morning -> Thursday', str(latest_allowed_day(pre))=='2026-11-19')
    ok('Friday after 16:00 -> Friday', str(latest_allowed_day(post))=='2026-11-20')
    ok('Weekend -> Friday', str(latest_allowed_day(datetime(2026,11,21,18,0,tzinfo=TZ)))=='2026-11-20')
    ok('SSI dates', date_iso('20/11/2026')=='2026-11-20')
    ok('V3 dates',date_iso('2026-11-20')=='2026-11-20')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'demo.db';demo_db(path)
        check=synchronize(path,now=post,apply=False,token_provider=lambda:'fake',fetcher=fixture)
        ok('Dry check sees one candle',check['fetched_new']==1 and check['inserted']==0)
        with closing(sqlite3.connect(path)) as con:
            ok('Dry run unchanged',con.execute('SELECT COUNT(*) FROM daily_bars').fetchone()[0]==1)
        apply=synchronize(path,now=post,apply=True,token_provider=lambda:'fake',fetcher=fixture)
        ok('Append one candle',apply['inserted']==1)
        again=synchronize(path,now=post,apply=True,token_provider=lambda:'fake',fetcher=fixture)
        ok('No duplicates on rerun',again['inserted']==0)
        with closing(sqlite3.connect(path)) as con:
            ok('Preserve original close',con.execute("SELECT close FROM daily_bars WHERE trading_date='2026-11-19'").fetchone()[0]==10000)
            ok('New close correct',con.execute("SELECT close FROM daily_bars WHERE trading_date='2026-11-20'").fetchone()[0]==10200)
        def bad(t,s,a,b):
            x=fixture(t,s,a,b)
            x[0]={**x[0],'close':10.0}
            return x
        other=Path(d)/'unsafe.db';demo_db(other)
        blocked=synchronize(other,now=post,apply=True,token_provider=lambda:'fake',fetcher=bad)
        ok('Reject inconsistent unit scale',bool(blocked['errors']) and blocked['inserted']==0)
        with closing(sqlite3.connect(other)) as con:
            ok('Blocked batch unchanged',con.execute('SELECT COUNT(*) FROM daily_bars').fetchone()[0]==1)
    if DB.exists():
        with closing(sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro',uri=True)) as con:
            names={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            ok('daily_bars exists','daily_bars' in names)
            if 'daily_bars' in names:
                ok('No duplicate symbol/date',con.execute('SELECT COUNT(*)-COUNT(DISTINCT symbol||"|"||trading_date) FROM daily_bars').fetchone()[0]==0)
                ok('All bar OHLC valid',con.execute('SELECT COUNT(*) FROM daily_bars WHERE NOT (low>0 AND low<=open AND low<=close AND high>=open AND high>=close AND volume>=0)').fetchone()[0]==0)
                print('Latest daily bars:',con.execute('SELECT MAX(trading_date),COUNT(*) FROM daily_bars').fetchone())
                if 'daily_indicators' in names:
                    b=con.execute('SELECT MAX(trading_date) FROM daily_bars').fetchone()[0]
                    i=con.execute('SELECT MAX(trading_date) FROM daily_indicators').fetchone()[0]
                    print('Indicators up to:',i, '| Bars up to:',b)
                    if i != b:
                        print('WARNING: D2 indicators stale; recompute D2-D8 before treating scores as current.')
    print('SMARTSIGNAL - SSI DAILY SYNC AUDIT')
    for label,yes in checks:
        print(('PASS ' if yes else 'FAIL ')+label)
    issues=[x for x,yes in checks if not yes]
    print(f'Checks: {len(checks)} | Failed: {len(issues)}')
    print('KET LUAN:', 'PASS' if not issues else 'FAIL')
    if issues: raise SystemExit(1)

if __name__=='__main__':main()
