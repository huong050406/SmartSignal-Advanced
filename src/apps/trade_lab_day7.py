"""SmartSignal D7: historical event-level trade simulation, no future-label inputs.

Run from project root: python -m scripts.trade_lab_day7
Uses D1/D2/D3 historical data and D6 score_one evaluated AS OF each confirmation date.
No live orders, and short trades are theoretical (Vietnam spot shorting restrictions).
"""
from __future__ import annotations
import json
import math
import sqlite3
from pathlib import Path
from bisect import bisect_right
import pandas as pd

from apps.radar_day5 import DB, read_all
from engine.scores_day6 import score_one

REPORT = DB.parent / 'reports'
VERSION = 'day7_event_backtest_v1'
HORIZON = 20
STOP_ATR = 1.5
REWARD_R = 2.0
FEES_BPS_PER_SIDE = 10.0  # configurable research assumption, not broker tariff


def num(value):
    try:
        val = float(value)
        return val if math.isfinite(val) else None
    except (TypeError, ValueError):
        return None


def historical_divergences(div, symbol, signal_day, window_start):
    subset = div[(div.symbol == symbol) & (div.confirmed_date <= signal_day)
                 & (div.confirmed_date >= window_start)]
    answer = {'rsi_divergence': 'Không', 'macd_divergence': 'Không'}
    for indicator, col in [('RSI', 'rsi_divergence'), ('MACD', 'macd_divergence')]:
        rows = subset[subset.indicator.astype(str).str.upper().str.contains(indicator, na=False)]
        if rows.empty:
            continue
        typ = str(rows.sort_values('confirmed_date').iloc[-1]['divergence_type']).upper()
        answer[col] = 'Tăng' if 'BULL' in typ else 'Giảm' if 'BEAR' in typ else 'Không'
    return answer


def simulate_one(g, signal_index, side, atr, horizon=HORIZON,
                 stop_atr=STOP_ATR, reward_r=REWARD_R,
                 fee_bps=FEES_BPS_PER_SIDE):
    """Start at NEXT session open; check stop/target using that and later bars.

    Intrabar stop and target touched together -> STOP_FIRST, conservative.
    Gap beyond stop/target -> execute at open, not theoretical stop/target.
    A completed horizon exits at its final close; otherwise CENSORED.
    """
    if signal_index + 1 >= len(g):
        return None, 'NO_NEXT_BAR'
    if atr is None or atr <= 0:
        return None, 'NO_ATR'
    if horizon < 1 or stop_atr <= 0 or reward_r <= 0 or fee_bps < 0:
        raise ValueError('Invalid simulation parameters')
    first = signal_index + 1
    entry_bar = g.iloc[first]
    entry = num(entry_bar['open'])
    if entry is None or entry <= 0:
        return None, 'BAD_ENTRY'
    risk = stop_atr * atr
    stop = entry - side * risk
    target = entry + side * risk * reward_r
    if stop <= 0 and side == 1:
        return None, 'INVALID_STOP'
    if target <= 0 and side == -1:
        return None, 'INVALID_TARGET'
    last = min(first + horizon, len(g))  # up to horizon bars including entry
    exit_price = None
    exit_index = None
    exit_reason = None
    for idx in range(first, last):
        bar = g.iloc[idx]
        op, high, low = (num(bar[c]) for c in ('open', 'high', 'low'))
        if None in (op, high, low) or op <= 0 or low > high:
            return None, 'INVALID_OHLC'
        stop_gap = (op <= stop) if side == 1 else (op >= stop)
        target_gap = (op >= target) if side == 1 else (op <= target)
        if stop_gap:
            exit_price, exit_index, exit_reason = op, idx, 'STOP_GAP'
            break
        if target_gap:
            exit_price, exit_index, exit_reason = op, idx, 'TARGET_GAP'
            break
        touch_stop = (low <= stop) if side == 1 else (high >= stop)
        touch_target = (high >= target) if side == 1 else (low <= target)
        if touch_stop:
            exit_price, exit_index = stop, idx
            exit_reason = 'STOP_FIRST' if touch_target else 'STOP'
            break
        if touch_target:
            exit_price, exit_index, exit_reason = target, idx, 'TARGET'
            break
    if exit_price is None:
        if last - first < horizon:
            return None, 'CENSORED'  # do not call incomplete horizon a full win/loss
        exit_index = last - 1
        exit_price = num(g.iloc[exit_index]['close'])
        exit_reason = 'TIME_EXIT'
    if exit_price is None or exit_price <= 0:
        return None, 'BAD_EXIT'
    gross = side * (exit_price / entry - 1) * 100
    # Simple symmetric per-side costs on notional, no cash/borrow constraints.
    fee_pct = 2 * fee_bps / 100.0
    net = gross - fee_pct
    r_multiple = (side * (exit_price - entry)) / risk
    return {
        'entry_date': str(entry_bar['trading_date']),
        'exit_date': str(g.iloc[exit_index]['trading_date']),
        'entry_price': entry, 'stop_price': stop, 'target_price': target,
        'exit_price': exit_price, 'exit_reason': exit_reason,
        'holding_sessions': exit_index - first + 1,
        'risk_per_share': risk,
        'gross_return_pct': round(gross, 6),
        'net_return_pct': round(net, 6),
        'r_multiple': round(r_multiple, 6),
        'is_win': int(net > 0)
    }, None


def produce(db=DB, report=REPORT, horizon=HORIZON,
            stop_atr=STOP_ATR, reward_r=REWARD_R,
            fee_bps=FEES_BPS_PER_SIDE, verbose=True, write=True, symbols=None):
    db, report = Path(db), Path(report)
    selected = None if symbols is None else tuple(dict.fromkeys(symbols))

    if selected is not None and not selected:
        raise ValueError("Empty D7 universe")

    bars, ind, piv, div, events, hist, academy, _ = read_all(
        db, symbols=selected
    )
    # D4 academy is read by shared loader only; NEVER used in historical features.
    latest = str(bars.trading_date.max())
    hist_confirm = (hist[hist.status == 'CONFIRMED']
                    .sort_values(['status_date', 'sequence'])
                    .drop_duplicates('event_id', keep='first'))
    confirmed = events.merge(
        hist_confirm[['event_id', 'status_date']].rename(columns={'status_date': 'confirmed_date'}),
        on='event_id', how='inner', validate='one_to_one')
    confirmed = confirmed[confirmed.category == "S8"].copy()
    bars_by_symbol = {
        s: g.sort_values('trading_date').reset_index(drop=True)
        for s, g in bars.groupby('symbol')
    }
    needed = confirmed[["symbol", "confirmed_date"]].drop_duplicates().rename(columns={"confirmed_date": "trading_date"})
    inds = {(str(r["symbol"]), str(r["trading_date"])): r for r in ind.merge(needed, on=["symbol", "trading_date"]).to_dict("records")}
    candle_dates = {}
    for r in events[events.category == "S7"].merge(hist_confirm[["event_id", "status_date"]].rename(columns={"status_date": "first_confirm"}), on="event_id").itertuples():
        candle_dates.setdefault((r.symbol, r.direction), set()).add(r.first_confirm)
    date_positions = {s: {d: i for i, d in enumerate(g.trading_date)}
                      for s, g in bars_by_symbol.items()}
    # Avoid repeatedly scanning all divergences for thousands of patterns.
    div_by_symbol = {s: g for s, g in div.groupby('symbol')}
    rows, rejected = [], {}
    for e in confirmed.to_dict('records'):
        symbol = str(e['symbol'])
        g = bars_by_symbol.get(symbol)
        if g is None:
            continue
        positions = date_positions[symbol]
        signal_day = str(e['confirmed_date'])
        signal_idx = positions.get(signal_day)
        if signal_idx is None or signal_day < str(e['available_date']):
            rejected['BAD_CONFIRM_DATE'] = rejected.get('BAD_CONFIRM_DATE', 0) + 1
            continue
        signal_bar = g.iloc[signal_idx].to_dict()
        prev = g.iloc[signal_idx-1].to_dict() if signal_idx else None
        indicator = inds.get((symbol, signal_day), {})
        start = str(g.iloc[max(0, signal_idx-19)]['trading_date'])
        d = div_by_symbol.get(symbol, pd.DataFrame())
        divergence = (historical_divergences(d, symbol, signal_day, start)
                      if not d.empty else {'rsi_divergence': 'Không', 'macd_divergence': 'Không'})
        row_for_score = dict(e)
        row_for_score.update(
            latest_status='CONFIRMED', status_date=signal_day,
            **divergence)
        side_text = str(e.get('direction') or '').upper()
        # BOTH: breakout direction cannot be safely inferred from final event label;
        # exclude until robust time-varying boundary reconstruction is validated.
        if side_text not in ('UP', 'DOWN'):
            rejected['AMBIGUOUS_DIRECTION'] = rejected.get('AMBIGUOUS_DIRECTION', 0) + 1
            continue
        side = 1 if side_text == 'UP' else -1
        row_for_score["s7_support"] = int(any(d in candle_dates.get((symbol, side_text), set()) for d in g.iloc[max(0, signal_idx-4):signal_idx+1].trading_date))
        scored = score_one(row_for_score, signal_bar, prev, indicator, signal_day)
        if scored["decision"] != ("MUA" if side == 1 else "BAN"):
            rejected["D6_WAIT"] = rejected.get("D6_WAIT", 0) + 1
            continue
        historical_decision = scored['decision']
        atr = num(indicator.get('atr14'))
        simulated, issue = simulate_one(
            g, signal_idx, side, atr, horizon=horizon,
            stop_atr=stop_atr, reward_r=reward_r, fee_bps=fee_bps)
        if issue:
            rejected[issue] = rejected.get(issue, 0) + 1
            continue
        rows.append({
            'event_id': str(e['event_id']), 'symbol': symbol,
            'pattern': str(e['pattern']), 'category': str(e['category']),
            'direction': side_text, 'available_date': str(e['available_date']),
            'confirmed_date': signal_day,
            'score_asof_date': str(scored['asof_date']),
            'bull_score': scored['bull_score'],
            'bear_score': scored['bear_score'],
            'historical_d6_decision': historical_decision,
            'atr14_at_signal': atr,
            'horizon_sessions': horizon, 'stop_atr_multiplier': stop_atr,
            'target_rr': reward_r, 'fee_bps_per_side': fee_bps,
            'model_version': VERSION,
            **simulated
        })
    if not rows:
        raise ValueError(f'No completed trades. Rejected: {rejected}')
    out = pd.DataFrame(rows).sort_values(
        ['confirmed_date', 'symbol', 'event_id']).reset_index(drop=True)
    if out.event_id.duplicated().any():
        raise ValueError('Duplicate historical trades by event_id')
    if not out.category.eq("S8").all():
        raise ValueError("Non-S8 historical trade")

    if not (
        out.available_date <= out.confirmed_date
    ).all():
        raise ValueError("Invalid event chronology")

    if not (
        out.confirmed_date < out.entry_date
    ).all():
        raise ValueError("Invalid entry chronology")

    if not (
        out.entry_date <= out.exit_date
    ).all():
        raise ValueError("Invalid exit chronology")

    valid = (
        ((out.direction == "UP") &
         (out.historical_d6_decision == "MUA")) |
        ((out.direction == "DOWN") &
         (out.historical_d6_decision == "BAN"))
    )

    if not valid.all():
        raise ValueError("Historical D6 gate mismatch")

    if selected is not None:
        if not set(out.symbol).issubset(selected):
            raise ValueError("Trade outside selected universe")

    if not write:
        return out

    report.mkdir(parents=True, exist_ok=True)
    report_suffix = "_active" if selected is not None else ""
    out.to_csv(
        report / ("day7_trades" + report_suffix + ".csv"),
        index=False, encoding="utf-8-sig"
    )
    reject_report = {'asof': latest, 'rejected': rejected,
                     'confirmed_events': len(confirmed), 'completed_trades': len(out)}
    reject_report["scope"] = (
        list(selected) if selected is not None else "ALL"
    )
    (report / ("day7_exclusions" + report_suffix + ".json")).write_text(
        json.dumps(reject_report, indent=2, ensure_ascii=False), encoding='utf-8')
    con = sqlite3.connect(db)
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")

            existing = {
                r[1] for r in con.execute(
                    "PRAGMA table_info(trade_lab_day7)"
                )
            }

            if existing != set(out.columns):
                raise RuntimeError(
                    "D7 schema mismatch. Historical table preserved."
                )

            if selected is None:
                con.execute("DELETE FROM trade_lab_day7")
            else:
                marks = ",".join("?" for _ in selected)

                con.execute(
                    "DELETE FROM trade_lab_day7 "
                    "WHERE symbol IN (" + marks + ")",
                    selected
                )

            cols = ",".join(
                '"' + c + '"' for c in out.columns
            )

            values = ",".join("?" for _ in out.columns)

            records = out.astype(object).where(
                pd.notna(out), None
            )

            con.executemany(
                "INSERT INTO trade_lab_day7 (" + cols +
                ") VALUES (" + values + ")",
                records.itertuples(index=False, name=None)
            )
            con.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_d7_event ON trade_lab_day7(event_id)')
            con.execute('CREATE INDEX IF NOT EXISTS idx_d7_symbol ON trade_lab_day7(symbol,confirmed_date)')
    finally:
        con.close()
    eligible = out[
        ((out.direction == 'UP') & (out.historical_d6_decision == 'MUA')) |
        ((out.direction == 'DOWN') & (out.historical_d6_decision == 'BAN'))
    ]
    if verbose:
        print('\nSMARTSIGNAL - DAY 7')
        print('As-of:', latest, '| Confirmed historical events:', len(confirmed))
        print('Completed event simulations:', len(out))
        print('D6-qualified historical simulations:', len(eligible))
        print('Exclusions:', rejected)
        for title, subset in [('All confirmed', out), ('D6 filter', eligible)]:
            if len(subset):
                print(title, '| N:', len(subset), '| Net win rate (%):',
                      round(100*(subset.net_return_pct>0).mean(), 2),
                      '| Average net return (%):', round(subset.net_return_pct.mean(), 3))
        print('SQLite: trade_lab_day7')
        print('Report:', report / ("day7_trades" + report_suffix + ".csv"))
        print('NOTE: Independent event-level trades; overlapping positions, no portfolio simulation.')
        print('NOTE: Downside trades model hypothetical short exposure; not spot VN trading advice.')
        print('NOTE: Incomplete future horizons excluded; same-bar ambiguities stop-first.')
    return out


if __name__ == '__main__':
    import argparse
    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full-research", action="store_true"
    )
    parser.add_argument(
        "--dry-run", action="store_true"
    )
    args = parser.parse_args()

    produce(
        symbols=None if args.full_research else ACTIVE_UNIVERSE,
        write=not args.dry_run
    )
