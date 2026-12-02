"""Luu de doi chieu Hai dinh/Hai day V2 vao mot bang RIENG trong SQLite.

Khong sua pattern_events, pattern_status_history, academy_evaluations, scores hay backtest.
Chay tu thu muc goc: python -m scripts.save_pattern_v2
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import argparse
import json
import sqlite3

import pandas as pd

from scripts.pattern_review_v2 import DB, Rule, TERMS, detect_double_patterns

FIELDS = [
    'event_id_v2', 'symbol', 'pattern', 'label', 'direction',
    'start_date', 'middle_date', 'second_date', 'available_date', 'status',
    'breakout_date', 'invalid_date', 'p1', 'pmid', 'p2', 'neckline',
    'similarity_pct', 'depth_pct', 'prior_trend_pct', 'breakout_rvol',
    'source_version', 'rules_json', 'computed_at'
]

DDL = '''CREATE TABLE pattern_events_v2 (
    event_id_v2 TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    pattern TEXT NOT NULL CHECK(pattern IN ('DOUBLE_TOP','DOUBLE_BOTTOM')),
    label TEXT NOT NULL,
    direction TEXT NOT NULL CHECK(direction IN ('UP','DOWN')),
    start_date TEXT NOT NULL,
    middle_date TEXT NOT NULL,
    second_date TEXT NOT NULL,
    available_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('CANDIDATE','CONFIRMED','BREAKOUT_WEAK','INVALIDATED','EXPIRED')),
    breakout_date TEXT,
    invalid_date TEXT,
    p1 REAL NOT NULL,
    pmid REAL NOT NULL,
    p2 REAL NOT NULL,
    neckline REAL NOT NULL,
    similarity_pct REAL NOT NULL,
    depth_pct REAL NOT NULL,
    prior_trend_pct REAL NOT NULL,
    breakout_rvol REAL,
    source_version TEXT NOT NULL,
    rules_json TEXT NOT NULL,
    computed_at TEXT NOT NULL
)'''


def _connection(db, readonly=False):
    if readonly:
        return sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro', uri=True)
    return sqlite3.connect(db)


def build(db=DB, backup=True):
    db = Path(db).resolve()
    if not db.exists():
        raise FileNotFoundError(f'Khong tim thay SQLite: {db}')

    rule = Rule()
    rows = []
    now = datetime.now().astimezone().isoformat(timespec='seconds')
    rules_json = json.dumps(asdict(rule), ensure_ascii=False, sort_keys=True)

    # Doc toan bo du lieu dau vao truoc khi ghi; bao toan bang cu neu phat hien loi.
    with _connection(db, readonly=True) as con:
        symbols = [r[0] for r in con.execute('SELECT DISTINCT symbol FROM daily_bars ORDER BY symbol')]
        for symbol in symbols:
            bars = pd.read_sql_query(
                'SELECT trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',
                con, params=(symbol,)
            )
            pivots = pd.read_sql_query(
                'SELECT pivot_date,confirmed_date,direction,price FROM pivot_events WHERE symbol=? ORDER BY pivot_date',
                con, params=(symbol,)
            )
            matches = detect_double_patterns(bars, pivots, rule)
            if matches.empty:
                continue
            for event in matches.to_dict('records'):
                event_id = '|'.join([symbol, event['pattern'], event['start_date'], event['middle_date'], event['second_date']])
                rows.append({
                    'event_id_v2': event_id, 'symbol': symbol,
                    **event, 'source_version': 'V2_PILOT_DOUBLE_V1',
                    'rules_json': rules_json, 'computed_at': now
                })

    ids = [r['event_id_v2'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('Phat hien event_id_v2 trung lap; khong ghi SQLite')

    # Tao ban sao SQLite dung backup API, an toan voi WAL.
    backup_path = None
    if backup:
        backup_path = db.parent / f'{db.stem}_truoc_pattern_v2_{datetime.now().strftime("%Y%m%d_%H%M%S_%f")}.db'
        with _connection(db, readonly=True) as source, sqlite3.connect(backup_path) as destination:
            source.backup(destination)

    # Transaction: khi ghi that bai, bang cu van giu nguyen.
    with _connection(db) as con:
        try:
            con.execute('BEGIN IMMEDIATE')
            con.execute('DROP TABLE IF EXISTS pattern_events_v2')
            con.execute(DDL)
            con.executemany(
                f'INSERT INTO pattern_events_v2 ({",".join(FIELDS)}) VALUES ({",".join("?" for _ in FIELDS)})',
                [tuple(None if pd.isna(r.get(k)) else r.get(k) for k in FIELDS) for r in rows]
            )
            con.execute('CREATE INDEX idx_pattern_v2_symbol ON pattern_events_v2(symbol, available_date)')
            con.execute('CREATE INDEX idx_pattern_v2_status ON pattern_events_v2(status, pattern)')
            con.commit()
        except Exception:
            con.rollback()
            raise

    print('SMARTSIGNAL - SAVE PATTERN V2')
    print('Database:', db)
    print('Backup:', backup_path if backup_path else 'Da tat sao luu')
    print('Symbols:', len(symbols))
    print('Rows V2:', len(rows))
    print('By pattern:', pd.Series([r['pattern'] for r in rows]).value_counts().to_dict() if rows else {})
    print('By status:', pd.Series([r['status'] for r in rows]).value_counts().to_dict() if rows else {})
    print('Ke thua cac bang D3-D8: KHONG THAY DOI')
    print('KET LUAN: SAVED')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, default=DB)
    parser.add_argument('--no-backup', action='store_true')
    args = parser.parse_args()
    build(args.db, backup=not args.no_backup)
