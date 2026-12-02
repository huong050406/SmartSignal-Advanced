"""SSI FastConnect V3 market-wide equity universe + safe OHLCV staging.
Read existing SSI_API_KEY / SSI_API_SECRET env. Does not touch D1-D8 unless --apply-prices.
Examples:
 python -m scripts.market_expansion --universe-check
 python -m scripts.market_expansion --universe-apply
 python -m scripts.market_expansion --prices-check --limit 5
 python -m scripts.market_expansion --prices-apply --limit 5
"""
from __future__ import annotations
import argparse, csv, json, math, os, sqlite3, sys, time
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.ssi_daily_sync import authenticate, _request_json, fetch_daily, latest_allowed_day, BASE

ROOT=Path(__file__).resolve().parent.parent
DB=ROOT/'data'/'smartsignal.db'
REPORT=ROOT/'data'/'reports'

CREATE='''
CREATE TABLE IF NOT EXISTS market_universe (
 symbol TEXT PRIMARY KEY, board TEXT NOT NULL, name_vi TEXT, name_en TEXT,
 icb_code TEXT, icb_name TEXT, first_trading_date TEXT,
 equity_candidate INTEGER NOT NULL DEFAULT 0,
 source TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_ingest_status (
 symbol TEXT PRIMARY KEY, latest_downloaded TEXT, status TEXT NOT NULL,
 last_error TEXT, updated_at TEXT NOT NULL
);
'''

def is_equity_candidate(row):
    """Conservative screening; 3-letter rule still needs manual security-type verification."""
    s=str(row.get('symbol','')).upper().strip()
    board=str(row.get('board','')).upper().strip()
    name=(str(row.get('symbolNameVi') or row.get('symboNameVi') or row.get('name_vi') or '')).lower()
    kind=str(row.get('stockType') or row.get('securityType') or row.get('type') or '').lower()
    if kind and any(t in kind for t in ('etf','bond','warrant','fund','derivative')): return 0
    exclusions=('chứng quyền','chung quyen','quỹ etf','quy etf','trái phiếu','trai phieu','chứng chỉ quỹ','chung chi quy','chứng chỉ lưu ký','chung chi luu ky','cw-','etf','trái phiếu doanh nghiệp','chứng khoán phái sinh')
    return int(s.isalpha() and 2 <= len(s) <= 5 and board in ('HOSE','HNX','UPCOM') and not any(x in name for x in exclusions) and (len(s)==3 or 'cổ phiếu' in name or 'co phieu' in name or kind in ('stock','equity','common stock')))

def parse_universe(payload, board):
    rows=payload if isinstance(payload,list) else (payload.get('data') if isinstance(payload,dict) else None)
    if isinstance(rows,dict):rows=rows.get('data') or rows.get('items')
    if not isinstance(rows,list):raise RuntimeError(f'SSI danh sách {board} có định dạng không mong đợi')
    out={}
    for x in rows:
        if not isinstance(x,dict): continue
        symbol=str(x.get('symbol','')).upper().strip()
        if not symbol or str(x.get('board') or board).upper()!=board:continue
        out[symbol]={'symbol':symbol,'board':board,'name_vi':x.get('symbolNameVi') or x.get('symboNameVi'),
        'name_en':x.get('symbolNameEn'),'icb_code':x.get('icbCode'),'icb_name':x.get('icbName'),
        'first_trading_date':x.get('firstTradingDate'),'equity_candidate':is_equity_candidate({**x,'board':board})}
    return list(out.values())

def get_universe(token):
    from urllib.parse import urlencode
    result=[]
    for board in ('HOSE','HNX','UPCOM'):
        payload=_request_json(BASE+'/data/securitiesByBoard?'+urlencode({'board':board}),token=token)
        parsed=parse_universe(payload,board)
        if not parsed:raise RuntimeError(f'Không có mã ở sàn {board}; không ghi danh sách rỗng')
        print(f'{board}: {len(parsed)} chứng khoán, {sum(r["equity_candidate"] for r in parsed)} ứng viên cổ phiếu')
        result.extend(parsed)
    return result

def init(con):con.executescript(CREATE)

def write_universe(rows):
    DB.parent.mkdir(parents=True,exist_ok=True)
    ts=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    with sqlite3.connect(DB) as con:
        init(con)
        con.executemany('''INSERT INTO market_universe(symbol,board,name_vi,name_en,icb_code,icb_name,first_trading_date,equity_candidate,source,updated_at)
        VALUES (:symbol,:board,:name_vi,:name_en,:icb_code,:icb_name,:first_trading_date,:equity_candidate,'SSI_FC_V3',:updated_at)
        ON CONFLICT(symbol) DO UPDATE SET board=excluded.board,name_vi=excluded.name_vi,name_en=excluded.name_en,
        icb_code=excluded.icb_code,icb_name=excluded.icb_name,first_trading_date=excluded.first_trading_date,
        equity_candidate=excluded.equity_candidate,updated_at=excluded.updated_at''', [{**x,'updated_at':ts} for x in rows])
    print('Đã cập nhật market_universe; không xóa mã cũ, không sửa daily_bars.')

def calibrate_price_scale(token):
    """Infer same scale as existing daily_bars using overlap; never assume 1 or 1000."""
    if not DB.exists():raise RuntimeError('Không tìm thấy DB SmartSignal')
    with sqlite3.connect(DB) as con:
        rows=con.execute('SELECT symbol,trading_date,close FROM daily_bars WHERE symbol IN ("FPT","HPG","MBB","SSI","VCB") ORDER BY trading_date DESC LIMIT 20').fetchall()
    if not rows:raise RuntimeError('Không có mã tham chiếu để kiểm tra đơn vị giá')
    ref={ (str(s),str(d)):float(c) for s,d,c in rows }
    symbol=rows[0][0]
    d=date.fromisoformat(rows[0][1]); candles=fetch_daily(token,symbol,d-timedelta(days=8),d+timedelta(days=1))
    ratio=[]
    for r in candles:
        k=(r['symbol'],r['trading_date'])
        if k in ref and r['close']>0:ratio.append(ref[k]/r['close'])
    if not ratio:raise RuntimeError('Không có nến trùng ngày với DB; không thể xác định đơn vị giá')
    ratio.sort(); median=ratio[len(ratio)//2]
    for factor in (1,1000):
        if abs(median/factor-1)<0.15:
            print(f'Giá SSI -> SQLite: nhân {factor} (đối chiếu {symbol}; tỷ số ~{median:.3f})')
            return factor
    raise RuntimeError(f'Đơn vị giá bất thường; tỷ số DB/SSI={median:.3f}. Dừng để tránh ghi sai.')

def select_symbols(limit,board):
    with sqlite3.connect(f'file:{DB.resolve().as_posix()}?mode=ro',uri=True) as con:
        tables={x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'market_universe','daily_bars'}.issubset(tables):
            raise RuntimeError('Cần có daily_bars và market_universe; chạy --universe-apply trước.')
        # Only market-universe equities not in the original monitored cohort.
        rows=con.execute('''SELECT u.symbol,u.board FROM market_universe u
            WHERE u.equity_candidate=1 AND (?='' OR u.board=?)
            AND NOT EXISTS(SELECT 1 FROM daily_bars d WHERE d.symbol=u.symbol)
            ORDER BY u.board,u.symbol''',(board or '',board or '')).fetchall()
    return rows[:limit] if limit else rows

def prices(token, limit, board, years, apply, delay=0.6):
    pairs=select_symbols(limit,board)
    if not pairs: print('Không có mã mới. Chạy --universe-apply trước.');return
    factor=calibrate_price_scale(token)
    end=latest_allowed_day();start=end-timedelta(days=int(years*365.25))
    print(f'Đang kiểm tra {len(pairs)} mã, {start} -> {end}; apply={apply}. Không xóa dữ liệu gốc.')
    if apply:
        import sqlite3 as sql
        backup=ROOT/'data'/f'smartsignal_before_market_expand_{datetime.now():%Y%m%d_%H%M%S}.db'
        with sql.connect(DB) as src,sql.connect(backup) as dst:src.backup(dst)
        print('BACKUP:',backup)
    results=[]
    for i,(symbol,board_) in enumerate(pairs,1):
        try:
            try:
                candles=fetch_daily(token,symbol,start,end)
            except Exception as first_error:
                # Token có thể hết hạn trong lúc quét toàn bộ thị trường.
                if 'HTTP 401' not in str(first_error): raise
                token=authenticate()
                candles=fetch_daily(token,symbol,start,end)
            if len(candles)<3:raise RuntimeError('Ít hơn 3 nến; mã có thể chưa giao dịch')
            values=[]
            for x in candles:
                # SSI volume is count of shares; value remains VND, do not rescale.
                x={**x,'open':x['open']*factor,'high':x['high']*factor,'low':x['low']*factor,'close':x['close']*factor}
                values.append((x['symbol'],x['trading_date'],x['open'],x['high'],x['low'],x['close'],x['volume'],x['value']))
            if apply:
                with sqlite3.connect(DB) as con:
                    init(con)
                    con.executemany('''INSERT OR IGNORE INTO daily_bars(symbol,trading_date,open,high,low,close,volume,value)
                        VALUES(?,?,?,?,?,?,?,?)''',values)
                    con.execute('''INSERT INTO market_ingest_status(symbol,latest_downloaded,status,last_error,updated_at)
                        VALUES(?,?,?,?,?) ON CONFLICT(symbol) DO UPDATE SET latest_downloaded=excluded.latest_downloaded,status=excluded.status,last_error=excluded.last_error,updated_at=excluded.updated_at''',
                        (symbol,max(x[1] for x in values),'OK',None,datetime.now().isoformat()))
            results.append({'symbol':symbol,'board':board_,'bars':len(values),'status':'OK'})
            print(f'[{i}/{len(pairs)}] {symbol}: {len(values)} nến')
        except Exception as ex:
            msg=str(ex)[:200]
            results.append({'symbol':symbol,'board':board_,'bars':0,'status':'ERROR','error':msg})
            if apply:
                with sqlite3.connect(DB) as con:
                    init(con)
                    con.execute('''INSERT INTO market_ingest_status(symbol,latest_downloaded,status,last_error,updated_at) VALUES (?,NULL,'ERROR',?,?) ON CONFLICT(symbol) DO UPDATE SET status='ERROR',last_error=excluded.last_error,updated_at=excluded.updated_at''',(symbol,msg,datetime.now().isoformat()))
            print(f'[{i}/{len(pairs)}] {symbol}: lỗi {msg}',file=sys.stderr)
        time.sleep(delay) # Đi chậm để tránh quá hạn mức SSI; nếu gặp 429 sẽ thử lại
    REPORT.mkdir(parents=True,exist_ok=True)
    report=REPORT/'market_expand_last_run.json'
    report.write_text(json.dumps({'apply':apply,'start':str(start),'end':str(end),'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
    with (REPORT/'market_expand_last_run.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['symbol','board','bars','status','error'],extrasaction='ignore');w.writeheader();w.writerows(results)
    print('Báo cáo:',report)
    if apply:print('CẢNH BÁO: D2–D8 chưa tính cho mã vừa thêm. Không hiển thị các mã này thành tín hiệu đã đánh giá cho đến khi pipeline được mở rộng.')
    if any(r['status']!='OK' for r in results):raise SystemExit(2)

def refresh_prices(token, limit, board, apply, delay=0.6):
    """SSI-only incremental refresh of already imported equities. No D2-D8 recompute."""
    if not DB.exists():raise RuntimeError('Chưa có smartsignal.db')
    end=latest_allowed_day()
    with sqlite3.connect(DB) as con:
        tables={x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'market_universe' not in tables:raise RuntimeError('Chạy --universe-apply trước')
        pairs=con.execute("""SELECT u.symbol,u.board,MAX(d.trading_date) AS last_day FROM market_universe u
           JOIN daily_bars d ON d.symbol=u.symbol WHERE u.equity_candidate=1 AND (?='' OR u.board=?)
           GROUP BY u.symbol,u.board ORDER BY last_day,u.symbol""",(board or '',board or '')).fetchall()
    pairs=[(s,b,day) for s,b,day in pairs if date.fromisoformat(day)<end]
    if limit:pairs=pairs[:limit]
    if not pairs:print('Các mã đã có nến đến cuối phiên hoặc chưa có mã trong SQLite.');return
    factor=calibrate_price_scale(token)
    if apply:
        import sqlite3 as sql
        backup=ROOT/'data'/f'smartsignal_before_refresh_{datetime.now():%Y%m%d_%H%M%S}.db'
        with sql.connect(DB) as src,sql.connect(backup) as dst:src.backup(dst)
        print('BACKUP:',backup)
    results=[]
    for i,(symbol,board_,last) in enumerate(pairs,1):
        try:
            start=date.fromisoformat(last)-timedelta(days=7)
            try:
                candles=fetch_daily(token,symbol,start,end)
            except Exception as first_error:
                if 'HTTP 401' not in str(first_error): raise
                token=authenticate()
                candles=fetch_daily(token,symbol,start,end)
            if not candles:raise RuntimeError('SSI chưa trả nến mới')
            values=[]
            for x in candles:
                day=x['trading_date']
                if day<=last:continue
                values.append((symbol,day,x['open']*factor,x['high']*factor,
                    x['low']*factor,x['close']*factor,x['volume'],x['value']))
            if apply and values:
                with sqlite3.connect(DB) as con:
                    con.executemany("""INSERT OR IGNORE INTO daily_bars
                        (symbol,trading_date,open,high,low,close,volume,value)
                        VALUES (?,?,?,?,?,?,?,?)""",values)
            results.append({'symbol':symbol,'count':len(values),'status':'OK'})
            print(f'[{i}/{len(pairs)}] {symbol}: {len(values)} nến mới')
        except Exception as exc:
            print(f'[{i}/{len(pairs)}] {symbol}: {exc}',file=sys.stderr)
            results.append({'symbol':symbol,'status':'ERROR','error':str(exc)[:200]})
        time.sleep(delay)
    REPORT.mkdir(parents=True,exist_ok=True)
    (REPORT/'market_refresh_last_run.json').write_text(json.dumps(
        {'apply':apply,'through':str(end),'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Các nến mới chưa được D2-D8 xử lý. Không tự động coi mã mới đã có tín hiệu.')
    if any(r['status']=='ERROR' for r in results):raise SystemExit(2)


def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=False)
    for flag in ('universe-check','universe-apply','prices-check','prices-apply','refresh-check','refresh-apply'):g.add_argument('--'+flag,action='store_true')
    p.add_argument('--limit',type=int,default=5,help='Mặc định 5 mã để thử trước')
    p.add_argument('--all',action='store_true',help='Xử lý TẤT CẢ cổ phiếu đủ điều kiện, không giới hạn số mã')
    p.add_argument('--delay',type=float,default=0.6,help='Giãn cách giữa mã, mặc định 0.6 giây')
    p.add_argument('--status',action='store_true',help='Xem tiến độ tải đã lưu, không cần token')
    p.add_argument('--board',choices=['HOSE','HNX','UPCOM'],default=None)
    p.add_argument('--years',type=int,default=4)
    a=p.parse_args()
    if a.limit<0 or not 1<=a.years<=7 or not 0.3<=a.delay<=10:p.error('limit >=0, years 1..7, delay 0.3..10')
    if a.status:
        if not DB.exists(): print('Chưa có database.');return
        with sqlite3.connect(DB) as c:
            t={x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'market_universe' not in t:print('Chưa có market_universe; chạy --universe-apply');return
            print('Số lượng theo sàn (ứng viên cổ phiếu / đã có OHLCV):')
            for board,total,with_bars in c.execute('''SELECT u.board, COUNT(*), SUM(CASE WHEN EXISTS (SELECT 1 FROM daily_bars d WHERE d.symbol=u.symbol) THEN 1 ELSE 0 END) FROM market_universe u WHERE equity_candidate=1 GROUP BY board'''):
                print(f'{board}: {total} mã, đã có giá {with_bars}')
        return
    if not any((a.universe_check,a.universe_apply,a.prices_check,a.prices_apply,a.refresh_check,a.refresh_apply)):p.error('Chọn một chế độ --universe-*, --prices-* hoặc --refresh-*')
    if a.all and a.limit!=5:p.error('Không dùng --all cùng --limit')
    limit=0 if a.all else a.limit
    token=authenticate()
    if a.universe_check or a.universe_apply:
        rows=get_universe(token)
        if a.universe_apply:write_universe(rows)
        else: print('CHECK: chưa ghi vào database')
    elif a.refresh_check or a.refresh_apply:refresh_prices(token,limit,a.board,a.refresh_apply,a.delay)
    else:prices(token,limit,a.board,a.years,a.prices_apply,a.delay)
if __name__=='__main__':main()
