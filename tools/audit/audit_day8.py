"""SmartSignal D8 - read-only integration audit and handoff report.

Run: python -m scripts.audit_day8
Optional: python -m scripts.audit_day8 --full
No database writes. Output: data/reports/day8_audit.json, day8_audit.md
"""
from __future__ import annotations
import argparse
import json
import math
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
DB = ROOT / 'src' / 'data' / 'smartsignal.db'
REPORT_DIR = ROOT / 'src' / 'data' / 'reports'

REQUIRED = {
    'daily_bars': {'symbol', 'trading_date', 'open', 'high', 'low', 'close', 'volume'},
    'daily_indicators': {'symbol', 'trading_date', 'ema20', 'ema50', 'rsi14', 'macd', 'macd_signal', 'macd_hist', 'atr14', 'rvol20'},
    'pivot_events': {'symbol', 'pivot_date', 'confirmed_date'},
    'divergence_events': {'symbol', 'confirmed_date'},
    'pattern_events': {'event_id', 'symbol', 'pattern', 'available_date'},
    'pattern_status_history': {'event_id', 'status', 'status_date'},
    'academy_evaluations': {'event_id', 'duration_group', 'duration_sessions'},
    'signal_scores_day6': {'event_id', 'symbol', 'asof_date', 'bar_date', 'decision', 'bull_score', 'bear_score'},
    'trade_lab_day7': {'event_id', 'symbol', 'confirmed_date', 'entry_date', 'exit_date', 'direction', 'net_return_pct', 'historical_d6_decision'},
}
APP_FILES = [
    'src/apps/radar_day5.py',
    'src/engine/scores_day6.py',
    'src/apps/trade_lab_day7.py',
    'src/apps/smart_radar_app.py',
    'tools/audit/audit_day5.py',
    'tools/audit/audit_day6.py',
    'tools/audit/audit_day7.py'
]


def audit(full=False, strict_active=True):
    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    selected = tuple(ACTIVE_UNIVERSE)

    if len(selected) != 300 or len(set(selected)) != 300:
        raise ValueError("Invalid active universe")

    marks = ",".join("?" for _ in selected)

    errors, warnings, checks, metrics = [], [], [], {}

    def check(name, condition, details=None, critical=True):
        item = {'check': name, 'pass': bool(condition)}
        if details is not None:
            item['details'] = details
        checks.append(item)
        if not condition:
            (errors if critical else warnings).append(f'{name}: {details or "FAILED"}')

    check('Database tồn tại', DB.is_file(), str(DB))
    if not DB.is_file():
        return {'status': 'FAIL', 'errors': errors, 'warnings': warnings, 'checks': checks, 'metrics': metrics}

    for file in APP_FILES:
        check('Tệp ' + file, (ROOT / file).is_file(), critical=True)

    # Open SQLite in read-only mode; never modify original stored data.
    uri = f'file:{DB.resolve().as_posix()}?mode=ro'
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        check('Mở SQLite ở chế độ đọc', False, str(exc))
        return {'status': 'FAIL', 'errors': errors, 'warnings': warnings, 'checks': checks, 'metrics': metrics}

    def scalar(sql, params=()):
        return con.execute(sql, params).fetchone()[0]

    try:
        qc = scalar('PRAGMA quick_check')
        check('SQLite quick_check', qc == 'ok', qc)
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, needed in REQUIRED.items():
            exists = table in tables
            check('Bảng ' + table, exists)
            if not exists:
                continue
            columns = {r[1] for r in con.execute(f'PRAGMA table_info({table})')}
            missing = sorted(needed - columns)
            check('Cột ' + table, not missing, missing or 'đủ')
            metrics[table] = scalar(f'SELECT COUNT(*) FROM {table}')
            check('Bảng không rỗng ' + table, metrics[table] > 0)

        if 'daily_bars' in tables:
            metrics['latest_bar'] = scalar('SELECT MAX(trading_date) FROM daily_bars')
            metrics['earliest_bar'] = scalar('SELECT MIN(trading_date) FROM daily_bars')
            metrics['symbols'] = scalar('SELECT COUNT(DISTINCT symbol) FROM daily_bars')
            duplicate = scalar('''SELECT COUNT(*) FROM (SELECT symbol, trading_date
                FROM daily_bars GROUP BY symbol, trading_date HAVING COUNT(*)>1)''')
            check('Không trùng nến mã-ngày', duplicate == 0, f'{duplicate} bản ghi trùng')
            invalid = scalar('''SELECT COUNT(*) FROM daily_bars WHERE
                open<=0 OR high<=0 OR low<=0 OR close<=0 OR volume<0 OR
                high<low OR high<open OR high<close OR low>open OR low>close OR
                open IS NULL OR high IS NULL OR low IS NULL OR close IS NULL OR volume IS NULL''')
            check('OHLCV cơ bản hợp lệ', invalid == 0, f'{invalid} nến bất thường')
        if 'daily_bars' in tables:

            active_count = scalar(
                "SELECT COUNT(DISTINCT symbol) FROM daily_bars "
                "WHERE symbol IN (" + marks + ")",
                selected
            )

            active_latest = scalar(
                "SELECT MAX(trading_date) FROM daily_bars "
                "WHERE symbol IN (" + marks + ")",
                selected
            )

            outside_count = scalar(
                "SELECT COUNT(DISTINCT symbol) FROM daily_bars "
                "WHERE symbol NOT IN (" + marks + ")",
                selected
            )

            outside_latest = scalar(
                "SELECT MAX(trading_date) FROM daily_bars "
                "WHERE symbol NOT IN (" + marks + ")",
                selected
            )

            metrics["active_symbols"] = active_count
            metrics["archive_symbols"] = outside_count
            metrics["active_latest"] = active_latest
            metrics["archive_latest"] = outside_latest

            check(
                "Active universe complete",
                active_count == 300,
                active_count
            )

            dates = con.execute(
                "SELECT last_date, COUNT(*) FROM ("
                "SELECT symbol, MAX(trading_date) AS last_date "
                "FROM daily_bars WHERE symbol IN (" + marks + ") "
                "GROUP BY symbol) GROUP BY last_date",
                selected
            ).fetchall()

            metrics["active_date_distribution"] = dict(dates)

            if len(dates) > 1:
                warnings.append(
                    "Active stocks have different latest dates. "
                    "Check suspension, missing bars or SSI sync."
                )

        if {'daily_bars','daily_indicators'} <= tables:
            # Active 300: require complete indicator coverage.
            active_gaps = scalar(
                """SELECT COUNT(*)
                   FROM daily_bars b
                   LEFT JOIN daily_indicators i
                     ON b.symbol=i.symbol
                    AND b.trading_date=i.trading_date
                   WHERE b.symbol IN (""" + marks + """)
                     AND i.symbol IS NULL""",
                selected
            )

            active_bars = scalar(
                "SELECT COUNT(*) FROM daily_bars WHERE symbol IN (" + marks + ")",
                selected
            )

            active_indicators = scalar(
                "SELECT COUNT(*) FROM daily_indicators WHERE symbol IN (" + marks + ")",
                selected
            )

            # Archive: indicators are optional, but existing indicators
            # must still link to a valid original daily bar.
            archive_bars = scalar(
                "SELECT COUNT(*) FROM daily_bars WHERE symbol NOT IN (" + marks + ")",
                selected
            )

            archive_indicators = scalar(
                "SELECT COUNT(*) FROM daily_indicators WHERE symbol NOT IN (" + marks + ")",
                selected
            )

            orphans = scalar(
                """SELECT COUNT(*)
                   FROM daily_indicators i
                   LEFT JOIN daily_bars b
                     ON i.symbol=b.symbol
                    AND i.trading_date=b.trading_date
                   WHERE b.symbol IS NULL"""
            )

            metrics["active_indicator_coverage"] = {
                "bars": active_bars,
                "indicators": active_indicators,
                "missing": active_gaps,
                "coverage_pct": round(
                    100 * (active_bars-active_gaps) / active_bars, 4
                ) if active_bars else 0
            }

            metrics["archive_indicator_coverage"] = {
                "bars": archive_bars,
                "indicators": archive_indicators,
                "missing": max(0, archive_bars-archive_indicators),
                "required": False
            }

            check(
                'Li?n k?t n?n v? ch? b?o',
                active_gaps == 0 and orphans == 0,
                f'Active thi?u={active_gaps}, ch? b?o kh?ng c? n?n={orphans}; '
                f'Archive kh?ng b?t bu?c c? ch? b?o'
            )

            dup = scalar(
                """SELECT COUNT(*) FROM (
                    SELECT symbol, trading_date
                    FROM daily_indicators
                    GROUP BY symbol, trading_date
                    HAVING COUNT(*)>1
                )"""
            )
            check('Kh?ng tr?ng ch? b?o m?-ng?y', dup == 0, f'{dup} b?n ghi tr?ng')
        if {'pattern_events', 'pattern_status_history'} <= tables:
            unknown = scalar('''SELECT COUNT(*) FROM pattern_status_history h LEFT JOIN pattern_events e
                ON h.event_id=e.event_id WHERE e.event_id IS NULL''')
            future = scalar('''SELECT COUNT(*) FROM pattern_status_history h JOIN pattern_events e
                ON h.event_id=e.event_id WHERE h.status_date<e.available_date''')
            check('Lịch sử trạng thái có sự kiện gốc', unknown == 0, f'{unknown} dòng thiếu event')
            check('Trạng thái không trước ngày nhận diện', future == 0, f'{future} dòng sai ngày')
            dup = scalar('''SELECT COUNT(*) FROM (SELECT event_id FROM pattern_events
                GROUP BY event_id HAVING COUNT(*)>1)''')
            check('event_id D3 không trùng', dup == 0, f'{dup} ID trùng')
        if {'academy_evaluations','pattern_events'} <= tables:
            orphan = scalar('''SELECT COUNT(*) FROM academy_evaluations a LEFT JOIN pattern_events e
                ON a.event_id=e.event_id WHERE e.event_id IS NULL''')
            check('D4 liên kết D3', orphan == 0, f'{orphan} dòng thiếu sự kiện')
        if {'signal_scores_day6','daily_bars','pattern_events'} <= tables:
            bad = scalar('''SELECT COUNT(*) FROM signal_scores_day6 WHERE decision NOT IN ('MUA','BAN','CHO')
                OR bull_score<0 OR bull_score>100 OR bear_score<0 OR bear_score>100
                OR bar_date>asof_date OR available_date>asof_date OR status_date>asof_date''')
            check('Điểm D6 hợp lệ và không có ngày tương lai', bad == 0, f'{bad} tín hiệu bất thường')
            dup = scalar('''SELECT COUNT(*) FROM (SELECT event_id FROM signal_scores_day6
                GROUP BY event_id HAVING COUNT(*)>1)''')
            check('D6 event_id duy nhất', dup == 0, f'{dup} ID trùng')
            dec = {k: v for k, v in con.execute('SELECT decision,COUNT(*) FROM signal_scores_day6 GROUP BY decision')}
            metrics['d6_decisions'] = dec
            asof_dates = [r[0] for r in con.execute('SELECT DISTINCT asof_date FROM signal_scores_day6')]
            check('Điểm D6 cùng ngày dữ liệu cuối', len(asof_dates)==1 and
                  asof_dates[0] == metrics.get('active_latest'), asof_dates)
        if 'signal_scores_day6' in tables:

            outside_scores = scalar(
                "SELECT COUNT(*) FROM signal_scores_day6 "
                "WHERE symbol NOT IN (" + marks + ")",
                selected
            )

            metrics["d6_outside_active"] = outside_scores

            check(
                "D6 active universe scope",
                outside_scores == 0,
                outside_scores,
                critical=strict_active
            )

            bad_gate = scalar(
                "SELECT COUNT(*) FROM signal_scores_day6 "
                "WHERE decision IN ('MUA','BAN') "
                "AND (latest_status IS NULL "
                "OR latest_status != 'CONFIRMED')"
            )

            check(
                "D6 confirmed decision gate",
                bad_gate == 0,
                bad_gate
            )

        if {'trade_lab_day7','pattern_events','pattern_status_history','daily_bars'} <= tables:
            dup = scalar('''SELECT COUNT(*) FROM (SELECT event_id FROM trade_lab_day7
                GROUP BY event_id HAVING COUNT(*)>1)''')
            check('D7 event_id duy nhất', dup == 0, f'{dup} ID trùng')
            invalid = scalar('''SELECT COUNT(*) FROM trade_lab_day7 t WHERE
                confirmed_date>=entry_date OR entry_date>exit_date OR
                available_date>confirmed_date OR score_asof_date!=confirmed_date OR
                exit_date> ? OR net_return_pct IS NULL OR
                direction NOT IN ('UP','DOWN')''', (metrics.get('latest_bar'),))
            check('D7 thứ tự thời gian và hướng lệnh', invalid == 0, f'{invalid} giao dịch sai')
            orphan = scalar('''SELECT COUNT(*) FROM trade_lab_day7 t LEFT JOIN pattern_events e
                ON t.event_id=e.event_id WHERE e.event_id IS NULL''')
            check('D7 sự kiện tồn tại trong D3', orphan == 0, f'{orphan} giao dịch thiếu event')
            confirmed_missing = scalar('''SELECT COUNT(*) FROM trade_lab_day7 t WHERE NOT EXISTS (
                SELECT 1 FROM pattern_status_history h WHERE h.event_id=t.event_id
                AND h.status='CONFIRMED' AND h.status_date=t.confirmed_date)''')
            check('D7 khớp ngày CONFIRMED', confirmed_missing == 0,
                  f'{confirmed_missing} giao dịch thiếu trạng thái CONFIRMED')
            dec = {k:v for k,v in con.execute('''SELECT historical_d6_decision,COUNT(*)
                FROM trade_lab_day7 GROUP BY historical_d6_decision''')}
            metrics['d7_historical_decisions'] = dec
            total, wins, avg = con.execute('''SELECT COUNT(*),SUM(CASE WHEN net_return_pct>0 THEN 1 ELSE 0 END),
                AVG(net_return_pct) FROM trade_lab_day7''').fetchone()
            filtered = con.execute('''SELECT COUNT(*), SUM(CASE WHEN net_return_pct>0 THEN 1 ELSE 0 END),
                AVG(net_return_pct) FROM trade_lab_day7 WHERE
                (direction='UP' AND historical_d6_decision='MUA') OR
                (direction='DOWN' AND historical_d6_decision='BAN')''').fetchone()
            metrics['d7_all'] = {'trades':total, 'win_rate_pct':round(100*wins/total,2) if total else None,
                                 'avg_net_return_pct':round(avg,3) if avg is not None else None}
            metrics['d7_d6_filtered'] = {
                'trades':filtered[0],
                'win_rate_pct':round(100*(filtered[1] or 0)/filtered[0],2) if filtered[0] else None,
                'avg_net_return_pct':round(filtered[2],3) if filtered[2] is not None else None}
        if 'trade_lab_day7' in tables:

            bad_s7 = scalar(
                "SELECT COUNT(*) FROM trade_lab_day7 "
                "WHERE category IS NULL OR category != 'S8'"
            )

            check(
                "D7 S8 only",
                bad_s7 == 0,
                bad_s7
            )

            bad_gate = scalar(
                "SELECT COUNT(*) FROM trade_lab_day7 WHERE "
                "direction IS NULL OR historical_d6_decision IS NULL "
                "OR NOT ("
                "(direction='UP' AND historical_d6_decision='MUA') OR "
                "(direction='DOWN' AND historical_d6_decision='BAN'))"
            )

            check(
                "D7 historical D6 gate",
                bad_gate == 0,
                bad_gate
            )

            for label, operator in [
                ("d7_active", "IN"),
                ("d7_archive", "NOT IN")
            ]:

                total, wins, avg = con.execute(
                    "SELECT COUNT(*), "
                    "SUM(CASE WHEN net_return_pct>0 THEN 1 ELSE 0 END), "
                    "AVG(net_return_pct) FROM trade_lab_day7 "
                    "WHERE symbol " + operator + " (" + marks + ")",
                    selected
                ).fetchone()

                metrics[label] = {
                    "trades": total,
                    "win_rate_pct":
                        round(100 * (wins or 0) / total, 2)
                        if total else None,
                    "avg_net_return_pct":
                        round(avg, 4) if avg is not None else None
                }

        if 'market_snapshots' in tables:
            metrics['market_snapshots'] = scalar('SELECT COUNT(*) FROM market_snapshots')
        else:
            metrics['market_snapshots'] = 0

    except sqlite3.Error as exc:
        check('Truy vấn kiểm thử tích hợp', False, str(exc))
    finally:
        con.close()

    # Optional repeat of D5/6/7 audits; they read the data and re-run unit-level checks.
    if full:
        for mod in ['tools.audit.audit_day5', 'tools.audit.audit_day6', 'tools.audit.audit_day7']:
            try:
                p = subprocess.run([sys.executable, '-m', mod], cwd=ROOT,
                                   capture_output=True, text=True, timeout=240)
                ok = p.returncode == 0 and 'KET LUAN: PASS' in p.stdout
                check('Audit chi tiết ' + mod, ok, (p.stdout+p.stderr)[-1200:])
            except (OSError, subprocess.TimeoutExpired) as exc:
                check('Audit chi tiết ' + mod, False, str(exc))

    if 'latest_bar' in metrics and metrics['latest_bar']:
        warnings.append('Dữ liệu 1D là bản lưu đến ' + metrics['latest_bar'] + '; không phải realtime.')
    warnings += [
        'D3/S8 còn cần xác minh thủ công độ chính xác mẫu hình, pivot và neckline.',
        'Giá SSI chưa xác minh trạng thái điều chỉnh cổ tức/chia tách.',
        'D7 là mô phỏng độc lập theo sự kiện, không phải kết quả một danh mục thực tế.',
        'Lệnh DOWN là short giả định; chưa phản ánh khả năng giao dịch trên thị trường cơ sở.',
        'Phí/slippage/thuế/vốn/ràng buộc lệnh chồng lấn chưa được mô hình hóa đầy đủ.'
    ]
    return {'status': 'PASS' if not errors else 'FAIL',
            'generated_at_utc': datetime.now(timezone.utc).isoformat(),
            'database': str(DB), 'full_audit': full,
            'metrics': metrics, 'checks': checks, 'errors': errors, 'warnings': warnings}


def save(result):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / 'day8_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# SMARTSIGNAL - DAY 8 INTEGRATION AUDIT', '',
             f"**Kết luận kỹ thuật:** {result['status']}",
             f"**Thời điểm kiểm thử (UTC):** {result.get('generated_at_utc','N/A')}", '',
             '## Chỉ tiêu', '']
    lines.extend(f'- **{k}:** {json.dumps(v,ensure_ascii=False)}' for k,v in result['metrics'].items())
    lines.extend(['', '## Kiểm thử', '', '| Kiểm tra | Kết quả |', '|---|---|'])
    lines.extend(f"| {x['check']} | {'PASS' if x['pass'] else 'FAIL'} |" for x in result['checks'])
    lines.extend(['', '## Lỗi', ''] + (['- Không phát hiện'] if not result['errors'] else ['- '+e for e in result['errors']]))
    lines.extend(['', '## Hạn chế và lưu ý', ''] + ['- '+w for w in result['warnings']])
    lines.extend(['', 'Kiểm thử PASS xác nhận các điều kiện được kiểm tra, không xác nhận chất lượng dự báo/hiệu quả đầu tư.'])
    (REPORT_DIR / 'day8_audit.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description='SmartSignal D8 read-only integration audit')
    parser.add_argument('--full', action='store_true', help='Run detailed D5, D6, D7 audits too')
    args = parser.parse_args()
    result = audit(full=args.full, strict_active=True)
    save(result)
    print('\nSMARTSIGNAL - DAY 8 AUDIT')
    print('Database:', result.get('database', DB))
    for k in ('latest_bar','symbols','daily_bars','daily_indicators','pattern_events',
              'academy_evaluations','signal_scores_day6','trade_lab_day7'):
        if k in result['metrics']:
            print(f'{k}: {result["metrics"][k]}')
    print('Checks:', len(result['checks']), '| Failed:', len(result['errors']))
    for e in result['errors'][:15]:
        print('ERROR:', e)
    print('Reports:', REPORT_DIR / 'day8_audit.json', 'and day8_audit.md')
    print('KET LUAN:', result['status'])
    if result['status'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
