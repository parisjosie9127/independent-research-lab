"""F04 capacity sensitivity. Run from site root: python data/capacity_screen.py.
Only storage ceiling changes; no expansion costs. Output CSV to stdout."""
import csv,itertools,sys
from pathlib import Path
p=Path(__file__).resolve().parent/'f04'/'f04.py'
src=p.read_text()
old="sum(inv[k] for k in ('grain','pulse','oil'))+sum(seed.values())-500)"
assert src.count(old)==1
w=csv.writer(sys.stdout)
w.writerow(['storage_capacity_t','forcing','cases','annual_pass','full_gate','overflow_cases'])
for cap in [500,600,750,1000]:
    ns={'__file__':str(p),'__name__':'capacity_test'}
    exec(compile(src.replace(old,old.replace('-500)',f'-{cap})')),str(p),'exec'),ns)
    for forcing in ['reference','favorable','crop_shock']:
        rows=[ns['run'](a,s,i,t,forcing,True,f)[0] for a,s,i,t,f in itertools.product(ns['AREAS'],ns['STORES'],ns['IRR'],ns['TRADES'],['seasonal','seasonal_efficient'])]
        assert len(rows)==72
        w.writerow([cap,forcing,len(rows),sum(r['pass_all'] for r in rows),sum(r['gate'] for r in rows),sum(r['overflow_t']>1e-7 for r in rows)])
