"""SmartSignal educational paper trading on already imported SSI candles.
No brokerage calls, no future data disclosure and no external providers.
Historical daily-bar execution is a model, NOT an exchange fill simulator.
"""
from __future__ import annotations
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

INITIAL_CASH = 100_000_000
BUY_FEE = 0.0015
SELL_FEE = 0.0015
SELL_TAX = 0.001
SLIPPAGE = 0.001

DDL = """
CREATE TABLE IF NOT EXISTS paper_runs (
 id TEXT PRIMARY KEY, symbol TEXT NOT NULL, cursor INTEGER NOT NULL,
 cash REAL NOT NULL, shares INTEGER NOT NULL DEFAULT 0, price_multiplier REAL NOT NULL DEFAULT 1,
 avg_cost REAL NOT NULL DEFAULT 0, acquired_cursor INTEGER,
 stop REAL, target REAL, pending_action TEXT, pending_qty INTEGER,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_fills (
 id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
 trading_date TEXT NOT NULL, action TEXT NOT NULL, qty INTEGER NOT NULL,
 fill_price REAL NOT NULL, fee REAL NOT NULL, tax REAL NOT NULL,
 realized_pnl REAL, reason TEXT NOT NULL,
 FOREIGN KEY(run_id) REFERENCES paper_runs(id)
);
"""

def _now(): return datetime.now(timezone.utc).isoformat()

def _connect(db):
    con=sqlite3.connect(str(db),timeout=15)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA busy_timeout=15000')
    return con

def init(db):
    with _connect(db) as con: con.executescript(DDL)

def load_bars(db,symbol):
    with _connect(db) as con:
        rows=con.execute('''SELECT trading_date,open,high,low,close,volume FROM daily_bars
            WHERE symbol=? ORDER BY trading_date''',(symbol,)).fetchall()
    out=[dict(row) for row in rows]
    for r in out:
        for k in ('open','high','low','close'):
            if r[k] is None or float(r[k])<=0:raise ValueError(f'Giá {k} không hợp lệ ở {r["trading_date"]}')
            r[k]=float(r[k])
        r['volume']=float(r['volume'] or 0)
    return out

def start(db,symbol,start_index=45,price_multiplier=1):
    if price_multiplier not in (1,1000):raise ValueError("Hệ số đơn vị giá phải là 1 hoặc 1000")
    init(db)
    bars=load_bars(db,symbol)
    if len(bars)<80: raise ValueError('Cần ít nhất 80 phiên để luyện tập')
    if not 25<=start_index<len(bars)-1:raise ValueError('Ngày bắt đầu không hợp lệ')
    run_id=uuid4().hex
    with _connect(db) as con:
        con.execute('''INSERT INTO paper_runs(id,symbol,cursor,cash,shares,avg_cost,price_multiplier,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?)''',(run_id,symbol,int(start_index),INITIAL_CASH,0,0,price_multiplier,_now(),_now()))
    return run_id

def state(db,run_id):
    with _connect(db) as con:
        row=con.execute('SELECT * FROM paper_runs WHERE id=?',(run_id,)).fetchone()
        if row is None:raise ValueError('Không tìm thấy phiên luyện tập')
        return dict(row)

def history(db,run_id):
    with _connect(db) as con:
        return [dict(x) for x in con.execute('SELECT * FROM paper_fills WHERE run_id=? ORDER BY id',(run_id,))]

def queue_order(db,run_id,action,qty,stop=None,target=None):
    if action not in ('BUY','SELL'):raise ValueError('Lệnh không hợp lệ')
    if not isinstance(qty,int) or qty<=0 or qty%100:raise ValueError('Khối lượng phải là bội số 100')
    with _connect(db) as con:
        con.execute('BEGIN IMMEDIATE')
        s=con.execute('SELECT * FROM paper_runs WHERE id=?',(run_id,)).fetchone()
        if s is None:raise ValueError('Không có phiên luyện tập')
        if s['pending_action']:raise ValueError('Đã có lệnh chờ khớp')
        if action=='BUY' and s['shares']>0:raise ValueError('Bài tập này chỉ giữ một vị thế tại một thời điểm')
        if action=='SELL':
            if qty>s['shares']:raise ValueError('Không đủ cổ phiếu để bán')
            if s['acquired_cursor'] is not None and s['cursor']-s['acquired_cursor']<2:
                raise ValueError('Chưa đủ 2 phiên giao dịch sau mua (quy tắc T+2 giản lược)')
        if action=='BUY':
            if (stop is None)!=(target is None):raise ValueError('Cần nhập đồng thời dừng lỗ và chốt lời')
            if stop is not None and (float(stop)<=0 or float(target)<=float(stop)):
                raise ValueError('Ngưỡng dừng lỗ/chốt lời không hợp lệ')
        con.execute('''UPDATE paper_runs SET pending_action=?,pending_qty=?,stop=?,target=?,updated_at=? WHERE id=?''',
                    (action,qty,float(stop) if action=='BUY' and stop is not None else s['stop'],
                     float(target) if action=='BUY' and target is not None else s['target'],_now(),run_id))

def cancel_order(db,run_id):
    with _connect(db) as con:
        con.execute('UPDATE paper_runs SET pending_action=NULL,pending_qty=NULL,updated_at=? WHERE id=?',(_now(),run_id))

def advance(db,run_id):
    """Reveal one new bar, execute pending next-open, then conservative stop-first OHLC fills.
    No intrabar ordering is claimed: if both levels touched, stop wins.
    """
    with _connect(db) as con:
        con.execute('BEGIN IMMEDIATE')
        s=con.execute('SELECT * FROM paper_runs WHERE id=?',(run_id,)).fetchone()
        if s is None:raise ValueError('Không có phiên luyện tập')
        bars=[dict(r) for r in con.execute('SELECT trading_date,open,high,low,close,volume FROM daily_bars WHERE symbol=? ORDER BY trading_date',(s['symbol'],))]
        idx=s['cursor']+1
        if idx>=len(bars):raise ValueError('Đã đến phiên dữ liệu SSI cuối cùng')
        b=bars[idx]
        cash=float(s['cash']); shares=int(s['shares']); avg=float(s['avg_cost']); acquired=s['acquired_cursor']
        action=s['pending_action']; qty=int(s['pending_qty'] or 0)
        stop=s['stop']; target=s['target'];mult=float(s['price_multiplier'])
        notes=[]
        def record(kind,n,price,fee,tax,pnl,reason):
            con.execute('''INSERT INTO paper_fills(run_id,trading_date,action,qty,fill_price,fee,tax,realized_pnl,reason)
                VALUES (?,?,?,?,?,?,?,?,?)''',(run_id,b['trading_date'],kind,n,price,fee,tax,pnl,reason))
        if action=='BUY' and qty:
            px=float(b['open'])*mult*(1+SLIPPAGE); fee=qty*px*BUY_FEE; total=qty*px+fee
            # Prevent look-ahead / overdraft: reject if price gaps beyond available cash.
            if total<=cash and shares==0:
                cash-=total; shares=qty;avg=total/qty;acquired=idx
                record('BUY',qty,px,fee,0,None,'Lệnh mua khớp mở cửa phiên sau')
                notes.append(f'MUA {qty} cp @ {px:,.0f}')
            else: notes.append('Lệnh mua không khớp: thiếu tiền hoặc đã có vị thế')
        elif action=='SELL' and qty:
            if qty<=shares and acquired is not None and idx-acquired>=2:
                px=float(b['open'])*mult*(1-SLIPPAGE);fee=qty*px*SELL_FEE;tax=qty*px*SELL_TAX
                proceeds=qty*px-fee-tax;cash+=proceeds;shares-=qty
                pnl=proceeds-avg*qty
                record('SELL',qty,px,fee,tax,pnl,'Lệnh bán khớp mở cửa phiên sau')
                notes.append(f'BÁN {qty} cp @ {px:,.0f}')
                if shares==0:avg=0;acquired=None;stop=None;target=None
            else:notes.append('Lệnh bán không khớp: cổ phiếu chưa khả dụng T+2')
        # Stops/targets: held stock only, enforce sell settlement for educational model.
        if shares>0 and stop and target and acquired is not None and idx-acquired>=2:
            touched_stop=float(b['low'])*mult<=stop
            touched_target=float(b['high'])*mult>=target
            if touched_stop or touched_target:
                reason='Dừng lỗ (ưu tiên nếu cùng phiên chạm cả hai mức)' if touched_stop else 'Chốt lời'
                trigger=float(stop if touched_stop else target)
                # Opening gap through stop/target executes at worse open (not ideal trigger).
                px=min(float(b['open'])*mult,trigger) if touched_stop else trigger
                px*=1-SLIPPAGE
                fee=shares*px*SELL_FEE;tax=shares*px*SELL_TAX
                proceeds=shares*px-fee-tax;pnl=proceeds-avg*shares
                record('SELL',shares,px,fee,tax,pnl,reason)
                cash+=proceeds;notes.append(f'{reason}: BÁN {shares} cp @ {px:,.0f}')
                shares=0;avg=0;acquired=None;stop=None;target=None
        con.execute('''UPDATE paper_runs SET cursor=?,cash=?,shares=?,avg_cost=?,acquired_cursor=?,
            stop=?,target=?,pending_action=NULL,pending_qty=NULL,updated_at=? WHERE id=?''',
            (idx,cash,shares,avg,acquired,stop,target,_now(),run_id))
    return notes
