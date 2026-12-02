"""SSI FastConnect V3 -> SmartSignal daily_bars; conservative append-only sync.

Usage: python -m scripts.ssi_daily_sync --check
       python -m scripts.ssi_daily_sync --apply
       python -m scripts.ssi_daily_sync --auth-check  # only verify token, no database writes
Keys: environment SSI_API_KEY and SSI_API_SECRET. Never hard-code credentials.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import shutil
import sqlite3
from contextlib import closing
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, time as daytime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
TZ = ZoneInfo('Asia/Ho_Chi_Minh')
BASE = 'https://api.ssi.com.vn/api/v3'
# Conservative cutoff, NOT a guaranteed SSI publishing time.
SAFE_AFTER = daytime(16, 0)
PAGE_SIZE = 100
MAX_PAGES = 20

class SyncError(RuntimeError):
    pass


def now_local():
    return datetime.now(TZ)


def latest_allowed_day(now=None):
    """Avoid today's incomplete 1d bar, including after exchange close but before buffer."""
    now = now or now_local()
    d = now.date() if now.weekday() < 5 and now.time() >= SAFE_AFTER else now.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _request_json(url, *, token=None, payload=None, timeout=20):
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    headers = {'Accept': 'application/json', 'Content-Type': 'application/json', 'User-Agent': 'SmartSignal-DailyOHLC/1.0'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, headers=headers, data=data, method='POST' if payload is not None else 'GET')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return json.loads(res.read().decode('utf-8'))
        except urllib.error.HTTPError as ex:
            if ex.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(attempt + 1)
                continue
            if ex.code == 401 and url.endswith('/auth/token'):
                raise SyncError(
                    'SSI AUTH HTTP 401: SSI từ chối API Key/Secret. '
                    'Đã gửi JSON apiKey/apiSecret đúng định dạng V3. '
                    'Kiểm tra cặp khóa tương ứng, trạng thái kích hoạt và môi trường UAT/Production. '
                    'Không cần OTP khi chỉ đọc dữ liệu.'
                ) from None
            # Read only structured error fields; never print request credentials or token.
            detail = ''
            try:
                err = json.loads(ex.read().decode('utf-8', errors='replace'))
                if isinstance(err, dict):
                    err_code = err.get('code', '')
                    err_msg = err.get('msg') or err.get('message') or ''
                    # Limit server-controlled text, and do not display opaque error bodies.
                    if isinstance(err_code, (str, int)) and isinstance(err_msg, str):
                        detail = f' | SSI code: {str(err_code)[:20]} | {err_msg[:200]}'
            except (ValueError, OSError):
                pass
            raise SyncError(f'SSI HTTP {ex.code}: {ex.reason}{detail}') from None
        except (urllib.error.URLError, TimeoutError) as ex:
            if attempt < 2:
                time.sleep(attempt + 1)
                continue
            raise SyncError(f'Không kết nối được SSI: {ex}') from None
        except (json.JSONDecodeError, UnicodeError):
            raise SyncError('SSI trả về dữ liệu không phải JSON hợp lệ') from None
    raise SyncError('Không kết nối được SSI')


def authenticate():
    from dotenv import load_dotenv

    for env_path in [
        ROOT / ".env",
        ROOT.parent / ".env"
    ]:
        if env_path.is_file():
            load_dotenv(env_path, override=False)

    key = os.getenv('SSI_API_KEY', '').strip()
    secret = os.getenv('SSI_API_SECRET', '').strip()
    if not key or not secret:
        raise SyncError('Thiếu SSI_API_KEY / SSI_API_SECRET. Cấu hình trong biến môi trường, không dán vào file code.')
    payload = _request_json(BASE + '/auth/token', payload={'apiKey': key, 'apiSecret': secret})
    token = payload.get('accessToken') or (payload.get('data') or {}).get('accessToken')
    if not token:
        raise SyncError('SSI chưa cấp access token. Kiểm tra key, quyền dữ liệu và môi trường API.')
    return token


def date_iso(s):
    if isinstance(s, (int, float)):
        # ISO epoch from some providers; daily SSI docs specify string.
        raise SyncError(f'Ngày giao dịch không đúng định dạng SSI: {s}')
    t = str(s).strip().split('T')[0].split(' ')[0]
    for fmt in ('%Y/%m/%d', '%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            continue
    raise SyncError(f'Ngày giao dịch không hợp lệ: {s!r}')


def parse_bar(x, symbol):
    def get(name):
        return x.get(name, x.get(name.capitalize(), x.get(name.upper())))
    if str(get('symbol')).upper() != symbol:
        raise SyncError(f'SSI trả mã không khớp: yêu cầu {symbol}, nhận {get("symbol")}')
    dt = date_iso(get('tradingDate'))
    vals = {}
    for name in ('open','high','low','close','volume','value'):
        raw = get(name)
        try:
            v = float(raw)
        except (ValueError, TypeError):
            raise SyncError(f'{symbol} {dt}: thiếu {name}') from None
        if not math.isfinite(v):
            raise SyncError(f'{symbol} {dt}: {name} không hữu hạn')
        vals[name] = v
    o, h, l, c = (vals[k] for k in ('open','high','low','close'))
    if min(o,h,l,c) <= 0 or l > min(o,c) or h < max(o,c):
        raise SyncError(f'{symbol} {dt}: OHLC không hợp lệ')
    if vals['volume'] < 0 or vals['value'] < 0 or not vals['volume'].is_integer():
        raise SyncError(f'{symbol} {dt}: volume/value không hợp lệ')
    vals['volume'] = int(vals['volume'])
    return {'symbol':symbol, 'trading_date':dt, **vals}


def fetch_daily(token, symbol, start_day, end_day):
    """V3 newest-first; page until exhausted. Reject incomplete pagination."""
    items = {}
    for page in range(1, MAX_PAGES+1):
        # SSI official SDKs append times even for 1d candles: the live server
        # can reject bare YYYY/MM/DD with 400213 (Invalid Date/Timestamp Format).
        params = {'symbol': symbol,
                  'from': start_day.strftime('%Y/%m/%d') + ' 00:00:00',
                  'to': end_day.strftime('%Y/%m/%d') + ' 23:59:59',
                  'timeFrame': '1d', 'pageIndex': page, 'pageSize': PAGE_SIZE}
        url = BASE + '/data/ohlc?' + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        resp = _request_json(url, token=token)
        if isinstance(resp, list):
            raw = resp
        elif isinstance(resp, dict):
            raw = resp.get('data')
        else:
            raw = None
        if not isinstance(raw, list):
            raise SyncError(f'{symbol}: SSI OHLC trả định dạng không mong đợi')
        for x in raw:
            if not isinstance(x, dict):
                raise SyncError(f'{symbol}: dữ liệu nến không phải object')
            row = parse_bar(x, symbol)
            if start_day.isoformat() <= row['trading_date'] <= end_day.isoformat():
                if row['trading_date'] in items and row != items[row['trading_date']]:
                    raise SyncError(f'{symbol}: SSI trả hai nến khác nhau cùng ngày {row["trading_date"]}')
                items[row['trading_date']] = row
        if len(raw) < PAGE_SIZE:
            return [items[k] for k in sorted(items)]
    raise SyncError(f'{symbol}: chạm giới hạn phân trang, không được ghi dữ liệu chưa tải đủ')


def _db_info(db):
    with closing(sqlite3.connect(db)) as con:
        columns = {r[1] for r in con.execute('PRAGMA table_info(daily_bars)')}
        if not {'symbol','trading_date','open','high','low','close','volume','value'} <= columns:
            raise SyncError('daily_bars thiếu cột bắt buộc')
        from src.pipeline.daily_pipeline import ACTIVE_UNIVERSE

        selected = tuple(ACTIVE_UNIVERSE)

        if len(selected) != 300 or len(set(selected)) != 300:
            raise SyncError("Invalid active universe")

        marks = ",".join("?" for _ in selected)

        rows = con.execute(
            "SELECT symbol, MAX(trading_date) "
            "FROM daily_bars WHERE symbol IN (" + marks + ") "
            "GROUP BY symbol",
            selected
        ).fetchall()

        missing = set(selected) - {r[0] for r in rows}

        if missing:
            raise SyncError(
                "Missing active stocks: " + ", ".join(sorted(missing))
            )
        if not rows:
            raise SyncError('daily_bars trống; cần hoàn tất D1 trước')
    return {str(s):date.fromisoformat(d) for s,d in rows}


def _same_price_scale(old, rows):
    """Compare same-day overlap prices; catches VND vs 1,000 VND and adjusted series."""
    comparable = [float(x['close']) / float(old[x['trading_date']])
                  for x in rows if x['trading_date'] in old and float(old[x['trading_date']]) > 0]
    if not comparable:
        return None
    ratios = sorted(comparable)
    middle = ratios[len(ratios)//2]
    if not (0.8 <= middle <= 1.2):
        raise SyncError(f'Phát hiện lệch thang giá hoặc giá điều chỉnh (SSI/SQLite ≈ {middle:.3f}); bỏ qua để đối chiếu thủ công')
    if any(not (0.8 <= r <= 1.2) for r in comparable):
        raise SyncError('Có nến chồng lấn lệch giá >20%; cần đối chiếu điều chỉnh giá / chia tách')
    return middle


def _init_meta(con):
    con.execute('''CREATE TABLE IF NOT EXISTS ssi_sync_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, checked_at TEXT NOT NULL,
        mode TEXT NOT NULL, last_bar TEXT, target_date TEXT,
        inserted INTEGER NOT NULL, status TEXT NOT NULL, details TEXT NOT NULL
    )''')


def recent_auto_attempt(db=DB, minutes=30):
    if not Path(db).exists():
        return False
    with closing(sqlite3.connect(db)) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ssi_sync_runs'").fetchone():
            return False
        r = con.execute("SELECT checked_at FROM ssi_sync_runs WHERE mode='AUTO' ORDER BY id DESC LIMIT 1").fetchone()
    if not r: return False
    try:
        return now_local() - datetime.fromisoformat(r[0]) < timedelta(minutes=minutes)
    except (TypeError, ValueError):
        return False


def synchronize(db=DB, *, apply=False, auto=False, lookback_days=7, now=None, fetcher=None, token_provider=None):
    """Fetch for active universe, validate, append-only; no existing bars touched.

    Production fetcher is SSI V3 REST. Tests may inject a fixture fetcher.
    All files and tables D2-D8 remain untouched; their outputs become stale after inserts.
    """
    db = Path(db)
    if not db.is_file():
        raise SyncError(f'Không có database: {db}')
    last_dates = _db_info(db)
    clock = now or now_local()
    cutoff = latest_allowed_day(clock)
    token = (token_provider or authenticate)()
    read = fetcher or fetch_daily
    collected, errors, notes = [], {}, {}
    for symbol, last in sorted(last_dates.items()):
        if last >= cutoff:
            notes[symbol] = 'Đã có nến mới nhất được phép'
            continue
        start = max(last - timedelta(days=lookback_days), cutoff - timedelta(days=365))
        try:
            rows = read(token, symbol, start, cutoff)
            if not rows:
                raise SyncError('SSI chưa trả nến trong khoảng yêu cầu')
            with closing(sqlite3.connect(db)) as con:
                old = dict(con.execute('SELECT trading_date,close FROM daily_bars WHERE symbol=? AND trading_date>=?', (symbol, start.isoformat())).fetchall())
            _same_price_scale(old, rows)
            if not any(r['trading_date'] in old for r in rows):
                raise SyncError('Không có nến chồng lấn để xác minh đơn vị giá; không tự ghi')
            fresh = [r for r in rows if r['trading_date'] > last.isoformat() and r['trading_date'] <= cutoff.isoformat()]
            collected.extend(fresh)
            notes[symbol] = f'{len(fresh)} nến mới'
        except Exception as ex:
            errors[symbol] = str(ex)
    # A failed symbol is not silently ignored. Atomic decision for 300-symbol batch.
    result = {'checked_at':clock.isoformat(), 'target_date':cutoff.isoformat(),
              'symbols':len(last_dates), 'fetched_new':len(collected),
              'inserted':0, 'errors':errors, 'by_symbol':notes,
              'status':'ERROR' if errors else ('READY' if collected else 'NO_NEW_DATA'),
              'mode':'AUTO' if auto else ('APPLY' if apply else 'CHECK')}
    if apply and collected and not errors:
        # Back up before first write (including meta).
        backup = db.with_name(db.stem + '_before_ssi_sync_' + clock.strftime('%Y%m%d_%H%M%S') + '.db')
        with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(backup)) as dst:
            src.backup(dst)
        result['backup'] = str(backup)
        # Check for duplicate key BEFORE insert; avoid changing existing OHLCV.
        with closing(sqlite3.connect(db)) as con:
            existing = set(con.execute('SELECT symbol,trading_date FROM daily_bars WHERE trading_date>=?',
                                       (min(r['trading_date'] for r in collected),)).fetchall())
            pending = [r for r in collected if (r['symbol'],r['trading_date']) not in existing]
            with con:
                con.executemany('INSERT INTO daily_bars(symbol,trading_date,open,high,low,close,volume,value) VALUES (?,?,?,?,?,?,?,?)',
                                [(r['symbol'],r['trading_date'],r['open'],r['high'],r['low'],r['close'],r['volume'],r['value']) for r in pending])
                result['inserted'] = len(pending)
        result['status'] = 'APPLIED'
    elif apply and errors:
        result['status'] = 'BLOCKED'
    # Log attempt; not modifying daily_bars if not --apply.
    if apply or auto:
        with closing(sqlite3.connect(db)) as con:
            with con:
                _init_meta(con)
                con.execute('INSERT INTO ssi_sync_runs(checked_at,mode,last_bar,target_date,inserted,status,details) VALUES(?,?,?,?,?,?,?)',
                            (result['checked_at'],result['mode'],max(d.isoformat() for d in last_dates.values()),
                             result['target_date'],result['inserted'],result['status'],json.dumps(result,ensure_ascii=False)))
    return result


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--auth-check',action='store_true',help='Chỉ kiểm tra token SSI; không ghi DB')
    g.add_argument('--check',action='store_true',help='Xem trước, không ghi DB')
    g.add_argument('--probe',action='store_true',help='Thử OHLC một mã SSI, không ghi DB')
    g.add_argument('--apply',action='store_true',help='Sao lưu rồi bổ sung nến')
    args = p.parse_args()
    try:
        if args.auth_check:
            authenticate()
            print('SSI AUTH: PASS (đã nhận token, không in token)')
            print('DATABASE: UNCHANGED')
            return
        if args.probe:
            last_dates = _db_info(DB)
            symbol = 'SSI' if 'SSI' in last_dates else sorted(last_dates)[0]
            start_day = last_dates[symbol] - timedelta(days=7)
            end_day = latest_allowed_day()
            token = authenticate()
            bars = fetch_daily(token, symbol, start_day, end_day)
            print(f'SSI OHLC PROBE: {symbol} | {start_day} -> {end_day}')
            print(f'RECORDS: {len(bars)} | LATEST: {bars[-1]["trading_date"] if bars else "none"}')
            print('DATABASE: UNCHANGED')
            return
        result = synchronize(apply=args.apply)
        print('SMARTSIGNAL - SSI DAILY SYNC')
        print(json.dumps(result,indent=2,ensure_ascii=False))
        if result['errors']:
            raise SystemExit(1)
        if result['inserted']:
            print('CẢNH BÁO: D2-D8 cũ; cần tính lại chỉ báo, mẫu hình, Academy, Radar, D6, D7.')
    except SyncError as e:
        print('SSI SYNC ERROR:', str(e))
        raise SystemExit(1)

if __name__=='__main__':
    main()
