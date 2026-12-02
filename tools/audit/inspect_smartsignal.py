import sqlite3, json
from pathlib import Path
from collections import Counter
root=Path.cwd(); db=root/'data/smartsignal.db'
if not db.is_file(): raise SystemExit('Run from SmartSignal project root')
q=lambda s: '"'+s.replace('"','""')+'"'
aliases={'symbol':('symbol','ticker','code','stock_code','stock_symbol','stockcode','instrument','security_code'),'date':('date','trade_date','trading_date','tradingdate','datetime','timestamp','time','session_date','tradedate'),'open':('open','open_price','openprice'),'high':('high','high_price','highprice'),'low':('low','low_price','lowprice'),'close':('close','close_price','closeprice'),'volume':('volume','vol','total_volume','totalvolume','totalmatchvol','match_volume')}
r={'tables':[],'ohlcv_candidates':[],'scripts':[]}
with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as c:
 c.execute('PRAGMA query_only=ON'); c.execute('BEGIN')
 r['integrity']=[x[0] for x in c.execute('PRAGMA quick_check')]
 for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
  cols=c.execute('PRAGMA table_info('+q(name)+')').fetchall(); t=q(name)
  r['tables'].append({'name':name,'columns':cols,'rows':c.execute('SELECT count(*) FROM '+t).fetchone()[0]})
  lookup={x[1].lower():x[1] for x in cols}; m={k:next((lookup[a] for a in aa if a in lookup),None) for k,aa in aliases.items()}
  if not all(m.values()): continue
  print('Auditing',name,flush=True)
  s,d,o,h,l,p,v=(q(m[k]) for k in aliases)
  def one(sql): return c.execute(sql).fetchone()[0]
  bad_price=' OR '.join(f"({x} IS NULL OR typeof({x}) NOT IN ('integer','real') OR {x}<=0)" for x in (o,h,l,p))+f' OR {h}<{l} OR {h}<{o} OR {h}<{p} OR {l}>{o} OR {l}>{p}'
  counts= c.execute(f'SELECT {s},count(*) FROM {t} GROUP BY {s}').fetchall()
  bins=Counter('invalid_symbol' if a is None or not str(a).strip() else '<60' if n<60 else '60-119' if n<120 else '120-251' if n<252 else '252+' for a,n in counts)
  r['ohlcv_candidates'].append({'table':name,'mapping':m,'symbols':one(f'SELECT count(DISTINCT {s}) FROM {t}'),'rows':one(f'SELECT count(*) FROM {t}'),'date_min_max':c.execute(f'SELECT min({d}),max({d}) FROM {t}').fetchone(),'duplicate_extra_rows':one(f'SELECT coalesce(sum(n-1),0) FROM (SELECT count(*) n FROM {t} GROUP BY {s},{d} HAVING count(*)>1)'),'invalid_price_rows':one(f'SELECT count(*) FROM {t} WHERE {bad_price}'),'invalid_volume_rows':one(f"SELECT count(*) FROM {t} WHERE {v} IS NULL OR typeof({v}) NOT IN ('integer','real') OR {v}<0"),'missing_keys':one(f"SELECT count(*) FROM {t} WHERE {s} IS NULL OR trim({s})='' OR {d} IS NULL OR trim({d})=''"),'history_bins_raw_rows':dict(bins),'price_sample':c.execute(f'SELECT {s},{d},{p} FROM {t} WHERE {s} IN (?,?,?) ORDER BY {d} DESC LIMIT 9',('FPT','HPG','MBB')).fetchall()})
for p in sorted((root/'scripts').rglob('*.py')): r['scripts'].append(str(p.relative_to(root)))
out=root/'smartsignal_quick_audit.json'; out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8'); print('Integrity:',r['integrity']); print('OHLCV candidates:',len(r['ohlcv_candidates'])); print('Report:',out)