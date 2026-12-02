"""SmartSignal S8 research catalogue and READ-ONLY experimental detectors.

No market-data providers or API calls. Only the project's preexisting SSI SQLite.
No inserts into D3/D4/D5/D6/D7/D8; no trade recommendations.
Recognizes 24 candidate patterns in preview only; remaining new patterns are education/research.

CLI: python -m scripts.s8_expansion --symbol FPT --db data/smartsignal.db
"""
from __future__ import annotations
import argparse
import json
import math
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

CORE = [
 ('DOUBLE_TOP','Hai đỉnh','Đảo chiều'),('DOUBLE_BOTTOM','Hai đáy','Đảo chiều'),
 ('TRIPLE_TOP','Ba đỉnh','Đảo chiều'),('TRIPLE_BOTTOM','Ba đáy','Đảo chiều'),
 ('HEAD_SHOULDERS','Vai–Đầu–Vai','Đảo chiều'),('INVERSE_HEAD_SHOULDERS','Vai–Đầu–Vai ngược','Đảo chiều'),
 ('ASCENDING_TRIANGLE','Tam giác tăng','Tích lũy'),('DESCENDING_TRIANGLE','Tam giác giảm','Tích lũy'),
 ('SYMMETRICAL_TRIANGLE','Tam giác cân','Tích lũy'),('RECTANGLE','Hình chữ nhật','Tích lũy'),
 ('BULL_FLAG','Cờ tăng','Tiếp diễn'),('BEAR_FLAG','Cờ giảm','Tiếp diễn'),
 ('BULL_PENNANT','Cờ đuôi nheo tăng','Tiếp diễn'),('BEAR_PENNANT','Cờ đuôi nheo giảm','Tiếp diễn'),
 ('RISING_WEDGE','Nêm tăng','Tích lũy'),('FALLING_WEDGE','Nêm giảm','Tích lũy'),
 ('CUP_HANDLE','Cốc và tay cầm','Tích lũy'),('ROUNDING_TOP','Đỉnh vòm','Đảo chiều'),
 ('ROUNDING_BOTTOM','Đáy tròn','Đảo chiều')]
ADDED = [
 ('BROADENING_TOP','Đỉnh mở rộng','Mở rộng'),('BROADENING_BOTTOM','Đáy mở rộng','Mở rộng'),
 ('RIGHT_ANGLED_ASC_BROADENING','Mở rộng góc vuông tăng','Mở rộng'),
 ('RIGHT_ANGLED_DESC_BROADENING','Mở rộng góc vuông giảm','Mở rộng'),
 ('ASC_BROADENING_WEDGE','Nêm mở rộng tăng','Mở rộng'),
 ('DESC_BROADENING_WEDGE','Nêm mở rộng giảm','Mở rộng'),
 ('DIAMOND_TOP','Đỉnh kim cương','Đảo chiều'),('DIAMOND_BOTTOM','Đáy kim cương','Đảo chiều'),
 ('INVERTED_CUP_HANDLE','Cốc và tay cầm ngược','Đảo chiều'),
 ('HIGH_TIGHT_FLAG','Cờ tăng mạnh','Tiếp diễn'),
 ('ASC_PRICE_CHANNEL','Kênh giá tăng','Kênh giá'),('DESC_PRICE_CHANNEL','Kênh giá giảm','Kênh giá'),
 ('MEASURED_MOVE_UP','Nhịp tăng đo lường','Tiếp diễn'),('MEASURED_MOVE_DOWN','Nhịp giảm đo lường','Tiếp diễn'),
 ('BUMP_RUN_TOP','Bump-and-Run đỉnh','Đảo chiều'),('BUMP_RUN_BOTTOM','Bump-and-Run đáy','Đảo chiều'),
 ('COMPLEX_HS_TOP','Vai–Đầu–Vai phức tạp','Đảo chiều'),
 ('COMPLEX_HS_BOTTOM','Vai–Đầu–Vai ngược phức tạp','Đảo chiều'),
 ('V_TOP','Đỉnh chữ V','Đảo chiều'),('V_BOTTOM','Đáy chữ V','Đảo chiều'),
 ('ISLAND_TOP','Đảo chiều đảo giá ở đỉnh','Đảo chiều'),
 ('ISLAND_BOTTOM','Đảo chiều đảo giá ở đáy','Đảo chiều'),
 ('THREE_FALLING_PEAKS','Ba đỉnh hạ dần','Đảo chiều'),
 ('THREE_RISING_VALLEYS','Ba đáy nâng dần','Đảo chiều')]
ADVANCED = [
 ('BIG_M','M lớn'),('BIG_W','W lớn'),('ASC_SCALLOP','Vỏ sò tăng'),('DESC_SCALLOP','Vỏ sò giảm'),
 ('ROOF','Mái nhà'),('INVERTED_ROOF','Mái nhà ngược'),('PIPE_TOP','Đỉnh ống'),('PIPE_BOTTOM','Đáy ống'),
 ('HORN_TOP','Đỉnh sừng'),('HORN_BOTTOM','Đáy sừng'),('THREE_PEAKS_DOMED_HOUSE','Ba đỉnh và nhà vòm'),
 ('CLOUDBANKS','Cloudbanks'),('DIVING_BOARD','Diving Board'),
 ('BULLISH_WOLFE_WAVE','Wolfe Wave tăng'),('BEARISH_WOLFE_WAVE','Wolfe Wave giảm')]
HARMONIC = [
 ('AB_CD','AB=CD'),('GARTLEY','Gartley'),('BAT','Bat'),('BUTTERFLY','Butterfly'),
 ('CRAB','Crab'),('DEEP_CRAB','Deep Crab'),('SHARK','Shark'),('CYPHER','Cypher'),
 ('FIVE_ZERO','5-0'),('THREE_DRIVES','Three Drives')]
# These experimental classifiers are *not* production-ready, never used by D6/D7.
EXPERIMENTAL = {
 'BROADENING_TOP','BROADENING_BOTTOM','RIGHT_ANGLED_ASC_BROADENING',
 'RIGHT_ANGLED_DESC_BROADENING','ASC_BROADENING_WEDGE','DESC_BROADENING_WEDGE',
 'ASC_PRICE_CHANNEL','DESC_PRICE_CHANNEL','MEASURED_MOVE_UP','MEASURED_MOVE_DOWN',
  'V_TOP','V_BOTTOM','THREE_FALLING_PEAKS','THREE_RISING_VALLEYS',
  'DIAMOND_TOP','DIAMOND_BOTTOM',
  'COMPLEX_HS_TOP','COMPLEX_HS_BOTTOM',
  'ISLAND_TOP','ISLAND_BOTTOM',
  'INVERTED_CUP_HANDLE','HIGH_TIGHT_FLAG',
  'BUMP_RUN_TOP','BUMP_RUN_BOTTOM',
}
CATALOG = ([{'code':c,'name':n,'group':g,'stage':'S8 hiện có','engine':'D3 hiện có'} for c,n,g in CORE]
 + [{'code':c,'name':n,'group':g,'stage':'Mở rộng cổ điển',
     'engine':'Xem thử — chưa xác nhận' if c in EXPERIMENTAL else 'Nghiên cứu — chưa có thuật toán'} for c,n,g in ADDED]
 + [{'code':c,'name':n,'group':'Nâng cao','stage':'Nâng cao','engine':'Nghiên cứu — chưa có thuật toán'} for c,n in ADVANCED]
 + [{'code':c,'name':n,'group':'Harmonic','stage':'Harmonic','engine':'Nghiên cứu — chưa có thuật toán'} for c,n in HARMONIC])
assert len(CORE)==19 and len(ADDED)==24 and len(ADVANCED)==15 and len(HARMONIC)==10
assert len(CATALOG)==68 and len({r['code'] for r in CATALOG})==68


def _line(a,b,x):
    return a['price']+(b['price']-a['price'])*(x-a['idx'])/(b['idx']-a['idx'])


def _rate(a,b,mid):
    return (b['price']-a['price'])/(b['idx']-a['idx'])/mid


def _base_pivot(p):
    return {'idx':int(p['idx']),'available':int(p['available']),
            'side':str(p['side']),'price':float(p['price'])}


def _valid_sequence(q, asof, min_span, max_span):
    if not all(p['available']<=asof for p in q):return False
    if any(p['price']<=0 or not math.isfinite(p['price']) for p in q):return False
    if any(b['idx']<=a['idx'] or b['idx']-a['idx']<3 for a,b in zip(q,q[1:])):return False
    span=q[-1]['idx']-q[0]['idx']
    return min_span<=span<=max_span



# S8 ISLAND GAP RESEARCH
def _island_candidates(highs, lows, closes, asof):
    """Research candidates from two non-overlapping price gaps."""
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float)

    n = len(c)
    if len(h) != n or len(l) != n:
        raise ValueError("Island OHLC length mismatch")

    # At least 20 prior bars, 2 island bars and 1 exit bar.
    if n < 23:
        return []

    if not (
        np.isfinite(h).all()
        and np.isfinite(l).all()
        and np.isfinite(c).all()
        and (l > 0).all()
        and (h >= l).all()
        and (h >= c).all()
        and (c >= l).all()
    ):
        raise ValueError("Invalid island OHLC input")

    result = []
    gap = .008
    last_observed = min(int(asof), n-1)

    for a in range(20, last_observed-1):
        # Island lasts 2-6 sessions.
        for b in range(a+1, min(a+5, last_observed-1)+1):
            exit_idx = b+1

            island_low = float(l[a:b+1].min())
            island_high = float(h[a:b+1].max())

            prior = float(c[a-1]/c[a-20]-1)

            top = (
                prior >= .06
                and island_low > float(h[a-1])*(1+gap)
                and island_low > float(h[exit_idx])*(1+gap)
            )

            bottom = (
                prior <= -.06
                and island_high < float(l[a-1])*(1-gap)
                and island_high < float(l[exit_idx])*(1-gap)
            )

            if not (top or bottom):
                continue

            code = "ISLAND_TOP" if top else "ISLAND_BOTTOM"

            result.append({
                "code": code,
                "start_idx": a,
                "end_idx": b,
                "available_idx": exit_idx,
                "status": "CANDIDATE_RESEARCH",
                "prior_trend_pct": round(prior*100, 2),
                "island_sessions": b-a+1,
                "anchors": [
                    dict(index=a, price=float(c[a]),
                         role="ISLAND_START", label="Island start"),
                    dict(index=b, price=float(c[b]),
                         role="ISLAND_END", label="Island end"),
                    dict(index=exit_idx, price=float(c[exit_idx]),
                         role="EXIT_GAP", label="Exit gap")
                ],
                "note": (
                    "Two-gap island candidate; research only. "
                    "Corporate-action gaps not yet filtered."
                )
            })

            # Avoid multiple lengths for the same island start.
            break


    # S8 ISLAND QUALITY FILTER V1
    # Suppress extreme-gap candidates pending corporate-action review.
    # Deduplicate same-pattern intervals by earliest recognition date.
    clean = []

    for event in result:
        a = event["start_idx"]
        b = event["end_idx"]
        t = event["available_idx"]

        island_low = float(np.min(l[a:b+1]))
        island_high = float(np.max(h[a:b+1]))

        if event["code"] == "ISLAND_TOP":
            entry_gap = (island_low-h[a-1])/h[a-1]
            exit_gap = (island_low-h[t])/h[t]
        else:
            entry_gap = (l[a-1]-island_high)/l[a-1]
            exit_gap = (l[t]-island_high)/l[t]

        if not (
            math.isfinite(entry_gap)
            and math.isfinite(exit_gap)
            and 0 < entry_gap < .15
            and 0 < exit_gap < .15
        ):
            continue

        clean.append(event)

    clean.sort(
        key=lambda e: (
            e["available_idx"],
            e["start_idx"],
            e["end_idx"],
            e["code"]
        )
    )

    accepted = []

    for event in clean:
        same_pattern_overlap = any(
            previous["code"] == event["code"]
            and event["start_idx"] <= previous["available_idx"]
            and previous["start_idx"] <= event["available_idx"]
            for previous in accepted
        )

        if not same_pattern_overlap:
            accepted.append(event)

    return accepted



# S8 CUP AND TIGHT FLAG RESEARCH V1
def _cup_tight_flag_candidates(closes, highs, lows, asof):
    """Research-only rolling formations, recognized with observed bars."""
    c = np.asarray(closes, dtype=float)
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)

    if len(c) != len(h) or len(c) != len(l):
        raise ValueError("Rolling OHLC length mismatch")

    n = len(c)
    if n < 101:
        return []

    if not (
        np.isfinite(c).all() and
        np.isfinite(h).all() and
        np.isfinite(l).all() and
        (l > 0).all() and
        (h >= c).all() and
        (c >= l).all()
    ):
        raise ValueError("Invalid OHLC input")

    out = []
    last = {}
    limit = min(n-1, int(asof))

    for t in range(100, limit+1):

        # Inverted cup: rounded arch over 69 bars followed by
        # a shallow, upward-sloping 11-bar handle.
        start = t-79
        cup = c[start:t-10]
        handle = c[t-10:t+1]

        if len(cup) == 69 and len(handle) == 11:
            prior = c[start-1]/c[start-20]-1

            left = float(cup[:10].mean())
            right = float(cup[-10:].mean())
            center = float(cup[28:41].mean())
            rim = (left+right)/2

            if (
                prior <= -.06
                and abs(left-right)/rim <= .07
                and .12 <= (center-rim)/rim <= .45
                and center > max(left,right)
            ):
                x = np.linspace(-1,1,len(cup))
                coef = np.polyfit(x,cup,2)
                fit = np.polyval(coef,x)
                ss_total = float(np.sum((cup-cup.mean())**2))
                r2 = (
                    1-float(np.sum((cup-fit)**2))/ss_total
                    if ss_total > 0 else 0
                )

                handle_start = float(handle[0])
                handle_end = float(handle[-1])
                handle_high = float(handle.max())

                handle_rise = (handle_end-handle_start)/rim
                handle_depth = (handle_high-rim)/rim

                if (
                    coef[0] < 0
                    and r2 >= .75
                    and .015 <= handle_rise <= .10
                    and 0 <= handle_depth <= .12
                    and handle_high < center*.95
                    and t-last.get("INVERTED_CUP_HANDLE",-500) >= 40
                ):
                    kind = "INVERTED_CUP_HANDLE"
                    last[kind] = t

                    out.append({
                        "code":kind,
                        "start_idx":start,
                        "end_idx":t,
                        "available_idx":t,
                        "status":"CANDIDATE_RESEARCH",
                        "curve_r2":round(r2,3),
                        "cup_height_pct":round((center-rim)/rim*100,2),
                        "handle_rise_pct":round(handle_rise*100,2),
                        "anchors":[
                            dict(index=start,price=left,
                                 role="LEFT_RIM",label="Left rim"),
                            dict(index=start+34,price=center,
                                 role="CUP_PEAK",label="Rounded peak"),
                            dict(index=t-10,price=right,
                                 role="RIGHT_RIM",label="Right rim"),
                            dict(index=t,price=handle_end,
                                 role="HANDLE",label="Handle")
                        ],
                        "note":"Rounded inverted cup candidate; downward breakout not confirmed."
                    })

        # High Tight Flag: sharp 24-bar impulse followed by
        # 17 bars of bounded consolidation/pullback.
        impulse_start = t-40
        impulse = c[impulse_start:t-16]
        flag = c[t-16:t+1]

        if len(impulse) != 24 or len(flag) != 17:
            continue

        base = float(impulse[0])
        peak = float(np.max(impulse))
        flag_start = float(flag[0])
        flag_last = float(flag[-1])

        if base <= 0 or peak <= 0:
            continue

        advance = peak/base-1
        pullback = (peak-float(np.min(flag)))/peak
        daily = impulse[1:]/impulse[:-1]-1

        if not (
            advance >= .75
            and .03 <= pullback <= .25
            and flag_last >= peak*.75
            and float(np.max(flag)) <= peak*1.055
            and flag_last < flag_start
            and float(np.max(daily)) <= .20
        ):
            continue

        # Impulse peak must be near the end of the impulse.
        peak_at = int(np.argmax(impulse))
        if peak_at < len(impulse)-7:
            continue

        # Avoid clusters from the same continuous flag.
        kind = "HIGH_TIGHT_FLAG"
        if t-last.get(kind,-500) < 30:
            continue

        last[kind] = t

        out.append({
            "code":kind,
            "start_idx":impulse_start,
            "end_idx":t,
            "available_idx":t,
            "status":"CANDIDATE_RESEARCH",
            "advance_pct":round(advance*100,2),
            "pullback_pct":round(pullback*100,2),
            "anchors":[
                dict(index=impulse_start,price=base,
                     role="IMPULSE_START",label="Impulse start"),
                dict(index=impulse_start+peak_at,price=peak,
                     role="IMPULSE_PEAK",label="Impulse peak"),
                dict(index=t,price=flag_last,
                     role="FLAG_END",label="Flag end")
            ],
            "note":"High tight flag candidate; volume and breakout not validated."
        })

    return out



# S8 BUMP AND RUN RESEARCH V1
def _bump_run_candidates(closes, asof):
    """Lead-in trend, accelerated bump and observed trendline break."""
    c = np.asarray(closes, dtype=float)

    if c.ndim != 1:
        raise ValueError("Close prices must be one-dimensional")

    if len(c) < 62:
        return []

    if not np.isfinite(c).all() or np.any(c <= 0):
        raise ValueError("Invalid close prices")

    output = []
    last_seen = {}
    limit = min(int(asof), len(c)-1)

    for t in range(61, limit+1):
        start = t-61
        window = c[start:t+1]

        # Fixed 62-bar observation window:
        # 24 lead-in, 20 bump, 18 reversal/run bars.
        lead = window[:24]
        bump = window[24:44]
        run = window[44:62]

        x = np.arange(24, dtype=float)
        slope, intercept = np.polyfit(x, lead, 1)

        lead_fit = slope*x + intercept

        total = float(np.sum((lead-lead.mean())**2))
        if total <= 0:
            continue

        residual = float(np.sum((lead-lead_fit)**2))
        r2 = 1.0-residual/total

        normalized_slope = slope/float(lead.mean())

        if r2 < .85:
            continue

        if not (.0015 <= abs(normalized_slope) <= .015):
            continue

        x_all = np.arange(62, dtype=float)
        baseline = slope*x_all+intercept

        if np.any(baseline <= 0):
            continue

        bump_line = baseline[24:44]
        run_line = baseline[44:62]

        # Require a sustained price acceleration rather than a
        # single unusually large closing-price observation.
        if slope > 0:
            kind = "BUMP_RUN_TOP"

            excursion = bump/bump_line-1.0

            acceleration = (
                float(np.max(excursion)) >= .12
                and int(np.sum(excursion >= .07)) >= 3
            )

            peak = float(np.max(bump))
            reversal = (peak-float(run[-1]))/peak

            # Recognition only after the first observable
            # downside break of the projected lead-in line.
            crossed = (
                float(c[t-1]) >= baseline[-2]*.995
                and float(c[t]) < baseline[-1]*.995
            )

            structure = (
                reversal >= .12
                and float(run[0]) > run_line[0]
            )

            bump_idx = start+24+int(np.argmax(bump))
            extreme = peak

        else:
            kind = "BUMP_RUN_BOTTOM"

            excursion = 1.0-bump/bump_line

            acceleration = (
                float(np.max(excursion)) >= .12
                and int(np.sum(excursion >= .07)) >= 3
            )

            trough = float(np.min(bump))
            reversal = (float(run[-1])-trough)/trough

            crossed = (
                float(c[t-1]) <= baseline[-2]*1.005
                and float(c[t]) > baseline[-1]*1.005
            )

            structure = (
                reversal >= .12
                and float(run[0]) < run_line[0]
            )

            bump_idx = start+24+int(np.argmin(bump))
            extreme = trough

        if not (acceleration and structure and crossed):
            continue

        # Prevent nearby repeated events from the same formation.
        if t-last_seen.get(kind, -500) < 30:
            continue

        last_seen[kind] = t

        output.append({
            "code": kind,
            "start_idx": start,
            "end_idx": t,
            "available_idx": t,
            "status": "CANDIDATE_RESEARCH",
            "lead_in_r2": round(r2, 3),
            "lead_in_slope_pct_per_bar": round(
                normalized_slope*100, 3
            ),
            "bump_excursion_pct": round(
                float(np.max(excursion))*100, 2
            ),
            "reversal_pct": round(reversal*100, 2),
            "anchors": [
                dict(index=start, price=float(c[start]),
                     role="LEAD_START", label="Lead-in start"),
                dict(index=start+23, price=float(c[start+23]),
                     role="LEAD_END", label="Lead-in end"),
                dict(index=bump_idx, price=float(extreme),
                     role="BUMP_EXTREME", label="Bump extreme"),
                dict(index=t, price=float(c[t]),
                     role="TRENDLINE_BREAK", label="Trendline break"),
            ],
            "note": (
                "Lead-in regression, sustained acceleration and "
                "closing-price trendline break. Research only; "
                "breakout quality and corporate actions unvalidated."
            )
        })

    return output


def detect_candidates_from_pivots(pivots, asof, *, closes=None, min_span=14, max_span=250, highs=None, lows=None):
    # Preserve input OHLC arrays before pivot-local assignments.
    ohlc_highs = highs
    ohlc_lows = lows
    """Preview only. Each candidate's recognition_date is no earlier than pivot confirmation.

    The detector uses 4 or 6 alternating, confirmed pivots. No future bars are read.
    Four-pivot broadening structures are extremely preliminary; no breakout claim.
    """
    ps=sorted((_base_pivot(p) for p in pivots if p['side'] in ('HIGH','LOW')),
              key=lambda z:(z['idx'],z['available']))
    output={}
    for end in range(3,len(ps)):
        q=ps[end-3:end+1]
        if not _valid_sequence(q,asof,min_span,max_span):continue
        hs=[z for z in q if z['side']=='HIGH']; ls=[z for z in q if z['side']=='LOW']
        if len(hs)!=2 or len(ls)!=2:continue
        if any(a['side']==b['side'] for a,b in zip(q,q[1:])):continue
        mid=float(np.mean([z['price'] for z in q]))
        if mid<=0:continue
        hu=_rate(*hs,mid);ld=_rate(*ls,mid)
        left=q[0]['idx'];right=q[-1]['idx']
        w0=_line(*hs,left)-_line(*ls,left)
        w1=_line(*hs,right)-_line(*ls,right)
        if min(w0,w1)<=0 or not(.025<=w0/mid<=.55 and .025<=w1/mid<=.55):continue
        kind=None
        # Normalized price slope per bar. Margins are research starting points.
        flat=.00085; slope_min=.0013
        wide=w1>w0*1.18
        parallel=abs(hu-ld)<.0008 and abs(w1-w0)/w0<.2
        if wide:
            if hu>slope_min and ld<-slope_min and closes is not None and left>=20:
                # Context, not first-pivot parity, determines candidate top/bottom.
                prev=float(closes[left-1])/float(closes[left-20])-1 if float(closes[left-20])>0 else 0
                if prev>=.04:kind='BROADENING_TOP'
                elif prev<=-.04:kind='BROADENING_BOTTOM'
            elif hu>slope_min and abs(ld)<flat:
                kind='RIGHT_ANGLED_ASC_BROADENING'
            elif abs(hu)<flat and ld<-slope_min:
                kind='RIGHT_ANGLED_DESC_BROADENING'
            elif hu>slope_min and ld>slope_min and hu>ld+flat:
                kind='ASC_BROADENING_WEDGE'
            elif hu<-slope_min and ld<-slope_min and hu>ld+flat:
                kind='DESC_BROADENING_WEDGE'
        elif parallel and abs(hu)>slope_min:
            kind='ASC_PRICE_CHANNEL' if hu>0 else 'DESC_PRICE_CHANNEL'
        if kind:
            available=max(p['available'] for p in q)
            key=(kind,q[-1]['idx'])
            output[key]={'code':kind,'start_idx':left,'end_idx':right,
                'available_idx':available,'status':'CANDIDATE_RESEARCH',
                'upper_points':[[h['idx'],h['price']] for h in hs],
                'lower_points':[[l['idx'],l['price']] for l in ls],
                'anchors':[dict(index=p['idx'],price=p['price'],role=p['side'],
                                label=('Đỉnh' if p['side']=='HIGH' else 'Đáy')) for p in q],
                'slope_upper':round(hu,6),'slope_lower':round(ld,6),
                'note':'Ứng viên hình học; chưa kiểm tra đủ số lần chạm, xu hướng, phá vỡ hay hiệu quả.'}
    # Measured moves use 5 alternating points. This is descriptive geometry, not confirmed trend.
    for end in range(4,len(ps)):
        q=ps[end-4:end+1]
        if not _valid_sequence(q,asof,max(min_span,20),max_span):continue
        if any(a['side']==b['side'] for a,b in zip(q,q[1:])):continue
        if q[0]['side'] != q[2]['side'] or q[2]['side'] != q[4]['side']:continue
        # Two disjoint directional impulses q0->q1 and q2->q3, separated by corrections.
        # Bullish move: LOW-HIGH-LOW-HIGH-LOW; bearish symmetric.
        up=q[0]['side']=='LOW'
        m1=(q[1]['price']-q[0]['price']) if up else (q[0]['price']-q[1]['price'])
        m2=(q[3]['price']-q[2]['price']) if up else (q[2]['price']-q[3]['price'])
        mid=float(np.mean([p['price'] for p in q]));r=m2/m1 if m1>0 else 0
        if m1/mid<.06 or not (.72<=r<=1.32):continue
        if up and not (q[3]['price']>q[1]['price'] and q[2]['price']>q[0]['price']):continue
        if not up and not (q[3]['price']<q[1]['price'] and q[2]['price']<q[0]['price']):continue
        kind='MEASURED_MOVE_UP' if up else 'MEASURED_MOVE_DOWN'
        key=(kind,q[-1]['idx']);output[key]={
            'code':kind,'start_idx':q[0]['idx'],'end_idx':q[-1]['idx'],
            'available_idx':max(p['available'] for p in q),
            'status':'CANDIDATE_RESEARCH','ratio':round(r,3),
            'anchors':[dict(index=p['idx'],price=p['price'],role=p['side'],
                            label=f'Nhịp {i+1}') for i,p in enumerate(q)],
            'note':'Nhịp đo lường sơ bộ; KHÔNG dùng làm điểm vào lệnh.'}

    # S8 CLASSICAL EXPANSION: V AND THREE-SWING STRUCTURES
    # Experimental geometry only; pivots must already be confirmed.
    for end in range(2, len(ps)):
        q = ps[end-2:end+1]
        if not _valid_sequence(q, asof, min_span, max_span):
            continue

        seq = ''.join('H' if z['side']=='HIGH' else 'L' for z in q)
        if seq not in ('LHL', 'HLH'):
            continue

        a, b, c = (z['price'] for z in q)
        n1 = q[1]['idx'] - q[0]['idx']
        n2 = q[2]['idx'] - q[1]['idx']

        if not (3 <= n1 <= 30 and 3 <= n2 <= 30):
            continue
        if not (0.35 <= n1/n2 <= 2.85):
            continue

        if seq == 'LHL':
            up = (b-a)/a
            down = (b-c)/b
            kind = 'V_TOP'
        else:
            down = (a-b)/a
            up = (c-b)/b
            kind = 'V_BOTTOM'

        if up < .10 or down < .10:
            continue

        key = (kind, q[-1]['idx'])
        output[key] = {
            'code': kind,
            'start_idx': q[0]['idx'],
            'end_idx': q[-1]['idx'],
            'available_idx': max(z['available'] for z in q),
            'status': 'CANDIDATE_RESEARCH',
            'rise_pct': round(up*100, 2),
            'fall_pct': round(down*100, 2),
            'anchors': [
                dict(index=z['idx'], price=z['price'],
                     role=z['side'],
                     label=('Dinh' if z['side']=='HIGH' else 'Day'))
                for z in q
            ],
            'note': 'V-shaped pivot structure; reversal not confirmed.'
        }

    for end in range(4, len(ps)):
        q = ps[end-4:end+1]
        if not _valid_sequence(q, asof, min_span, max_span):
            continue

        seq = ''.join('H' if z['side']=='HIGH' else 'L' for z in q)
        if seq not in ('HLHLH', 'LHLHL'):
            continue

        a, b, c, d, e = (z['price'] for z in q)

        if seq == 'HLHLH':
            valid = (a > c > e and b > d and (a-e)/a >= .055)
            kind = 'THREE_FALLING_PEAKS'
        else:
            valid = (a < c < e and b < d and (e-a)/a >= .055)
            kind = 'THREE_RISING_VALLEYS'

        if not valid:
            continue

        key = (kind, q[-1]['idx'])
        output[key] = {
            'code': kind,
            'start_idx': q[0]['idx'],
            'end_idx': q[-1]['idx'],
            'available_idx': max(z['available'] for z in q),
            'status': 'CANDIDATE_RESEARCH',
            'anchors': [
                dict(index=z['idx'], price=z['price'],
                     role=z['side'],
                     label=('Dinh' if z['side']=='HIGH' else 'Day'))
                for z in q
            ],
            'note': 'Ordered swing structure; breakout not validated.'
        }


    # S8 DIAMOND RESEARCH DETECTORS
    # Six confirmed alternating pivots. Widening then contraction.
    # No breakout claims and no reading closes after recognition.
    for end in range(5, len(ps)):
        q = ps[end-5:end+1]
        if not _valid_sequence(q, asof, max(min_span, 24), max_span):
            continue

        seq = ''.join('H' if z['side']=='HIGH' else 'L' for z in q)
        if seq not in ('HLHLHL', 'LHLHLH'):
            continue

        if any(
            b['idx'] - a['idx'] > 45
            for a, b in zip(q, q[1:])
        ):
            continue

        highs = [z for z in q if z['side']=='HIGH']
        lows = [z for z in q if z['side']=='LOW']

        h1, h2, h3 = (z['price'] for z in highs)
        l1, l2, l3 = (z['price'] for z in lows)
        mid = sum(z['price'] for z in q) / 6.0

        if mid <= 0:
            continue

        # Expanding first, then contracting on both boundaries.
        if not (h2 > h1 and h2 > h3 and l2 < l1 and l2 < l3):
            continue

        if min(
            (h2-h1)/mid,
            (h2-h3)/mid,
            (l1-l2)/mid,
            (l3-l2)/mid,
        ) < .025:
            continue

        width_start = h1-l1
        width_middle = h2-l2
        width_end = h3-l3

        if min(width_start, width_middle, width_end) <= 0:
            continue

        if not (
            width_middle >= width_start*1.30
            and width_end <= width_middle*.85
        ):
            continue

        left = q[0]['idx']
        if closes is None or left < 20 or len(closes) <= left:
            continue

        prior = float(closes[left-1])
        base = float(closes[left-20])
        if not (math.isfinite(prior) and math.isfinite(base) and base > 0):
            continue

        prior_return = prior/base - 1

        if prior_return >= .06:
            kind = 'DIAMOND_TOP'
        elif prior_return <= -.06:
            kind = 'DIAMOND_BOTTOM'
        else:
            continue

        available = max(z['available'] for z in q)
        key = (kind, q[-1]['idx'])

        output[key] = {
            'code': kind,
            'start_idx': left,
            'end_idx': q[-1]['idx'],
            'available_idx': available,
            'status': 'CANDIDATE_RESEARCH',
            'prior_trend_pct': round(prior_return*100, 2),
            'width_expansion': round(width_middle/width_start, 3),
            'width_contraction': round(width_end/width_middle, 3),
            'anchors': [
                dict(index=z['idx'], price=z['price'],
                     role=z['side'],
                     label=('Dinh' if z['side']=='HIGH' else 'Day'))
                for z in q
            ],
            'note': 'Six-pivot diamond geometry candidate; breakout and predictive validity untested.'
        }


    # S8 COMPLEX HEAD SHOULDERS RESEARCH DETECTORS
    # Five shoulder/head extrema, four intervening neckline extrema.
    # Uses nine confirmed alternating pivots, never future information.
    for end in range(8, len(ps)):
        q = ps[end-8:end+1]
        if not _valid_sequence(q, asof, max(min_span, 48), max_span):
            continue

        seq = ''.join('H' if z['side']=='HIGH' else 'L' for z in q)
        if seq not in ('HLHLHLHLH', 'LHLHLHLHL'):
            continue

        gaps = [b['idx']-a['idx'] for a,b in zip(q,q[1:])]
        if any(g > 35 for g in gaps):
            continue

        extrema = [q[i]['price'] for i in (0,2,4,6,8)]
        neck = [q[i]['price'] for i in (1,3,5,7)]
        head = extrema[2]
        shoulders = [extrema[i] for i in (0,1,3,4)]
        avg_shoulder = sum(shoulders)/4
        avg_neck = sum(neck)/4

        if min(extrema+neck) <= 0:
            continue
        if (max(neck)-min(neck))/avg_neck > .085:
            continue
        if (max(shoulders)-min(shoulders))/avg_shoulder > .105:
            continue

        if seq == 'HLHLHLHLH':
            if not (head > max(shoulders)*1.055):
                continue
            if min(shoulders) <= max(neck)*1.035:
                continue
            kind = 'COMPLEX_HS_TOP'
        else:
            if not (head < min(shoulders)*.945):
                continue
            if max(shoulders) >= min(neck)*.965:
                continue
            kind = 'COMPLEX_HS_BOTTOM'

        # The central head should sit near the temporal center.
        span = q[-1]['idx']-q[0]['idx']
        left_part = q[4]['idx']-q[0]['idx']
        if not (.30 <= left_part/span <= .70):
            continue

        left = q[0]['idx']
        if closes is None or left < 20 or len(closes) <= left:
            continue

        before = float(closes[left-20])
        recent = float(closes[left-1])
        if not (
            math.isfinite(before) and math.isfinite(recent)
            and before > 0
        ):
            continue

        prior_return = recent/before-1
        if kind == 'COMPLEX_HS_TOP' and prior_return < .06:
            continue
        if kind == 'COMPLEX_HS_BOTTOM' and prior_return > -.06:
            continue

        available = max(z['available'] for z in q)
        output[(kind, q[-1]['idx'])] = {
            'code':kind,
            'start_idx':left,
            'end_idx':q[-1]['idx'],
            'available_idx':available,
            'status':'CANDIDATE_RESEARCH',
            'prior_trend_pct':round(prior_return*100,2),
            'head_price':round(head,4),
            'neckline_estimate':round(avg_neck,4),
            'anchors':[
                dict(index=z['idx'],price=z['price'],role=z['side'],
                     label=('Head' if i==4 else
                            'Shoulder' if i%2==0 else 'Neckline'))
                for i,z in enumerate(q)
            ],
            'note':'Complex shoulders candidate; neckline breakout not tested.'
        }


    if highs is not None and lows is not None and closes is not None:
        for event in _island_candidates(ohlc_highs, ohlc_lows, closes, asof):
            output[(event["code"], event["end_idx"])] = event


    if closes is not None and highs is not None and lows is not None:
        for event in _cup_tight_flag_candidates(
            closes, ohlc_highs, ohlc_lows, asof
        ):
            output[(event["code"], event["end_idx"])] = event


    if closes is not None:
        for event in _bump_run_candidates(closes, asof):
            output[(event["code"], event["end_idx"])] = event

    return sorted(output.values(),key=lambda r:(r['available_idx'],r['code']))



# S8 RESEARCH PREVIEW DEDUP V1
def deduplicate_research_candidates(events):
    """Keep earliest recognized overlapping event per pattern."""
    ordered = sorted(
        events,
        key=lambda e: (
            e["available_idx"],
            e["start_idx"],
            e["end_idx"],
            e["code"]
        )
    )

    accepted = []
    last_by_code = {}

    for event in ordered:
        code = event["code"]
        a = int(event["start_idx"])
        b = int(event["end_idx"])
        t = int(event["available_idx"])

        if not (0 <= a <= b <= t):
            raise ValueError("Invalid research event timing")

        previous = last_by_code.get(code)

        if previous is not None:
            # Overlap of [start_idx, recognition_idx].
            if a <= previous["available_idx"]:
                continue

        accepted.append(event)
        last_by_code[code] = event

    return accepted



# S8 CORRELATED EVIDENCE ANNOTATION V1
def annotate_correlated_research_events(events, min_iou=.70):
    """
    Annotate possible shared geometric evidence.
    No event removal, no scoring, no trade recommendation.
    """
    if not (0 < min_iou <= 1):
        raise ValueError("Invalid IoU threshold")

    # Copy events so the original detector output stays unchanged.
    output = [
        dict(event, correlated_patterns=[])
        for event in events
    ]

    by_day = {}
    for i, event in enumerate(output):
        a = int(event["start_idx"])
        b = int(event["end_idx"])
        t = int(event["available_idx"])

        if not (0 <= a <= b <= t):
            raise ValueError("Invalid event timing")

        by_day.setdefault(t, []).append(i)

    for indices in by_day.values():
        for k, i in enumerate(indices):
            a = output[i]
            a0 = int(a["start_idx"])
            a1 = int(a["available_idx"])

            for j in indices[k+1:]:
                b = output[j]

                if a["code"] == b["code"]:
                    continue

                b0 = int(b["start_idx"])
                b1 = int(b["available_idx"])

                intersection = min(a1,b1)-max(a0,b0)+1

                if intersection <= 0:
                    continue

                union = max(a1,b1)-min(a0,b0)+1
                iou = intersection/union

                if iou >= min_iou:
                    output[i]["correlated_patterns"].append(
                        b["code"]
                    )
                    output[j]["correlated_patterns"].append(
                        a["code"]
                    )

    for event in output:
        event["correlated_patterns"] = sorted(
            set(event["correlated_patterns"])
        )
        event["correlated_evidence_review"] = bool(
            event["correlated_patterns"]
        )

    return output



# S8 EVIDENCE GROUP METADATA V1
def assign_research_evidence_groups(events, min_iou=.70):
    """Group same-day overlapping evidence; never modify signals."""
    if not 0 < min_iou <= 1:
        raise ValueError("Invalid evidence-group threshold")

    result = [dict(e) for e in events]
    n = len(result)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def merge(i, j):
        a, b = find(i), find(j)
        if a != b:
            parent[b] = a

    by_day = {}
    for i, e in enumerate(result):
        a = int(e["start_idx"])
        b = int(e["end_idx"])
        t = int(e["available_idx"])

        if not 0 <= a <= b <= t:
            raise ValueError("Invalid event timing")

        by_day.setdefault(t, []).append(i)

    for indices in by_day.values():
        for offset, i in enumerate(indices):
            a = result[i]
            a0 = int(a["start_idx"])
            a1 = int(a["available_idx"])

            for j in indices[offset+1:]:
                b = result[j]
                if a["code"] == b["code"]:
                    continue

                b0 = int(b["start_idx"])
                b1 = int(b["available_idx"])

                intersection = min(a1,b1)-max(a0,b0)+1
                if intersection <= 0:
                    continue

                union = max(a1,b1)-min(a0,b0)+1

                if intersection/union >= min_iou:
                    merge(i,j)

    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    for indices in groups.values():
        members = [result[i] for i in indices]
        codes = sorted({e["code"] for e in members})

        # Deterministic group identifier within each symbol.
        first = min(
            members,
            key=lambda e: (
                e["available_idx"],
                e["start_idx"],
                e["code"],
                e["end_idx"]
            )
        )

        group_id = (
            f"S8G_{first['available_idx']}_"
            f"{first['start_idx']}_{first['code']}"
        )

        for i in indices:
            result[i]["evidence_group_id"] = group_id
            result[i]["evidence_group_size"] = len(indices)
            result[i]["evidence_group_patterns"] = codes.copy()
            result[i]["evidence_group_shared"] = len(indices) > 1

    return result



# S8 DIRECTION METADATA V1
def annotate_research_direction_metadata(events):
    """
    Geometry only. No breakout detection or trade scoring.
    """
    geometry = {
        "ASC_PRICE_CHANNEL": "UP",
        "DESC_PRICE_CHANNEL": "DOWN",
        "ASC_BROADENING_WEDGE": "UP",
        "DESC_BROADENING_WEDGE": "DOWN",
        "MEASURED_MOVE_UP": "UP",
        "MEASURED_MOVE_DOWN": "DOWN",
        "THREE_RISING_VALLEYS": "UP",
        "THREE_FALLING_PEAKS": "DOWN"
    }

    output = []

    for event in events:
        e = dict(event)

        if e.get("status") != "CANDIDATE_RESEARCH":
            raise ValueError("Unexpected research status")

        direction = geometry.get(e["code"])

        e["structure_direction"] = direction
        e["breakout_direction"] = None
        e["expected_direction"] = None

        e["direction_basis"] = (
            "GEOMETRY_LABEL_ONLY"
            if direction is not None
            else "NOT_ESTABLISHED"
        )

        e["scoring_eligible"] = False

        output.append(e)

    return output



# S8 GEOMETRY QUALITY GATE V1
def evaluate_research_geometry(events):
    """
    Research-only geometry checks for all experimental S8 events.
    Never removes an event or enables trading.
    """
    import math

    boundary_codes = {
        "ASC_BROADENING_WEDGE",
        "DESC_BROADENING_WEDGE",
        "ASC_PRICE_CHANNEL",
        "DESC_PRICE_CHANNEL",
        "BROADENING_TOP",
        "BROADENING_BOTTOM",
        "RIGHT_ANGLED_ASC_BROADENING",
        "RIGHT_ANGLED_DESC_BROADENING",
    }
    v_codes = {"V_TOP", "V_BOTTOM"}
    three_codes = {
        "THREE_FALLING_PEAKS",
        "THREE_RISING_VALLEYS",
    }
    basic_codes = boundary_codes | v_codes | three_codes

    def line(points, t):
        try:
            (x1, p1), (x2, p2) = points
            x1, x2 = int(x1), int(x2)
            p1, p2 = float(p1), float(p2)
            if x2 <= x1 or min(p1, p2) <= 0:
                return None
            v = math.exp(
                math.log(p1)
                + (t-x1)/(x2-x1)
                * (math.log(p2)-math.log(p1))
            )
            return v if math.isfinite(v) else None
        except (TypeError, ValueError, OverflowError):
            return None

    result = []

    for original in events:
        e = dict(original)
        code = e["code"]
        flags = []
        checks = []

        if e.get("status") != "CANDIDATE_RESEARCH":
            flags.append("UNEXPECTED_STATUS")

        start = int(e["start_idx"])
        end = int(e["end_idx"])
        available = int(e["available_idx"])

        if not 0 <= start <= end <= available:
            flags.append("INVALID_TIMING")
        else:
            checks.append("TIMING_VALID")

        span = end-start+1
        e["geometry_span_bars"] = span

        # Screening heuristic, not a fitted threshold.
        if span < 10:
            flags.append("SHORT_FORMATION")
        else:
            checks.append("SPAN_CHECK")

        anchors = e.get("anchors") or []

        try:
            pts = [
                (
                    int(a["index"]),
                    float(a["price"]),
                    str(a.get("role", "")).upper()
                )
                for a in anchors
            ]

            valid = (
                len(pts) >= 2
                and all(
                    math.isfinite(p) and p > 0
                    and start <= x <= available
                    for x, p, _ in pts
                )
                and all(
                    pts[i][0] < pts[i+1][0]
                    for i in range(len(pts)-1)
                )
            )

            if not valid:
                flags.append("ANCHOR_GEOMETRY_REVIEW")
            else:
                checks.append("ANCHOR_ORDER_VALID")

                prices = [p for _, p, _ in pts]
                amplitude = max(prices)/min(prices)-1
                e["geometry_amplitude_pct"] = round(
                    amplitude*100, 3
                )

                if amplitude < .03:
                    flags.append("LOW_AMPLITUDE")
                else:
                    checks.append("AMPLITUDE_CHECK")

                if code in v_codes:
                    if len(pts) != 3:
                        flags.append("V_ANCHOR_COUNT")
                    else:
                        p0, p1, p2 = (
                            pts[0][1], pts[1][1], pts[2][1]
                        )
                        good = (
                            p1 > max(p0,p2)
                            if code == "V_TOP"
                            else p1 < min(p0,p2)
                        )
                        if good:
                            checks.append("V_EXTREME_VALID")
                        else:
                            flags.append("V_EXTREME_REVIEW")

                if code in three_codes:
                    target = (
                        "HIGH" if code == "THREE_FALLING_PEAKS"
                        else "LOW"
                    )
                    series = [
                        p for _, p, role in pts
                        if role == target
                    ]

                    if len(series) != 3:
                        flags.append("THREE_SWING_COUNT")
                    else:
                        good = (
                            series[0] > series[1] > series[2]
                            if target == "HIGH"
                            else series[0] < series[1] < series[2]
                        )
                        if good:
                            checks.append("THREE_SWING_ORDER")
                        else:
                            flags.append("THREE_SWING_REVIEW")

        except (KeyError, TypeError, ValueError):
            flags.append("INVALID_ANCHOR_DATA")

        if code in boundary_codes:
            upper = e.get("upper_points")
            lower = e.get("lower_points")

            if not upper or not lower:
                flags.append("MISSING_BOUNDARY")
            else:
                try:
                    xs = [
                        int(p[0]) for p in upper + lower
                    ]
                    first = max(
                        int(upper[0][0]),
                        int(lower[0][0])
                    )
                    last = max(xs)

                    u0 = line(upper, first)
                    l0 = line(lower, first)
                    u1 = line(upper, last)
                    l1 = line(lower, last)

                    if (
                        any(x is None for x in
                            (u0,l0,u1,l1))
                        or u0 <= l0
                        or u1 <= l1
                    ):
                        flags.append("BOUNDARY_GEOMETRY_REVIEW")
                    else:
                        checks.append("BOUNDARIES_VALID")
                        w0 = (u0-l0)/((u0+l0)/2)
                        w1 = (u1-l1)/((u1+l1)/2)

                        e["geometry_width_start_pct"] = round(
                            w0*100, 3
                        )
                        e["geometry_width_end_pct"] = round(
                            w1*100, 3
                        )

                        if code in {
                            "BROADENING_TOP",
                            "BROADENING_BOTTOM",
                        } and w1 <= w0:
                            flags.append(
                                "WIDTH_EXPANSION_REVIEW"
                            )

                        if code == "ASC_PRICE_CHANNEL":
                            if (
                                float(upper[1][1])
                                <= float(upper[0][1])
                                or float(lower[1][1])
                                <= float(lower[0][1])
                            ):
                                flags.append("CHANNEL_SLOPE_REVIEW")

                        if code == "DESC_PRICE_CHANNEL":
                            if (
                                float(upper[1][1])
                                >= float(upper[0][1])
                                or float(lower[1][1])
                                >= float(lower[0][1])
                            ):
                                flags.append("CHANNEL_SLOPE_REVIEW")

                except (TypeError, ValueError, IndexError):
                    flags.append("INVALID_BOUNDARY_DATA")

        if code not in basic_codes:
            status = "SPECIALIZED_REVIEW_PENDING"
            # These patterns require their own validation rules.
            # Basic anchor checks still remain visible.
        elif flags:
            status = "REVIEW_REQUIRED"
        else:
            status = "BASIC_CHECK_PASS"

        e["geometry_quality_status"] = status
        e["geometry_quality_flags"] = sorted(set(flags))
        e["geometry_checks_passed"] = sorted(set(checks))
        e["geometry_specialized_validation"] = (
            "PENDING" if code not in basic_codes
            else "BASIC_ONLY"
        )

        # Never promote a research event to a trading signal.
        e["scoring_eligible"] = False

        result.append(e)

    return result



# S8 GEOMETRY QUALITY GATE V2
def evaluate_research_geometry_v2(events):
    """
    Exploratory, family-specific geometry screening.
    Cutoffs are unvalidated research heuristics.
    Never removes events or enables scoring.
    """
    import math

    v_codes = {"V_TOP", "V_BOTTOM"}
    three_codes = {
        "THREE_FALLING_PEAKS", "THREE_RISING_VALLEYS"
    }
    measured_codes = {
        "MEASURED_MOVE_UP", "MEASURED_MOVE_DOWN"
    }
    channels = {
        "ASC_PRICE_CHANNEL", "DESC_PRICE_CHANNEL"
    }
    wedges = {
        "ASC_BROADENING_WEDGE", "DESC_BROADENING_WEDGE"
    }
    broadening = {
        "BROADENING_TOP", "BROADENING_BOTTOM"
    }
    angled = {
        "RIGHT_ANGLED_ASC_BROADENING",
        "RIGHT_ANGLED_DESC_BROADENING"
    }

    supported = (
        v_codes | three_codes | measured_codes
        | channels | wedges | broadening | angled
    )

    output = []

    for original in events:
        e = dict(original)
        code = e["code"]
        flags = set(e.get("geometry_quality_flags", []))
        passed = set(e.get("geometry_checks_passed", []))

        # Island formations normally last only 2-5 sessions.
        # A universal minimum of 10 bars is inappropriate.
        if code in {"ISLAND_TOP", "ISLAND_BOTTOM"}:
            flags.discard("SHORT_FORMATION")
            passed.add("ISLAND_SHORT_SPAN_ALLOWED")

        anchors = sorted(
            e.get("anchors", []),
            key=lambda a: int(a["index"])
        )

        try:
            pts = [
                (
                    int(a["index"]),
                    float(a["price"]),
                    str(a.get("role", "")).upper()
                )
                for a in anchors
            ]

            gaps = [
                pts[i+1][0]-pts[i][0]
                for i in range(len(pts)-1)
            ]

            if gaps and min(gaps) < 3:
                if code not in {
                    "ISLAND_TOP", "ISLAND_BOTTOM"
                }:
                    flags.add("PIVOTS_TOO_CLOSE_V2")

            if code in v_codes:
                if len(pts) != 3:
                    flags.add("V_ANCHOR_COUNT_V2")
                else:
                    a, b, c = pts
                    left = b[0]-a[0]
                    right = c[0]-b[0]

                    if min(left, right) <= 0:
                        flags.add("V_TIMING_INVALID_V2")
                    else:
                        time_ratio = min(left,right)/max(left,right)
                        e["geometry_v_time_symmetry"] = round(
                            time_ratio,4
                        )
                        if time_ratio < .40:
                            flags.add("V_TIME_ASYMMETRY_V2")
                        else:
                            passed.add("V_TIME_SYMMETRY_V2")

                    leg1 = abs(b[1]/a[1]-1)
                    leg2 = abs(c[1]/b[1]-1)

                    if max(leg1,leg2) <= 0:
                        flags.add("V_LEG_INVALID_V2")
                    else:
                        leg_ratio = min(leg1,leg2)/max(leg1,leg2)
                        e["geometry_v_leg_symmetry"] = round(
                            leg_ratio,4
                        )
                        if leg_ratio < .40:
                            flags.add("V_LEG_ASYMMETRY_V2")
                        else:
                            passed.add("V_LEG_SYMMETRY_V2")

            if code in three_codes:
                target = (
                    "HIGH" if code == "THREE_FALLING_PEAKS"
                    else "LOW"
                )
                swing = [
                    (x,p) for x,p,role in pts if role == target
                ]
                if len(swing) != 3:
                    flags.add("THREE_SWING_COUNT_V2")
                else:
                    intervals = [
                        swing[i+1][0]-swing[i][0]
                        for i in (0,1)
                    ]
                    if min(intervals) <= 0:
                        flags.add("THREE_SWING_TIMING_V2")
                    else:
                        balance = (
                            min(intervals)/max(intervals)
                        )
                        e["geometry_three_spacing"] = round(
                            balance,4
                        )
                        if balance < .30:
                            flags.add("THREE_SPACING_REVIEW_V2")
                        else:
                            passed.add("THREE_SPACING_V2")

            if code in measured_codes:
                ratio = e.get("ratio")

                if ratio is None or not math.isfinite(float(ratio)):
                    flags.add("MEASURED_RATIO_MISSING_V2")
                else:
                    r = float(ratio)
                    e["geometry_measured_ratio_v2"] = r

                    if .75 <= r <= 1.25:
                        passed.add("MEASURED_RATIO_V2")
                    else:
                        flags.add("MEASURED_RATIO_OUTLIER_V2")

                if len(pts) != 5:
                    flags.add("MEASURED_ANCHOR_COUNT_V2")

            if code in (
                channels | wedges | broadening | angled
            ):
                w0 = e.get("geometry_width_start_pct")
                w1 = e.get("geometry_width_end_pct")

                if (
                    w0 is None or w1 is None
                    or not math.isfinite(float(w0))
                    or not math.isfinite(float(w1))
                    or float(w0) <= 0
                ):
                    flags.add("WIDTH_METRIC_INVALID_V2")
                else:
                    ratio = float(w1)/float(w0)
                    e["geometry_width_ratio_v2"] = round(
                        ratio,4
                    )

                    if code in channels:
                        good = .80 <= ratio <= 1.25
                        flag = "CHANNEL_WIDTH_DRIFT_V2"
                    elif code in wedges:
                        good = ratio >= 1.10
                        flag = "WEDGE_WEAK_EXPANSION_V2"
                    elif code in broadening:
                        good = ratio >= 1.50
                        flag = "BROADENING_WEAK_EXPANSION_V2"
                    else:
                        good = ratio >= 1.20
                        flag = "ANGLED_WEAK_EXPANSION_V2"

                    if good:
                        passed.add("WIDTH_RATIO_V2")
                    else:
                        flags.add(flag)

        except (KeyError, TypeError, ValueError,
                ZeroDivisionError, OverflowError):
            flags.add("GEOMETRY_CALCULATION_ERROR_V2")

        if code not in supported:
            status = "SPECIALIZED_REVIEW_PENDING"
            specialized = "PENDING"
        elif flags:
            status = "REVIEW_REQUIRED"
            specialized = "HEURISTIC_V2"
        else:
            status = "BASIC_CHECK_PASS"
            specialized = "HEURISTIC_V2"

        e["geometry_quality_status"] = status
        e["geometry_quality_flags"] = sorted(flags)
        e["geometry_checks_passed"] = sorted(passed)
        e["geometry_specialized_validation"] = specialized
        e["geometry_quality_version"] = "V2_RESEARCH"

        # Research must never enter the live trading score.
        e["scoring_eligible"] = False
        output.append(e)

    return output


# S8 SPECIALIZED GEOMETRY V3
def evaluate_research_geometry_v3(events):
    """
    Structural validation for specialized S8 patterns.
    Research-only. No event deletion, ranking or trading.
    """
    import math

    bump = {"BUMP_RUN_TOP", "BUMP_RUN_BOTTOM"}
    diamond = {"DIAMOND_TOP", "DIAMOND_BOTTOM"}
    island = {"ISLAND_TOP", "ISLAND_BOTTOM"}

    supported = (
        bump | diamond | island |
        {"HIGH_TIGHT_FLAG", "INVERTED_CUP_HANDLE"}
    )

    def finite_number(value):
        try:
            x = float(value)
            return x if math.isfinite(x) else None
        except (TypeError, ValueError, OverflowError):
            return None

    result = []

    for original in events:
        e = dict(original)
        code = e["code"]

        if code not in supported:
            result.append(e)
            continue

        flags = set(e.get("geometry_quality_flags", []))
        checks = set(e.get("geometry_checks_passed", []))

        anchors = e.get("anchors") or []

        try:
            points = [
                (
                    int(a["index"]),
                    finite_number(a["price"]),
                    str(a.get("role", "")).upper()
                )
                for a in anchors
            ]
        except (KeyError, TypeError, ValueError):
            points = []

        if (
            not points or
            any(p is None or p <= 0 for _, p, _ in points) or
            any(
                points[i][0] >= points[i+1][0]
                for i in range(len(points)-1)
            )
        ):
            flags.add("V3_INVALID_ANCHORS")
        else:
            roles = [x[2] for x in points]
            prices = [x[1] for x in points]

            if code in bump:
                expected = [
                    "LEAD_START", "LEAD_END",
                    "BUMP_EXTREME", "TRENDLINE_BREAK"
                ]

                if roles != expected:
                    flags.add("V3_BUMP_ROLES")
                else:
                    a, b, c, d = prices

                    if code == "BUMP_RUN_TOP":
                        valid_shape = a < b < c and d < c
                    else:
                        valid_shape = a > b > c and d > c

                    if valid_shape:
                        checks.add("V3_BUMP_SEQUENCE")
                    else:
                        flags.add("V3_BUMP_SEQUENCE")

                    lead_r2 = finite_number(
                        e.get("lead_in_r2")
                    )
                    excursion = finite_number(
                        e.get("bump_excursion_pct")
                    )
                    reversal = finite_number(
                        e.get("reversal_pct")
                    )
                    slope = finite_number(
                        e.get("lead_in_slope_pct_per_bar")
                    )

                    if lead_r2 is None or not 0 <= lead_r2 <= 1:
                        flags.add("V3_BUMP_R2_INVALID")
                    else:
                        checks.add("V3_BUMP_R2_VALID")

                    if excursion is None or excursion <= 0:
                        flags.add("V3_BUMP_EXCURSION_INVALID")
                    else:
                        checks.add("V3_BUMP_EXCURSION_VALID")

                    if reversal is None or reversal <= 0:
                        flags.add("V3_BUMP_REVERSAL_INVALID")
                    else:
                        checks.add("V3_BUMP_REVERSAL_VALID")

                    if slope is None:
                        flags.add("V3_BUMP_SLOPE_MISSING")
                    elif (
                        (code == "BUMP_RUN_TOP" and slope <= 0)
                        or
                        (code == "BUMP_RUN_BOTTOM" and slope >= 0)
                    ):
                        flags.add("V3_BUMP_SLOPE_DIRECTION")
                    else:
                        checks.add("V3_BUMP_SLOPE_DIRECTION")

            elif code in diamond:
                if len(points) != 6:
                    flags.add("V3_DIAMOND_ANCHOR_COUNT")
                else:
                    alternating = all(
                        roles[i] != roles[i+1]
                        for i in range(5)
                    )
                    valid_roles = all(
                        r in {"HIGH", "LOW"} for r in roles
                    )

                    if alternating and valid_roles:
                        checks.add("V3_DIAMOND_ALTERNATION")
                    else:
                        flags.add("V3_DIAMOND_ALTERNATION")

                    expansion = finite_number(
                        e.get("width_expansion")
                    )
                    contraction = finite_number(
                        e.get("width_contraction")
                    )

                    if (
                        expansion is None
                        or contraction is None
                        or expansion <= 0
                        or contraction <= 0
                    ):
                        flags.add("V3_DIAMOND_WIDTH_INVALID")
                    else:
                        checks.add("V3_DIAMOND_WIDTH_METRICS")

                    high_prices = [
                        p for _, p, r in points if r == "HIGH"
                    ]
                    low_prices = [
                        p for _, p, r in points if r == "LOW"
                    ]

                    if len(high_prices) == len(low_prices) == 3:
                        if all(
                            (
                                points[i][1] > points[i+1][1]
                                if points[i][2] == "HIGH"
                                else points[i][1] < points[i+1][1]
                            )
                            for i in range(5)
                        ):
                            checks.add("V3_DIAMOND_PRICE_ORDER")
                        else:
                            flags.add("V3_DIAMOND_PRICE_ORDER")

            elif code == "HIGH_TIGHT_FLAG":
                expected = [
                    "IMPULSE_START",
                    "IMPULSE_PEAK",
                    "FLAG_END"
                ]

                if roles != expected:
                    flags.add("V3_FLAG_ANCHOR_ROLES")
                else:
                    a, peak, end = prices

                    if not (a < peak and end < peak):
                        flags.add("V3_FLAG_IMPULSE")
                    else:
                        checks.add("V3_FLAG_IMPULSE")

                        retracement = (
                            (peak-end)/(peak-a)
                        )

                        e["geometry_v3_retracement"] = round(
                            retracement, 5
                        )

                        if not 0 < retracement < 1:
                            flags.add("V3_FLAG_RETRACEMENT_INVALID")
                        elif retracement > .50:
                            flags.add("V3_FLAG_DEEP_PULLBACK")
                        else:
                            checks.add("V3_FLAG_PULLBACK_CHECK")

                    advance = finite_number(
                        e.get("advance_pct")
                    )
                    pullback = finite_number(
                        e.get("pullback_pct")
                    )

                    if advance is None or pullback is None:
                        flags.add("V3_FLAG_METRICS_MISSING")
                    else:
                        checks.add("V3_FLAG_METRICS_PRESENT")

            elif code == "INVERTED_CUP_HANDLE":
                expected = [
                    "LEFT_RIM", "CUP_PEAK",
                    "RIGHT_RIM", "HANDLE"
                ]

                if roles != expected:
                    flags.add("V3_CUP_ANCHOR_ROLES")
                else:
                    left, peak, right, handle = prices

                    if peak > max(left, right):
                        checks.add("V3_CUP_PEAK_VALID")
                    else:
                        flags.add("V3_CUP_PEAK_INVALID")

                    rim_gap = abs(left/right-1)

                    e["geometry_v3_rim_gap"] = round(
                        rim_gap, 5
                    )

                    # Exploratory 15% rim difference threshold.
                    if rim_gap > .15:
                        flags.add("V3_CUP_RIM_IMBALANCE")
                    else:
                        checks.add("V3_CUP_RIM_BALANCE")

                    if handle > peak:
                        flags.add("V3_CUP_HANDLE_ABOVE_PEAK")
                    else:
                        checks.add("V3_CUP_HANDLE_LOCATION")

                    curve_r2 = finite_number(
                        e.get("curve_r2")
                    )
                    height = finite_number(
                        e.get("cup_height_pct")
                    )
                    handle_rise = finite_number(
                        e.get("handle_rise_pct")
                    )

                    if (
                        curve_r2 is None
                        or not 0 <= curve_r2 <= 1
                        or height is None
                        or height <= 0
                        or handle_rise is None
                    ):
                        flags.add("V3_CUP_METRICS_INVALID")
                    else:
                        checks.add("V3_CUP_METRICS_VALID")

            elif code in island:
                expected = [
                    "ISLAND_START",
                    "ISLAND_END",
                    "EXIT_GAP"
                ]

                if roles != expected:
                    flags.add("V3_ISLAND_ANCHOR_ROLES")
                else:
                    start, end, exit_gap = points

                    if (
                        start[0] < end[0]
                        and exit_gap[0] == end[0]+1
                    ):
                        checks.add("V3_ISLAND_TIMING")
                    else:
                        flags.add("V3_ISLAND_TIMING_INVALID")

                sessions = finite_number(
                    e.get("island_sessions")
                )
                if sessions is None or sessions < 1:
                    flags.add("V3_ISLAND_SESSIONS_INVALID")
                else:
                    checks.add("V3_ISLAND_SESSIONS")

        # Passing these checks does not establish
        # predictive or trading validity.
        if code in island:
            # Need actual OHLC gap and corporate action validation.
            status = "SPECIALIZED_REVIEW_PENDING"
            review = "OHLC_GAPS_AND_CORPORATE_ACTIONS"
        elif flags:
            status = "REVIEW_REQUIRED"
            review = "STRUCTURAL_FLAGS"
        else:
            status = "BASIC_CHECK_PASS"
            review = "STRUCTURE_ONLY"

        e["geometry_quality_status"] = status
        e["geometry_quality_flags"] = sorted(flags)
        e["geometry_checks_passed"] = sorted(checks)
        e["geometry_specialized_validation"] = review
        e["geometry_quality_version"] = "V3_RESEARCH"

        e["scoring_eligible"] = False
        result.append(e)

    return result


# S8 ISLAND QUALITY V3.3 FIXED
def annotate_island_quality_v33(events, bars, db, symbol):
    """
    Island OHLCV diagnostics, read-only.
    No detector changes and no trading promotion.
    """
    import sqlite3
    import math
    from pathlib import Path
    from statistics import median
    import pandas as pd
    import numpy as np

    island_codes = {"ISLAND_TOP", "ISLAND_BOTTOM"}

    if not any(e.get("code") in island_codes for e in events):
        return [dict(e) for e in events]

    # Load volume separately: preview's bars has no volume.
    with sqlite3.connect(
        f"file:{Path(db).resolve().as_posix()}?mode=ro",
        uri=True
    ) as con:
        ohlcv = pd.read_sql_query(
            "SELECT trading_date,open,high,low,close,volume "
            "FROM daily_bars WHERE symbol=? "
            "ORDER BY trading_date",
            con,
            params=(symbol,)
        )

    if len(ohlcv) != len(bars):
        raise ValueError(
            f"OHLCV timeline length mismatch: {symbol}"
        )

    if not np.allclose(
        ohlcv["close"].to_numpy(float),
        bars["close"].to_numpy(float),
        rtol=1e-8,
        atol=1e-8,
        equal_nan=False
    ):
        raise ValueError(
            f"OHLCV close mismatch: {symbol}"
        )

    result = []

    for original in events:
        e = dict(original)

        if e.get("code") not in island_codes:
            result.append(e)
            continue

        flags = []
        label = "DATA_REVIEW"
        entry_pct = None
        exit_pct = None
        volume_ratio = None

        try:
            anchors = e["anchors"]
            roles = [a.get("role") for a in anchors]

            if roles != [
                "ISLAND_START",
                "ISLAND_END",
                "EXIT_GAP"
            ]:
                raise ValueError("Invalid Island roles")

            start, end, exit_idx = [
                int(a["index"]) for a in anchors
            ]

            if not (
                1 <= start <= end
                and exit_idx == end + 1
                and exit_idx < len(ohlcv)
                and exit_idx <= int(e["available_idx"])
            ):
                raise ValueError("Invalid Island indices")

            prev = ohlcv.iloc[start-1]
            first = ohlcv.iloc[start]
            last = ohlcv.iloc[end]
            leaving = ohlcv.iloc[exit_idx]

            def positive(row, column):
                x = float(row[column])
                if not math.isfinite(x) or x <= 0:
                    raise ValueError(
                        f"Invalid {column}"
                    )
                return x

            if e["code"] == "ISLAND_BOTTOM":
                entry = (
                    positive(prev, "low")
                    - positive(first, "high")
                ) / positive(prev, "low")

                exit_gap = (
                    positive(leaving, "low")
                    - positive(last, "high")
                ) / positive(last, "high")
            else:
                entry = (
                    positive(first, "low")
                    - positive(prev, "high")
                ) / positive(prev, "high")

                exit_gap = (
                    positive(last, "low")
                    - positive(leaving, "high")
                ) / positive(last, "low")

            entry_pct = round(entry*100, 5)
            exit_pct = round(exit_gap*100, 5)

            if entry <= 0 or exit_gap <= 0:
                flags.append("GAP_NOT_CONFIRMED")

            prior_volumes = []

            for value in ohlcv["volume"].iloc[
                max(0, exit_idx-20):exit_idx
            ]:
                if pd.isna(value):
                    continue

                v = float(value)
                if math.isfinite(v) and v > 0:
                    prior_volumes.append(v)

            if len(prior_volumes) < 10:
                flags.append("VOLUME_BASELINE_MISSING")
            else:
                exit_volume = positive(
                    leaving, "volume"
                )
                volume_ratio = (
                    exit_volume / median(prior_volumes)
                )

                if volume_ratio < .10:
                    flags.append("EXTREMELY_LOW_VOLUME")

                if volume_ratio > 10:
                    flags.append("EXTREMELY_HIGH_VOLUME")

            for idx in (start, exit_idx):
                current = positive(
                    ohlcv.iloc[idx], "close"
                )
                previous = positive(
                    ohlcv.iloc[idx-1], "close"
                )

                if abs(current/previous-1) >= .15:
                    flags.append(
                        "LARGE_PRICE_CHANGE_REVIEW"
                    )
                    break

            if not flags:
                if (
                    min(entry, exit_gap) >= .01
                    and volume_ratio is not None
                    and volume_ratio >= 1.5
                ):
                    label = "GAP_VOLUME_SUPPORT"
                else:
                    label = "GAP_ONLY"

        except (
            ValueError, TypeError, KeyError,
            IndexError, OverflowError,
            ZeroDivisionError
        ):
            flags.append("ISLAND_DATA_ERROR")

        e["island_quality_label"] = label
        e["island_entry_gap_pct"] = entry_pct
        e["island_exit_gap_pct"] = exit_pct
        e["island_volume_ratio"] = (
            None if volume_ratio is None
            else round(volume_ratio, 5)
        )
        e["island_data_flags"] = sorted(set(flags))
        e["island_quality_version"] = "V3.3_RESEARCH"

        # Corporate actions not verified.
        # Keep research status and scoring disabled.
        e["scoring_eligible"] = False

        result.append(e)

    return result

def preview_symbol(db: str | Path,symbol:str,limit=200):
    """Only reads SSI-derived daily_bars and previously confirmed pivot_events."""
    path=Path(db).resolve()
    with sqlite3.connect(f'file:{path.as_posix()}?mode=ro',uri=True) as con:
        bars=pd.read_sql_query('SELECT trading_date,close,high,low FROM daily_bars WHERE symbol=? ORDER BY trading_date',con,params=(symbol,))
        if len(bars)<40:return {'symbol':symbol,'bars':len(bars),'candidates':[],'notice':'Chưa đủ dữ liệu.'}
        dt={str(v):i for i,v in enumerate(bars.trading_date)}
        rows=con.execute('SELECT pivot_date,confirmed_date,direction,price FROM pivot_events WHERE symbol=? ORDER BY pivot_date',(symbol,)).fetchall()
    pivots=[]
    for day,confirmed,side,price in rows:
        if str(day) not in dt or str(confirmed) not in dt or side not in ('HIGH','LOW'):continue
        if price is None or not math.isfinite(float(price)):continue
        pivots.append(dict(idx=dt[str(day)],available=dt[str(confirmed)],side=side,price=float(price)))
    events=detect_candidates_from_pivots(pivots,len(bars)-1,closes=bars.close.to_numpy(float),highs=bars.high.to_numpy(float),lows=bars.low.to_numpy(float))
    events = deduplicate_research_candidates(events)
    events = annotate_correlated_research_events(events)
    events = assign_research_evidence_groups(events)
    events = annotate_research_direction_metadata(events)
    # S8 PREVIEW TIMELINE INTEGRATION V1
    _s8_timeline_closes = (bars.close.to_numpy(float))
    events = research_crossing_timeline(
        events, _s8_timeline_closes,
        len(_s8_timeline_closes) - 1
    )
    events = evaluate_research_geometry(events)
    events = evaluate_research_geometry_v2(events)
    events = evaluate_research_geometry_v3(events)
    events = annotate_island_quality_v33(events, bars, db, symbol)
    # Present only events whose anchors and prices are observable at their own recognition dates.
    for e in events:
        e['start_date']=str(bars.trading_date.iloc[e['start_idx']]);e['end_date']=str(bars.trading_date.iloc[e['end_idx']]);e['available_date']=str(bars.trading_date.iloc[e['available_idx']])
    return {'symbol':symbol,'bars':len(bars),'candidates':events[-limit:],
            'notice':'Nghiên cứu hình học, không ghi D3 hoặc tạo khuyến nghị.'}


def main():
    p=argparse.ArgumentParser(description='SSI-only S8 read-only extended pattern preview')
    p.add_argument('--db',default='data/smartsignal.db')
    p.add_argument('--symbol',default='FPT')
    p.add_argument('--catalog',action='store_true')
    p.add_argument('--limit',type=int,default=15)
    args=p.parse_args()
    if args.catalog:
        print(json.dumps(CATALOG,ensure_ascii=False,indent=2));return
    result=preview_symbol(args.db,args.symbol,args.limit)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()



# S8 RESEARCH CROSSING TIMELINE V1
def research_crossing_timeline(
    events, closes, asof_idx,
    window=10, buffer=0.005, min_move=0.005
):
    """
    Research-only chronological boundary crossing.
    Never uses observations after asof_idx.
    Does not change trading eligibility.
    """
    import math

    if window < 0 or not 0 <= buffer < 1 or min_move < 0:
        raise ValueError("Invalid research parameters")

    if not 0 <= asof_idx < len(closes):
        raise ValueError("Invalid as-of index")

    def line(points, t):
        try:
            if len(points) != 2:
                return None
            (x1,p1),(x2,p2) = points
            x1,x2 = int(x1),int(x2)
            p1,p2 = float(p1),float(p2)

            if x2 <= x1 or min(p1,p2) <= 0:
                return None

            w = (t-x1)/(x2-x1)
            v = math.exp(
                math.log(p1)
                + w*(math.log(p2)-math.log(p1))
            )
            return v if math.isfinite(v) else None
        except (TypeError,ValueError,OverflowError):
            return None

    output = []

    for original in events:
        e = dict(original)
        start = int(e["available_idx"])

        # Do not reveal events unavailable at this cutoff.
        if start > asof_idx:
            continue

        # Existing detector status and scoring fields
        # are intentionally never overwritten.
        e["research_cross_status"] = "NOT_APPLICABLE"
        e["research_cross_idx"] = None
        e["research_cross_direction"] = None
        e["research_cross_delay"] = None
        e["boundary_drift_seen"] = False

        if not e.get("upper_points") or not e.get("lower_points"):
            output.append(e)
            continue

        if start < 1:
            e["research_cross_status"] = "BOUNDARY_REVIEW"
            output.append(e)
            continue

        last = min(asof_idx, start+window)
        found = False
        invalid = False

        for t in range(start,last+1):
            up0 = line(e["upper_points"],t-1)
            up1 = line(e["upper_points"],t)
            lo0 = line(e["lower_points"],t-1)
            lo1 = line(e["lower_points"],t)

            v = (up0,up1,lo0,lo1)
            if (
                any(x is None for x in v)
                or up0 <= lo0 or up1 <= lo1
            ):
                invalid = True
                break

            prev = float(closes[t-1])
            now = float(closes[t])
            if (
                not math.isfinite(prev)
                or not math.isfinite(now)
                or min(prev,now) <= 0
            ):
                invalid = True
                break

            change = now/prev-1

            cross_up = (
                prev <= up0*(1+buffer)
                and now > up1*(1+buffer)
            )
            cross_down = (
                prev >= lo0*(1-buffer)
                and now < lo1*(1-buffer)
            )

            if cross_up and cross_down:
                invalid = True
                break

            price_up = (
                cross_up
                and change >= min_move
                and now > up0*(1+buffer)
            )
            price_down = (
                cross_down
                and change <= -min_move
                and now < lo0*(1-buffer)
            )

            if price_up or price_down:
                e["research_cross_status"] = (
                    "PRICE_LED_CROSS_RESEARCH"
                )
                e["research_cross_idx"] = t
                e["research_cross_direction"] = (
                    "UP" if price_up else "DOWN"
                )
                e["research_cross_delay"] = t-start
                found = True
                break

            if cross_up or cross_down:
                e["boundary_drift_seen"] = True

        if invalid:
            e["research_cross_status"] = "BOUNDARY_REVIEW"
        elif not found:
            e["research_cross_status"] = (
                "NO_CROSS_WITHIN_WINDOW"
                if asof_idx >= start+window
                else "MONITORING_RESEARCH"
            )

        output.append(e)

    return output

