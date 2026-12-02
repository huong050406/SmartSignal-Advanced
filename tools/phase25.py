"""G2.5: isolated UI preview, no production changes, no SSI calls."""
import argparse, ast, json, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parent
DEST=ROOT/'phase25_preview'
def ro(p): return sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)
def prepare():
    data=ROOT/'data'; src=data/'phase23_staging.db'; cand=data/'phase23_candidate_scripts'
    for name in ('phase23_report.json','phase24_report.json'):
        r=json.loads((data/name).read_text(encoding='utf-8-sig'))
        if r['status']!='PASS' or r.get('production_changed') is not False: raise RuntimeError(name+' not eligible')
        if name.startswith('phase24') and any(r['checks'].values()): raise RuntimeError('G2.4 checks failed')
    if DEST.exists(): raise RuntimeError('Preview already exists; use --launch or preserve preview before rebuilding')
    with tempfile.TemporaryDirectory(prefix='g25_',dir=ROOT) as tmp:
        p=Path(tmp)/'preview'; p.mkdir(); (p/'data').mkdir()
        shutil.copytree(cand,p/'scripts',ignore=shutil.ignore_patterns('__pycache__','.env','*.db','*.pyc'))
        (p/'scripts/__init__.py').touch()
        db=p/'data/smartsignal.db'
        with closing(ro(src)) as a, closing(sqlite3.connect(db)) as b: a.backup(b)
        with closing(ro(db)) as c:
            if c.execute('pragma quick_check').fetchall()!=[('ok',)]: raise RuntimeError('SQLite check failed')
            counts={t:c.execute('select count(*) from '+t).fetchone()[0] for t in ('daily_bars','daily_indicators','pattern_events','academy_evaluations','signal_scores_day6','trade_lab_day7')}
            expected=json.loads((data/'phase23_report.json').read_text(encoding='utf-8-sig'))['metrics']
            if any(v!=expected[k] for k,v in counts.items()): raise RuntimeError('Staging counts changed')
            symbols=c.execute('select count(distinct symbol) from daily_bars').fetchone()[0]
            if symbols!=expected['symbols']: raise RuntimeError('Symbol count changed')
        app=p/'scripts/smart_radar_app.py'; s=app.read_text(encoding='utf-8-sig')
        needle='def run_sync(should_apply=False):\n'
        if s.count(needle)!=1: raise RuntimeError('Unexpected app source')
        s=s.replace(needle,needle+'    st.warning("G2.5 preview: SSI sync disabled.")\n    return\n',1)
        needle='# Task Scheduler tiếp tục tự cập nhật D1-D8; Streamlit không chạy nền ghi SQLite.'
        if s.count(needle)!=1: raise RuntimeError('Unexpected app source')
        s=s.replace(needle,needle+'\nst.warning("G2.5 PREVIEW | Isolated historical database | SSI disabled | Not live signals")',1)
        app.write_text(s,encoding='utf-8')
        for f in (p/'scripts').glob('*.py'): ast.parse(f.read_text(encoding='utf-8-sig'),filename=str(f))
        # Prevent direct SSI synchronization even if another page invokes it.
        f=p/'scripts/ssi_daily_sync.py'; s=f.read_text(encoding='utf-8-sig'); tree=ast.parse(s)
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='synchronize')
        lines=s.splitlines(keepends=True); lines.insert(fn.body[0].lineno-1,'    raise RuntimeError("SSI disabled in G2.5 preview")\n'); s=''.join(lines); ast.parse(s); f.write_text(s,encoding='utf-8')
        (p/'preview_report.json').write_text(json.dumps({'status':'PREPARED','production_changed':False,'symbols':symbols,'counts':counts,'ui_verified':False},indent=2),encoding='utf-8')
        shutil.move(str(p),str(DEST))
    print('PREPARED',DEST,flush=True)
def launch():
    if not (DEST/'preview_report.json').is_file(): raise RuntimeError('Prepare preview first')
    runner=DEST/'preview_entry.py'
    runner.write_text('import sys, runpy\nfrom pathlib import Path\nroot=Path(__file__).resolve().parent\nsys.path[:0]=[str(root),str(root/"scripts")]\nrunpy.run_path(str(root/"scripts/smart_radar_app.py"),run_name="__main__")\n',encoding='utf-8')
    subprocess.run([sys.executable,'-m','streamlit','run',str(runner),'--server.port','8502','--server.address','127.0.0.1'],cwd=DEST,check=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--launch',action='store_true'); args=parser.parse_args()
    if args.launch: launch()
    else: prepare()
