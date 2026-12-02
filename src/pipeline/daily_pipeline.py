"""SmartSignal: SSI D1 -> D2 -> D3 -> D4 -> D5 -> D6 -> D7 -> D8.

Run from project root:
  python -m src.pipeline.daily_pipeline --status
  python -m src.pipeline.daily_pipeline --apply
  python -m src.pipeline.daily_pipeline --rebuild

Does not change existing analysis algorithms or DB schema. Preflight all modules
before writes, keep a SQLite backup, fail fast and mark downstream results stale.
"""
from __future__ import annotations
import argparse
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROOT = PROJECT_ROOT / 'src'
DB = ROOT / 'data' / 'smartsignal.db'
REPORT = ROOT / 'data' / 'reports'
STATE = REPORT / 'daily_pipeline_state.json'
LOCK = ROOT / 'data' / '.daily_pipeline.lock'
TZ = ZoneInfo('Asia/Ho_Chi_Minh')
# Each entry is a required existing script/module in the student's project.
MODULE_MAP = {'ssi_daily_sync': 'src.pipeline.ssi_daily_sync', 'indicators_day2': 'src.engine.indicators_day2', 'patterns_day3': 'src.patterns.patterns_day3', 'academy_day4_fixed': 'src.apps.academy_day4_fixed', 'radar_day5': 'src.apps.radar_day5', 'scores_day6': 'src.engine.scores_day6', 'trade_lab_day7': 'src.apps.trade_lab_day7', 'audit_day8': 'tools.audit.audit_day8'}

STAGES = [
    ('D2 - Indicators', ('day2_indicators', 'indicators_day2'), []),
    ('D3 - Patterns S7/S8', ('patterns_day3',), ['--apply']),
    ('D4 - Pattern Academy', ('academy_day4_fixed', 'academy_day4'), []),
    ('D5 - Radar', ('radar_day5',), []),
    ('D6 - Signal Scores', ('scores_day6',), []),
    ('D7 - Trade Lab', ('trade_lab_day7',), []),
    ('D8 - Audit', ('audit_day8',), ['--full']),
]




# Shared SmartSignal universe - 300 stocks
ACTIVE_UNIVERSE = ('FPT',
 'VPB',
 'SSI',
 'HPG',
 'TCB',
 'VCB',
 'STB',
 'MBB',
 'NVL',
 'PNJ',
 'MWG',
 'GEX',
 'ACB',
 'VCI',
 'VND',
 'VNM',
 'DXG',
 'KDH',
 'VRE',
 'PVD',
 'DCM',
 'HCM',
 'GMD',
 'FRT',
 'DPM',
 'PDR',
 'DIG',
 'NLG',
 'HAH',
 'DGC',
 'VIC',
 'VHM',
 'SHB',
 'MSN',
 'HDB',
 'BSR',
 'CTG',
 'PVT',
 'TPB',
 'PLX',
 'VJC',
 'VSC',
 'SHS',
 'BID',
 'PVS',
 'GAS',
 'POW',
 'VIB',
 'DGW',
 'GVR',
 'BVH',
 'NKG',
 'HSG',
 'REE',
 'ACV',
 'SAB',
 'FTS',
 'PVI',
 'VIX',
 'MSB',
 'CII',
 'MSR',
 'VPI',
 'GEE',
 'LPB',
 'TCH',
 'TCX',
 'CEO',
 'VPL',
 'MCH',
 'EIB',
 'BAF',
 'SSB',
 'MBS',
 'ORS',
 'VCG',
 'DCL',
 'IDC',
 'CTS',
 'CTD',
 'KBC',
 'PET',
 'HAG',
 'NAB',
 'DBC',
 'OIL',
 'HHV',
 'SBT',
 'VTP',
 'PVP',
 'HUT',
 'VGC',
 'HDC',
 'HHP',
 'BCM',
 'OCB',
 'HDG',
 'BVS',
 'VTZ',
 'NVB',
 'DRI',
 'KOS',
 'VEA',
 'DHC',
 'ANV',
 'VGI',
 'DPG',
 'PHP',
 'VHC',
 'AAS',
 'EVF',
 'KHG',
 'NAF',
 'PHR',
 'CTR',
 'MZG',
 'DPR',
 'PAN',
 'ABB',
 'TNG',
 'BSI',
 'VVS',
 'TCM',
 'HHS',
 'TLG',
 'DXS',
 'SZC',
 'BVB',
 'AAA',
 'QNS',
 'VOS',
 'DSE',
 'MST',
 'CSV',
 'KSB',
 'NTP',
 'BMP',
 'DDV',
 'IJC',
 'KSF',
 'BFC',
 'PVC',
 'TDP',
 'TIG',
 'FCN',
 'HNG',
 'NTL',
 'KSV',
 'TVN',
 'HII',
 'VFS',
 'ELC',
 'TAL',
 'CDC',
 'VDS',
 'YEG',
 'VGS',
 'LCG',
 'VGT',
 'SCS',
 'DXP',
 'CTF',
 'HSL',
 'CTI',
 'VTO',
 'SIP',
 'CMG',
 'VAB',
 'KDC',
 'SCR',
 'TOS',
 'HQC',
 'MSH',
 'LAS',
 'SHI',
 'TCO',
 'PTB',
 'HID',
 'KLB',
 'NRC',
 'SBG',
 'ASP',
 'HPX',
 'APS',
 'APH',
 'PPT',
 'PAC',
 'HTN',
 'BWE',
 'AGR',
 'PSD',
 'HVH',
 'HDA',
 'AGG',
 'TVS',
 'EVG',
 'DRC',
 'PVB',
 'PCH',
 'SCG',
 'IDI',
 'CAR',
 'CRC',
 'NNC',
 'GEG',
 'TTA',
 'LDG',
 'TLD',
 'GIL',
 'QCG',
 'CRE',
 'AFX',
 'DTD',
 'LHG',
 'MIG',
 'EVS',
 'TMB',
 'ASM',
 'NCT',
 'FIT',
 'SJS',
 'DHA',
 'DST',
 'TTF',
 'TNH',
 'IDJ',
 'CSM',
 'NTC',
 'DBD',
 'TNI',
 'VRC',
 'PGC',
 'BMI',
 'NHA',
 'MCP',
 'SMC',
 'DVP',
 'SJD',
 'DLG',
 'FMC',
 'PPC',
 'ACC',
 'GSP',
 'SGN',
 'TCI',
 'PIT',
 'RYG',
 'DSH',
 'DHG',
 'SZL',
 'OGC',
 'APG',
 'VBB',
 'SAM',
 'HIO',
 'CIG',
 'MCM',
 'GDA',
 'TEG',
 'VIP',
 'FIR',
 'VSH',
 'SGR',
 'AST',
 'TDC',
 'TCL',
 'LIX',
 'PLP',
 'ITC',
 'ABS',
 'BIC',
 'PDN',
 'TLH',
 'LSS',
 'BCE',
 'THG',
 'NBB',
 'JVC',
 'TIP',
 'DAH',
 'PGV',
 'BKG',
 'ANT',
 'MDG',
 'TNT',
 'LBM',
 'VPG',
 'HTG',
 'HMC',
 'PDV',
 'TDM',
 'ADS',
 'SKG',
 'HCD',
 'TSA',
 'RAL',
 'HAP',
 'NHH',
 'HTI',
 'TSC')

def time_now():
    return datetime.now(TZ).isoformat(timespec='seconds')


def snapshot():
    if not DB.exists():
        raise RuntimeError(f'Khong tim thay database: {DB}')
    with closing(sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro', uri=True)) as con:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'daily_bars' not in tables:
            raise RuntimeError('daily_bars khong ton tai')
        n, maxdate, symbols = con.execute('SELECT COUNT(*),MAX(trading_date),COUNT(DISTINCT symbol) FROM daily_bars').fetchone()
        indicators = None
        if 'daily_indicators' in tables:
            indicators = con.execute('SELECT MAX(trading_date) FROM daily_indicators').fetchone()[0]
        return {'bars': n, 'latest_bar': maxdate, 'symbols': symbols, 'latest_indicator': indicators,
                'tables': tables}


def load_state():
    if not STATE.exists():
        return {}
    try:
        return json.loads(STATE.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        return {}


def save_state(status, **kwargs):
    REPORT.mkdir(parents=True, exist_ok=True)
    data = {'status': status, 'updated_at': time_now(), **kwargs}
    temp = STATE.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    os.replace(temp, STATE)
    return data


def pick_stage(stage):
    label, options, args = stage
    for name in options:
        module = MODULE_MAP.get(name)
        if module:
            path = PROJECT_ROOT / (module.replace('.', '/') + '.py')
            if path.is_file():
                return label, name, args
    raise RuntimeError(f'Missing module: {label}: {options}')


def preflight():
    selected = [pick_stage(s) for s in STAGES]
    src = ROOT / 'pipeline' / 'ssi_daily_sync.py'
    if not src.is_file():
        raise RuntimeError('Thieu scripts/ssi_daily_sync.py')
    # --apply is specific to the verified full-32 D3. Refuse unknown D3 to
    # avoid silently recalculating fewer/mismatched patterns.
    d3 = ROOT / 'patterns' / 'patterns_day3.py'
    txt = d3.read_text(encoding='utf-8', errors='replace')
    if 'slide_s7_s8_32_rules_2026_11' not in txt or "'--apply'" not in txt:
        raise RuntimeError('D3 chua phai bo 32 mau S7/S8 co --apply; can xac minh truoc khi tu dong ghi de')
    return selected


def backup_database():
    stamp = datetime.now(TZ).strftime('%Y%m%d_%H%M%S')
    path = DB.with_name('smartsignal_before_analysis_' + stamp + '.db')
    with closing(sqlite3.connect(DB, timeout=30)) as src, closing(sqlite3.connect(path)) as dst:
        src.backup(dst)
    with closing(sqlite3.connect(path)) as con:
        result = con.execute('PRAGMA integrity_check').fetchone()[0]
        if result != 'ok':
            raise RuntimeError('Sao luu SQLite hong: ' + str(result))
    return path


def run_module(name, args=()):
    cmd = [sys.executable, '-m', MODULE_MAP[name], *args]
    print('\n$ ' + ' '.join(cmd), flush=True)
    env = os.environ.copy()
    paths = [str(PROJECT_ROOT), str(ROOT)]
    if env.get('PYTHONPATH'):
        paths.append(env['PYTHONPATH'])
    env['PYTHONPATH'] = os.pathsep.join(paths)
    out = subprocess.run(
        cmd,
        cwd=str(PROJECT_ROOT),
        env=env,
        check=False
    )
    if out.returncode:
        raise RuntimeError(f'{name} loi (exit={out.returncode}). Dung pipeline, khong dung ket qua cu.')


def get_lock():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f'Pipeline khac dang chay hoac lock cu: {LOCK}. Chi xoa lock sau khi chac chan khong con tien trinh.')
    os.write(fd, f'{os.getpid()} {time_now()}'.encode('utf-8'))
    os.close(fd)


def stale(current, state):
    return (current['latest_indicator'] != current['latest_bar']
            or state.get('status') != 'PASS'
            or state.get('bar_date') != current['latest_bar']
            or state.get('bar_count') != current['bars'])


def execute(mode):
    original = snapshot()
    state = load_state()
    print('SMARTSIGNAL - DAILY ANALYSIS PIPELINE')
    print('Data bar:', original['latest_bar'], '| Indicators:', original['latest_indicator'],
          '| Bars:', original['bars'], '| Symbols:', original['symbols'], flush=True)
    if mode == 'status':
        print('Last pipeline:', state.get('status', 'CHUA CHAY'), '| Bar:', state.get('bar_date'))
        print('Needs rebuild:', 'YES' if stale(original, state) else 'NO')
        print('DATABASE: UNCHANGED')
        return
    # Fail preflight before syncing/bar writes.
    selected = preflight()
    get_lock()
    phase = 'PREFLIGHT'
    backup = None
    try:
        # Take backup before any modifications (including SSI append).
        backup = backup_database()
        save_state('RUNNING', bar_date=original['latest_bar'], bar_count=original['bars'],
                   phase='START', backup=str(backup))
        if mode == 'apply':
            phase = 'SSI D1'
            run_module('ssi_daily_sync', ['--apply'])
        after = snapshot()
        if after['symbols'] != original['symbols']:
            raise RuntimeError('So ma thay doi bat thuong sau SSI')
        if after['bars'] < original['bars']:
            raise RuntimeError('daily_bars bi giam so dong')
        # State RUNNING should not force rebuild when nothing changed if last PASS;
        # use the preserved state from before this run.
        need = (mode == 'rebuild' or after['bars'] != original['bars'] or stale(after, state))
        if not need:
            save_state('PASS', bar_date=after['latest_bar'], bar_count=after['bars'],
                       detail='Khong co nen moi; D2-D8 van khop', backup=str(backup))
            print('NO NEW DATA: D2-D8 already current; no rebuild needed')
            return
        for label, name, args in selected:
            phase = label
            save_state('RUNNING', bar_date=after['latest_bar'], bar_count=after['bars'],
                       phase=phase, backup=str(backup))
            print('\n### ' + phase, flush=True)
            run_module(name, args)
            if name in ('day2_indicators','indicators_day2'):
                check = snapshot()
                if check['latest_indicator'] != after['latest_bar']:
                    raise RuntimeError('D2 chua cap nhat du ngay nen moi nhat')
        finished = snapshot()
        if finished['latest_bar'] != after['latest_bar'] or finished['bars'] != after['bars']:
            raise RuntimeError('D1 thay doi khi tinh lai; can kiem tra cac tien trinh ghi song song')
        save_state('PASS', bar_date=finished['latest_bar'], bar_count=finished['bars'],
                   detail='D2-D8 da chay thanh cong', backup=str(backup))
        print('\nKET LUAN: PASS | D1-D8 up to', finished['latest_bar'], flush=True)
    except Exception as ex:
        current = snapshot()
        save_state('FAILED', bar_date=current['latest_bar'], bar_count=current['bars'],
                   phase=phase, error=str(ex), backup=str(backup) if backup else None)
        print('\nKET LUAN: FAILED | Stage:', phase, '| Error:', ex, file=sys.stderr, flush=True)
        print('BACKUP:', backup, '| KHONG tu dong restore khi app co the dang mo.', file=sys.stderr)
        raise
    finally:
        try:
            LOCK.unlink()
        except FileNotFoundError:
            pass


def main():
    p = argparse.ArgumentParser(description='D1 SSI + D2-D8 safe pipeline')
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--status', action='store_true', help='Read only')
    g.add_argument('--apply', action='store_true', help='Sync SSI and rebuild if needed')
    g.add_argument('--rebuild', action='store_true', help='Rebuild D2-D8 from existing SQLite bars; no SSI call')
    args = p.parse_args()
    mode = 'status' if args.status else ('apply' if args.apply else 'rebuild')
    try:
        execute(mode)
    except Exception as ex:
        print('PIPELINE ERROR:', ex, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
