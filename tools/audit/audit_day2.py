"""SmartSignal Day 2 - kiem thu pivot, phan ky va idempotence.
Dat trong SmartSignal_Setup/scripts/audit_day2.py
Chay tai thu muc SmartSignal_Setup: python -m scripts.audit_day2
Khong thay doi smartsignal.db goc. Lan chay thu 2 dung ban sao SQLite.
"""
import contextlib
import hashlib
import importlib.util
import io
import shutil
import sqlite3
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "smartsignal.db"
REPORT = ROOT / "data" / "reports" / "day2_validation.txt"
LEFT = 3
RIGHT = 3
MAX_GAP = 60


def check(cond, message, failures):
    if not cond:
        failures.append(message)


def sql_hash(con, table):
    """Hash noi dung bang theo tat ca cot, thu tu on dinh."""
    cols = [row[1] for row in con.execute(f"PRAGMA table_info({table})")]
    order = ",".join('"' + col + '"' for col in cols)
    h = hashlib.sha256()
    count = 0
    for row in con.execute(f'SELECT * FROM "{table}" ORDER BY {order}'):
        h.update(repr(tuple(row)).encode("utf-8"))
        h.update(b"\n")
        count += 1
    return count, h.hexdigest()


def test_timeline(con, failures):
    bars = pd.read_sql_query("SELECT symbol, trading_date, high, low FROM daily_bars ORDER BY symbol, trading_date", con)
    piv = pd.read_sql_query("SELECT * FROM pivot_events ORDER BY symbol, pivot_date", con)
    div = pd.read_sql_query("SELECT * FROM divergence_events ORDER BY symbol, pivot2_date", con)
    inds = pd.read_sql_query("SELECT symbol, trading_date, rsi14, macd FROM daily_indicators", con)
    print(f"Du lieu: {len(bars)} nen | {len(piv)} pivot | {len(div)} phan ky")
    check(not bars.empty and not piv.empty, "Khong co du lieu nen/pivot", failures)
    check(not div.empty, "Khong co du lieu phan ky", failures)
    day_maps = {}
    bar_maps = {}
    for sym, g in bars.groupby("symbol"):
        day_maps[sym] = {dt: idx for idx, dt in enumerate(g.trading_date)}
        bar_maps[sym] = g.reset_index(drop=True)
    piv_map = {(p.symbol, p.pivot_date, p.direction): p for p in piv.itertuples(index=False)}
    ind_map = {(x.symbol, x.trading_date): x for x in inds.itertuples(index=False)}
    pivot_bad = []
    for p in piv.itertuples(index=False):
        days = day_maps.get(p.symbol, {})
        i = days.get(p.pivot_date)
        j = days.get(p.confirmed_date)
        if i is None or j is None or j-i != RIGHT:
            pivot_bad.append((p.symbol, p.pivot_date, "xac nhan khong dung 3 phien"))
            continue
        if i < LEFT or j >= len(days):
            pivot_bad.append((p.symbol, p.pivot_date, "thieu phien canh"))
            continue
        g = bar_maps[p.symbol]
        col = "high" if p.direction == "HIGH" else "low"
        section = g.loc[i-LEFT:i+RIGHT, col].to_numpy()
        center = section[LEFT]
        ok = center == section.max() and (section == center).sum() == 1 if p.direction == "HIGH" else center == section.min() and (section == center).sum() == 1
        if not ok or abs(float(center) - float(p.price)) > 1e-8:
            pivot_bad.append((p.symbol, p.pivot_date, "khong dung cuc tri 3-3"))
    print(f"Kiem tra pivot: {len(piv)-len(pivot_bad)}/{len(piv)} hop le")
    check(len(pivot_bad) == 0, f"Pivot sai: {pivot_bad[:5]}", failures)

    # Tao tap phan ky ki vong tu cac pivot lien tiep cung loai;
    # khong dung thong tin nao co sau confirmed_date cua pivot thu hai.
    expected = set()
    for (sym, direction), g in piv.groupby(["symbol", "direction"]):
        g = g.sort_values("pivot_date")
        items = list(g.itertuples(index=False))
        days = day_maps[sym]
        for a, b in zip(items[:-1], items[1:]):
            if days[b.pivot_date] - days[a.pivot_date] > MAX_GAP:
                continue
            typical = (b.price < a.price) if direction == "LOW" else (b.price > a.price)
            if not typical:
                continue
            label = "BULLISH_REGULAR" if direction == "LOW" else "BEARISH_REGULAR"
            for name, tag in [("rsi14", "RSI14"), ("macd", "MACD")]:
                v1, v2 = getattr(a, name), getattr(b, name)
                if pd.isna(v1) or pd.isna(v2):
                    continue
                cond = (v2 > v1) if direction == "LOW" else (v2 < v1)
                if cond:
                    expected.add((sym, tag, label, a.pivot_date, b.pivot_date, b.confirmed_date))
    actual = set()
    div_bad = []
    for d in div.itertuples(index=False):
        key = (d.symbol, d.indicator, d.divergence_type, d.pivot1_date, d.pivot2_date, d.confirmed_date)
        actual.add(key)
        direction = "LOW" if d.divergence_type == "BULLISH_REGULAR" else "HIGH"
        a = piv_map.get((d.symbol, d.pivot1_date, direction))
        b = piv_map.get((d.symbol, d.pivot2_date, direction))
        dates = day_maps.get(d.symbol, {})
        if not a or not b or d.pivot1_date >= d.pivot2_date or d.confirmed_date != b.confirmed_date or d.confirmed_date < a.confirmed_date:
            div_bad.append((d.symbol, d.pivot2_date, "pivot/ngay xac nhan"))
            continue
        if dates.get(d.confirmed_date, -1) < dates.get(d.pivot2_date, 10**9) + RIGHT:
            div_bad.append((d.symbol, d.pivot2_date, "look-ahead"))
            continue
        # Bao dam oscillator duoc doc tai ngay pivot, khong phai ngay confirm.
        field = "rsi14" if d.indicator == "RSI14" else "macd"
        x = ind_map.get((d.symbol, d.pivot1_date))
        y = ind_map.get((d.symbol, d.pivot2_date))
        if x is None or y is None or pd.isna(getattr(x, field)) or pd.isna(getattr(y, field)):
            div_bad.append((d.symbol, d.pivot2_date, "indicator thieu"))
            continue
        if abs(float(getattr(x, field))-float(d.indicator1))>1e-8 or abs(float(getattr(y, field))-float(d.indicator2))>1e-8:
            div_bad.append((d.symbol, d.pivot2_date, "indicator sai ngay"))
    missing = expected-actual
    unexpected = actual-expected
    print(f"Kiem tra phan ky: {len(div)-len(div_bad)}/{len(div)} dong dung ngay xac nhan")
    print(f"Doi chieu quy tac: thieu {len(missing)} | thua {len(unexpected)}")
    check(not div_bad, f"Phan ky sai ngay / dao dong: {div_bad[:5]}", failures)
    check(not missing and not unexpected, f"Phan ky khong khop quy tac, thieu: {list(missing)[:3]}, thua: {list(unexpected)[:3]}", failures)
    return len(piv), len(div)


def test_rerun_copy(con, failures):
    script = ROOT / "scripts" / "indicators_day2.py"
    if not script.exists():
        script = ROOT / "scripts" / "day2_indicators.py"
    if not script.exists():
        check(False, "Khong tim thay scripts/indicators_day2.py de kiem tra chay lai", failures)
        return
    tables = ("daily_indicators", "pivot_events", "divergence_events")
    before = {t: sql_hash(con, t) for t in tables}
    with tempfile.TemporaryDirectory(prefix="smartsignal_day2_") as temp:
        tempdir = Path(temp)
        copydb = tempdir / "smartsignal_test.db"
        dst = sqlite3.connect(copydb)
        try:
            con.backup(dst)  # ban sao nhat quan, khong sua DB goc
        finally:
            dst.close()
        spec = importlib.util.spec_from_file_location("_smart_day2_recheck", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.DB_PATH = copydb
        module.REPORT_DIR = tempdir / "reports"
        snapshots = []
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()):
                module.main()
            c = sqlite3.connect(copydb)
            try:
                snapshots.append({t: sql_hash(c, t) for t in tables})
            finally:
                c.close()
    ok = before == snapshots[0] == snapshots[1]
    print("Chay lai 2 lan tren ban sao SQLite:", "KHONG DOI SO LUONG/NOI DUNG" if ok else "CO THAY DOI")
    for t in tables:
        print(f"  {t}: goc={before[t][0]}, lan1={snapshots[0][t][0]}, lan2={snapshots[1][t][0]}")
    check(ok, "Chay lai thay doi du lieu bang phai sinh", failures)


def main():
    if not DB.exists():
        raise FileNotFoundError(f"Khong tim thay {DB}")
    failures = []
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        print("SMARTSIGNAL - DAY 2 VALIDATION")
        print("Kiem tra: pivot 3-3, phan ky va chay lai tren ban sao")
        con = sqlite3.connect(DB)
        try:
            present = {x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            need = {"daily_bars", "daily_indicators", "pivot_events", "divergence_events"}
            missing = need - present
            if missing:
                raise ValueError("Thieu bang: " + ", ".join(sorted(missing)))
            test_timeline(con, failures)
            test_rerun_copy(con, failures)
        finally:
            con.close()
        print("KET LUAN:", "PASS" if not failures else "FAIL")
        for f in failures:
            print(" -", f)
        print("Du lieu goc khong bi thay doi.")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(out.getvalue(), encoding="utf-8-sig")
    print(out.getvalue())
    print("Bao cao:", REPORT)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
