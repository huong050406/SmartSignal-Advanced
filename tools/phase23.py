"""G2.3 isolated staging runner. No production writes or SSI calls."""
import sqlite3, json, shutil, tempfile, subprocess, sys, ast
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent
NAMES=['academy_day4_fixed','radar_day5','scores_day6','trade_lab_day7','audit_day8']
def replace(s,a,b):
    if s.count(a)!=1: raise RuntimeError('Source mismatch: '+a)
    return s.replace(a,b,1)
def patch(name,s):
    if name=='radar_day5':
        s=replace(s,'    cand = cand[cand.state_asof.notna()].copy()','    cand = cand[cand.state_asof.notna() & (cand.category == "S8")].copy()')
        s=replace(s,'    new_events = []','    bars = bars[bars.symbol.isin(bars.loc[bars.trading_date == asof, "symbol"])].copy()\n    cand = cand[cand.symbol.isin(bars.symbol)].copy()\n    new_events = []')
        s=replace(s,'    return cand.sort_values(','    cand["s7_support"] = 0\n    candles = events[(events.category == "S7") & (events.available_date <= asof) & (events.available_date >= recent_confirm)]\n    candles = candles.merge(h, on="event_id", how="inner")\n    keys = set(zip(candles.loc[candles.state_asof == "CONFIRMED", "symbol"], candles.loc[candles.state_asof == "CONFIRMED", "direction"]))\n    cand["s7_support"] = [int((r.symbol, r.direction) in keys and r.direction in ("UP", "DOWN")) for r in cand.itertuples()]\n    return cand.sort_values(')
    if name=='scores_day6':
        s=replace(s,'VERSION = "day6_rules_v1"','VERSION = "g23_s8_primary"')
        s=replace(s,'    if status == "FORMING":\n        warning', '    if event.get("category") != "S8":\n        decision = "CHO"\n    # Context bonus cannot promote a waiting signal into a trade.\n    if event.get("category") == "S8" and event.get("s7_support") == 1:\n        if side == "UP": add("S7 support", 5, 0, "Confirmed same-direction candle context")\n        elif side == "DOWN": add("S7 support", 0, 5, "Confirmed same-direction candle context")\n        bull, bear = round(min(100, bull), 2), round(min(100, bear), 2)\n    if status == "FORMING":\n        warning')
        s=replace(s,'    return {\n        "event_id"','    return {\n        "event_id"')
        # Avoid building a million Python dictionaries for latest-only scoring.
        s=replace(s,'for r in indicators.to_dict("records")','for r in indicators[indicators.trading_date == asof].to_dict("records")')
    if name=='trade_lab_day7':
        s=replace(s,'    bars_by_symbol = {','    confirmed = confirmed[confirmed.category == "S8"].copy()\n    bars_by_symbol = {')
        s=replace(s,'    inds = {(str(r[\'symbol\']), str(r[\'trading_date\'])): r\n            for r in ind.to_dict(\'records\')}','    needed = confirmed[["symbol", "confirmed_date"]].drop_duplicates().rename(columns={"confirmed_date": "trading_date"})\n    inds = {(str(r["symbol"]), str(r["trading_date"])): r for r in ind.merge(needed, on=["symbol", "trading_date"]).to_dict("records")}\n    candle_dates = {}\n    for r in events[events.category == "S7"].merge(hist_confirm[["event_id", "status_date"]].rename(columns={"status_date": "first_confirm"}), on="event_id").itertuples():\n        candle_dates.setdefault((r.symbol, r.direction), set()).add(r.first_confirm)')
        s=replace(s,'        scored = score_one(row_for_score, signal_bar, prev, indicator, signal_day)','        row_for_score["s7_support"] = int(any(d in candle_dates.get((symbol, side_text), set()) for d in g.iloc[max(0, signal_idx-4):signal_idx+1].trading_date))\n        scored = score_one(row_for_score, signal_bar, prev, indicator, signal_day)\n        if scored["decision"] != ("MUA" if side == 1 else "BAN"):\n            rejected["D6_WAIT"] = rejected.get("D6_WAIT", 0) + 1\n            continue')
    return s

def run():
    source=ROOT/'data/phase2_staging.db'; target=ROOT/'data/phase23_staging.db'; report=ROOT/'data/phase23_report.json'
    if not source.is_file(): raise FileNotFoundError(source)
    if target.exists() or report.exists(): raise RuntimeError('Existing G2.3 output; preserve or rename before retry')
    with tempfile.TemporaryDirectory(prefix='g23_') as tmp:
        work=Path(tmp); scripts=work/'scripts'; scripts.mkdir(); (scripts/'__init__.py').touch(); (work/'data').mkdir()
        for p in (ROOT/'scripts').glob('*.py'): shutil.copy2(p,scripts/p.name)
        for name in NAMES:
            p=scripts/(name+'.py'); s=patch(name,p.read_text(encoding='utf-8-sig')); ast.parse(s); p.write_text(s,encoding='utf-8')
        db=work/'data/smartsignal.db'
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(db)) as b: a.backup(b)
        runner='''from scripts import academy_day4_fixed as a, scores_day6 as s, trade_lab_day7 as t, audit_day8 as q
import json, sqlite3
from pathlib import Path
print('D4',flush=True); a.build()
print('D5/D6',flush=True); s.generate()
print('D7',flush=True); t.produce()
print('D8',flush=True); r=q.audit(); q.save(r)
with sqlite3.connect(q.DB) as c:
    checks={'d7_non_s8':c.execute("SELECT count(*) FROM trade_lab_day7 WHERE category != 'S8'").fetchone()[0], 'd6_non_s8_trade':c.execute("SELECT count(*) FROM signal_scores_day6 s LEFT JOIN pattern_events e ON s.event_id=e.event_id WHERE s.decision IN ('MUA','BAN') AND coalesce(e.category,'') != 'S8'").fetchone()[0], 'd4_count_delta':c.execute('SELECT (SELECT count(*) FROM pattern_events)-(SELECT count(*) FROM academy_evaluations)').fetchone()[0]}
r['g23_checks']=checks
if any(checks.values()): r['status']='FAIL'
Path('result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
'''
        (work/'runner.py').write_text(runner,encoding='utf-8'); subprocess.run([sys.executable,'-u','runner.py'],cwd=work,check=True)
        result=json.loads((work/'result.json').read_text(encoding='utf-8')); result['database']=str(target); result['production_changed']=False
        if result['status']=='PASS':
            with target.open('xb'): pass
            with closing(sqlite3.connect(db)) as a, closing(sqlite3.connect(target)) as b: a.backup(b)
            shutil.copytree(scripts,ROOT/'data/phase23_candidate_scripts',ignore=shutil.ignore_patterns('__pycache__'))
        else: result['database']=None
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print(result['status'],report)
if __name__=='__main__': run()
