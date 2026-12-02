from pathlib import Path
from collections import defaultdict
from datetime import date, datetime
from statistics import median
import csv
import math
import sqlite3

# Chạy file từ thư mục scripts/ của SmartSignal_Setup
ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
OUT = ROOT / 'data' / 'reports'
OUT.mkdir(parents=True, exist_ok=True)

if not DB.is_file():
    raise FileNotFoundError(f'Không tìm thấy SQLite: {DB}')

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
names = {r['name'] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
if 'daily_bars' not in names:
    raise RuntimeError('Chưa có bảng daily_bars. Hãy chạy finalize_day1.py trước.')

required = {'symbol', 'trading_date', 'open', 'high', 'low', 'close', 'volume', 'value'}
actual = {r['name'] for r in con.execute('PRAGMA table_info(daily_bars)')}
if not required.issubset(actual):
    raise RuntimeError(f'Thiếu cột: {sorted(required - actual)}')

bars = con.execute('SELECT symbol,trading_date,open,high,low,close,volume,value FROM daily_bars ORDER BY symbol,trading_date').fetchall()
con.close()

flags = []
coverage = defaultdict(list)
units = defaultdict(list)
seen = set()

def flag(symbol, day, kind, detail):
    flags.append({'symbol': symbol, 'trading_date': day, 'flag': kind, 'detail': detail})

for r in bars:
    s, d = r['symbol'], r['trading_date']
    key = (s, d)
    coverage[s].append(d)
    if key in seen:
        flag(s, d, 'DUPLICATE', 'Trùng mã/ngày')
    seen.add(key)

    try:
        if date.fromisoformat(d).isoformat() != d:
            raise ValueError('Không chuẩn ISO')
    except (ValueError, TypeError):
        flag(s, d, 'INVALID_DATE', 'Ngày không phải YYYY-MM-DD')

    fields = ('open', 'high', 'low', 'close', 'volume', 'value')
    if any(r[k] is None or not isinstance(r[k], (int, float)) or not math.isfinite(float(r[k])) for k in fields):
        flag(s, d, 'MISSING_OR_NONNUMERIC', 'Giá/volume/value thiếu hoặc không phải số hữu hạn')
        continue

    o, h, l, c = [float(r[k]) for k in ('open', 'high', 'low', 'close')]
    v, val = float(r['volume']), float(r['value'])
    if min(o, h, l, c) <= 0 or l > min(o, c) or h < max(o, c) or h < l:
        flag(s, d, 'INVALID_OHLC', 'Giá không thỏa mãn Low <= Open,Close <= High')
    if v < 0 or val < 0 or not v.is_integer():
        flag(s, d, 'INVALID_VOLUME_VALUE', 'Volume âm/lẻ hoặc value âm')
    if v > 0 and val > 0:
        avg = val / v
        units[s].append(avg / c if c > 0 else float('nan'))
        # Có thể cảnh báo sai khác khi giá lịch sử đã điều chỉnh nhưng value/volume chưa điều chỉnh.
        if not (l * 0.95 <= avg <= h * 1.05):
            flag(s, d, 'TURNOVER_PRICE_MISMATCH', f'Giá trị/khối lượng={avg:.3f} nằm ngoài khoảng OHLC ±5%; cần đối chiếu điều chỉnh giá')

with (OUT / 'ohlcv_quality_flags.csv').open('w', newline='', encoding='utf-8-sig') as f:
    writer = csv.DictWriter(f, fieldnames=['symbol', 'trading_date', 'flag', 'detail'])
    writer.writeheader()
    writer.writerows(flags)

with (OUT / 'ohlcv_normalization_coverage.csv').open('w', newline='', encoding='utf-8-sig') as f:
    writer = csv.writer(f)
    writer.writerow(['symbol', 'sessions', 'first_date', 'last_date', 'median_value_div_volume_div_close'])
    for s, ds in sorted(coverage.items()):
        ratio = median(units[s]) if units[s] else ''
        writer.writerow([s, len(ds), min(ds), max(ds), ratio])

report = [
    'SMARTSIGNAL - OHLCV 1D NORMALIZATION AUDIT',
    f'Generated UTC: {datetime.now().astimezone().isoformat()}',
    f'Rows: {len(bars)}',
    f'Symbols: {len(coverage)}',
    f'Quality flags: {len(flags)}',
    'Date: YYYY-MM-DD in SQLite',
    'OHLC: numeric, preserved exactly as stored (no rounding/re-scaling)',
    'Volume: integer shares expected; Value: VND expected but must be confirmed with SSI',
    'Price unit: VND/share PLAUSIBLE, NOT independently verified',
    'Price adjustment: UNVERIFIED, NO corporate-action adjustment performed',
    'Turnover mismatch is a REVIEW flag, not automatically bad data',
    'Next: confirm data adjustment and compare against SSI corporate actions/adjusted close series',
    f'Output folder: {OUT}'
]
(OUT / 'ohlcv_normalization_audit.txt').write_text('\n'.join(report), encoding='utf-8')
print('\n'.join(report))
print('\nFirst warnings (if any):')
for item in flags[:10]:
    print(item)
