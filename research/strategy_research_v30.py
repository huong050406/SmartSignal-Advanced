"""SmartSignal V3.0: read-only long-only execution stress research.

Uses existing D7-confirmed trades (selection already completed in prior backtests).
No production tables, API calls, or UI code modified.
"""
from pathlib import Path
from collections import Counter
import sqlite3
import math
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'data' / 'smartsignal.db'
# Assumptions, NOT verified account-specific execution costs or legal advice:
BROKER_FEE_EACH_SIDE_PCT = 0.10
SELL_TAX_PCT = 0.10
SLIPPAGE_EACH_SIDE_PCT = 0.10
# For daily bars: T+2 shares arrive intraday, so earliest full-day
# observable exit is the NEXT exchange session (entry index + 3).
FIRST_FULL_SELL_OFFSET = 3
HORIZON = 20
STOP_ATR = 1.5
RR = 2.0


def stop(message):
    raise SystemExit('STOP: ' + str(message))


def fnum(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError):
        return None


def summarize(label, rows, col='v3_net'):
    if len(rows) == 0:
        print(f'{label:<34} N=0')
        return
    x = pd.to_numeric(rows[col], errors='coerce')
    if x.isna().any():
        stop('Non-numeric return in summary')
    gain = x[x > 0].sum()
    loss = -x[x < 0].sum()
    pf = gain / loss if loss > 0 else float('inf')
    print(f'{label:<34} N={len(x):4d} WR={100*(x>0).mean():6.2f}% '
          f'AVG={x.mean():+8.4f}% PF={pf:6.3f}')


def simulate(b, signal_idx, atr):
    entry_idx = signal_idx + 1
    final_idx = entry_idx + HORIZON - 1
    if final_idx >= len(b):
        return None, 'CENSORED_FULL_HORIZON'
    if atr is None or atr <= 0:
        return None, 'INVALID_ATR'
    entry = fnum(b.iloc[entry_idx]['open'])
    if entry is None or entry <= 0:
        return None, 'INVALID_ENTRY'
    risk = STOP_ATR * atr
    sl = entry - risk
    tp = entry + risk * RR
    if sl <= 0:
        return None, 'INVALID_STOP'

    # Audit how often original idealized stops/targets might have hit
    # during the period in which intraday resale was not assumed available.
    early_touch = False
    for k in range(entry_idx, min(entry_idx + FIRST_FULL_SELL_OFFSET, len(b))):
        bar = b.iloc[k]
        high, low = fnum(bar['high']), fnum(bar['low'])
        if high is None or low is None or high < low:
            return None, 'BAD_OHLC'
        if low <= sl or high >= tp:
            early_touch = True

    price = None
    reason = None
    out_idx = None
    for k in range(entry_idx + FIRST_FULL_SELL_OFFSET, final_idx + 1):
        bar = b.iloc[k]
        op, high, low = (fnum(bar[x]) for x in ('open', 'high', 'low'))
        if any(x is None or x <= 0 for x in (op, high, low)) or high < low:
            return None, 'BAD_OHLC'
        if op <= sl:
            price, reason = op, 'STOP_GAP'
        elif op >= tp:
            price, reason = op, 'TARGET_GAP'
        elif low <= sl:
            price, reason = sl, 'STOP_FIRST' if high >= tp else 'STOP'
        elif high >= tp:
            price, reason = tp, 'TARGET'
        if price is not None:
            out_idx = k
            break
    if price is None:
        out_idx = final_idx
        price = fnum(b.iloc[out_idx]['close'])
        reason = 'TIME_EXIT'
    if price is None or price <= 0:
        return None, 'BAD_EXIT'
    # Apply slippage in the fill prices, not by relabeling an existing D7 net.
    paid = entry * (1 + SLIPPAGE_EACH_SIDE_PCT / 100)
    received = price * (1 - SLIPPAGE_EACH_SIDE_PCT / 100)
    price_return = 100 * (received / paid - 1)
    net = price_return - 2 * BROKER_FEE_EACH_SIDE_PCT - SELL_TAX_PCT
    return {
        'v3_entry_date': str(b.iloc[entry_idx]['trading_date']),
        'v3_exit_date': str(b.iloc[out_idx]['trading_date']),
        'v3_net': net,
        'v3_reason': reason,
        'v3_early_touch': int(early_touch),
        'v3_entry_price': entry,
        'v3_exit_price': price,
    }, None


def main():
    if not DB.is_file():
        stop('Cannot locate staging DB: ' + str(DB))
    conn = sqlite3.connect('file:' + DB.resolve().as_posix() + '?mode=ro', uri=True)
    try:
        tabs = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'trade_lab_day7', 'daily_bars'} <= tabs:
            stop('Expected D7 and price tables missing')
        t = pd.read_sql_query('SELECT * FROM trade_lab_day7 WHERE direction = ?', conn, params=('UP',))
        needed = {'event_id', 'symbol', 'confirmed_date', 'entry_date', 'exit_date',
                  'entry_price', 'atr14_at_signal', 'net_return_pct', 'pattern',
                  'target_rr', 'stop_atr_multiplier', 'horizon_sessions', 'fee_bps_per_side'}
        if not needed <= set(t.columns):
            stop('Missing columns: ' + str(sorted(needed - set(t.columns))))
        if t.empty or t.event_id.isna().any() or t.event_id.duplicated().any():
            stop('Empty or duplicate D7 long cohort')
        if not (t.target_rr.eq(RR).all() and t.stop_atr_multiplier.eq(STOP_ATR).all()
                and t.horizon_sessions.eq(HORIZON).all() and t.fee_bps_per_side.eq(10).all()):
            stop('Unexpected D7 baseline parameters')
        bar_cols = {r[1] for r in conn.execute('PRAGMA table_info(daily_bars)')}
        if not {'symbol', 'trading_date', 'open', 'high', 'low', 'close', 'value'} <= bar_cols:
            stop('Unexpected daily_bars schema')

        results = []
        errors = Counter()
        for symbol, group in t.groupby('symbol'):
            bars = pd.read_sql_query(
                'SELECT trading_date,open,high,low,close,value FROM daily_bars '
                'WHERE symbol = ? ORDER BY trading_date', conn, params=(str(symbol),))
            if bars.empty or bars.trading_date.duplicated().any():
                stop('Missing/duplicate bars for ' + str(symbol))
            bars['trading_date'] = bars.trading_date.astype(str)
            positions = dict(zip(bars.trading_date, range(len(bars))))
            for trade in group.itertuples(index=False):
                ix = positions.get(str(trade.confirmed_date))
                if ix is None or ix + 1 >= len(bars):
                    stop('No signal or next session for ' + str(trade.event_id))
                base_entry = fnum(bars.iloc[ix+1]['open'])
                if (base_entry is None or not math.isclose(base_entry, float(trade.entry_price),
                                                          rel_tol=1e-7, abs_tol=1e-6)
                    or str(bars.iloc[ix+1]['trading_date']) != str(trade.entry_date)):
                    stop('D7 entry mismatch: ' + str(trade.event_id))
                result, err = simulate(bars, ix, fnum(trade.atr14_at_signal))
                if err:
                    errors[err] += 1
                    continue
                # Use pre-signal turnover as a diagnostic; do NOT impose a
                # hard threshold before confirming the numeric units of `value`.
                historical_value = pd.to_numeric(bars.iloc[max(0,ix-19):ix+1]['value'],
                                                 errors='coerce')
                median_value = float(historical_value.median()) if len(historical_value) >= 15 else float('nan')
                results.append({
                    'event_id': str(trade.event_id),
                    'symbol': str(trade.symbol),
                    'pattern': str(trade.pattern),
                    'confirmed_date': str(trade.confirmed_date),
                    'd7_entry_date': str(trade.entry_date),
                    'd7_exit_date': str(trade.exit_date),
                    'd7_net': float(trade.net_return_pct),
                    'median_value_20d': median_value,
                    **result,
                })
    finally:
        conn.close()

    r = pd.DataFrame(results)
    print('=' * 75)
    print('SMARTSIGNAL V3.0 | READ-ONLY LONG-ONLY EXECUTION STRESS TEST')
    print('=' * 75)
    print('D7 long records:', len(t), '| V3 completed:', len(r), '| exclusions:', dict(errors))
    print('D7 baseline costs: 0.2% round-trip; V3: 0.2% fees + 0.1% tax + 0.2% slippage assumption')
    print('Conservative earliest daily-bar sale: 4th session including entry (index + 3)')
    if r.empty:
        stop('No completed V3 trades')
    print('Early theoretical stop/target touches before eligible sale:', int(r.v3_early_touch.sum()))
    print('Execution outcome differs vs D7:', int((r.v3_exit_date != r.d7_exit_date).sum()))
    print('Turnover median unavailable:', int(r.median_value_20d.isna().sum()))
    print('\nMATCHED SIGNAL COHORT (all simulated entries)')
    summarize('D7 recorded (original costs)', r, 'd7_net')
    summarize('V3 stricter execution costs', r, 'v3_net')
    print('\nBY PATTERN (minimum N >= 15)')
    for name, g in r.groupby('pattern'):
        if len(g) >= 15:
            summarize(str(name), g)
    print('\nBY SIGNAL YEAR')
    for year, g in r.groupby(r.confirmed_date.str[:4]):
        summarize(str(year), g)

    # Entry ordering only uses immediately actionable signal info.
    # Actual V3 exit is used solely to decide when the position frees up,
    # and thus is known to the simulated trading process sequentially.
    r = r.sort_values(['v3_entry_date', 'symbol', 'event_id']).copy()
    last_exit = {}
    selected = []
    for row in r.itertuples(index=False):
        if row.v3_entry_date <= last_exit.get(row.symbol, ''):
            continue
        selected.append(row.event_id)
        last_exit[row.symbol] = row.v3_exit_date
    clean = r[r.event_id.isin(selected)].copy()
    print('\nONE OPEN POSITION PER SYMBOL (same matched event IDs)')
    print('Signals removed due to overlap:', len(r) - len(clean))
    summarize('D7 matched selected signals', clean, 'd7_net')
    summarize('V3 selected signals', clean, 'v3_net')
    print('\nLIMITATIONS: preselected completed D7 cohort; no independent full-universe candidate regeneration;')
    print('no intraday T+2 settlement data, price-limit queue model, corporate-action adjustment proof,')
    print('position sizing, cash allocation or portfolio equity/drawdown. Do not infer live P&L.')
    print('READ-ONLY DB: UNCHANGED | D3-D8: UNCHANGED | STREAMLIT: UNCHANGED | SSI: NOT CALLED')


if __name__ == '__main__':
    main()
