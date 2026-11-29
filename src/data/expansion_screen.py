"""IRL-P16 bounded counterfactuals; run python data/expansion_screen.py.
All costs are illustrative scenario assumptions, not historical estimates."""
import csv,itertools,sys
from pathlib import Path
p=Path(__file__).resolve().parent/'f04'/'f04.py'
src=p.read_text()
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def model(policy,cap,cost):
    s=src
    extra=cap-500
    # expansion purchased at inherited exchange and freight rates, then consumed.
    build=extra*cost*8
    mat={'timber':extra*.03*cost,'earth':extra*.25*cost,'stone':extra*.05*cost,'clay':extra*.02*cost}
    s=replace(s,"total_build=sh+ih+(2400 if fuel_policy==\"seasonal_efficient\" else 0);","total_build=sh+ih+(2400 if fuel_policy==\"seasonal_efficient\" else 0)+BUILD;")
    s=replace(s,"            # Annual repair stocks",'''            if y==2 and m==10:
                month_build+=BUILD
                for k,v in MATERIALS.items():
                    buy(k,v);take(k,v,'expansion_'+k)
            if m==10:
                month_build+=BUILD*.03
                for k,v in MATERIALS.items():
                    buy(k,v*.03);take(k,v*.03,'maintenance_'+k)
            # Annual repair stocks''')
    s=replace(s,"            if over:fail['storage_over_t']+=over;take('grain',over,'overflow_unremoved')",'''            if over:
                remaining=over
                if POLICY!='strict':
                    # Only removable edible stock above the opening reserve; seed is protected.
                    # Annual trade/processing/redistribution credit is deliberately zero.
                    limit,unit_h,fuel_per_t={'trade':(80,40,0),'processing':(60,65,.04),'redistribute':(100,20,0),'discard':(float('inf'),2,0)}[POLICY]
                    if POLICY=='trade' and cut:limit=0
                    # Processing here means immediate offsite use of processed food, not mass disappearance or long-term storage.
                    for k in ('grain','pulse','oil'):
                        amt=min(remaining,limit,max(0,inv[k]-START['food'][k]))
                        take(k,amt,'surplus_removal');remaining-=amt;limit-=amt;trade_h+=amt*unit_h
                        if fuel_per_t:take('fuel',amt*fuel_per_t,'processing_fuel')
                if remaining>1e-9:fail['storage_over_t']+=remaining;take('grain',remaining,'overflow_unremoved')''')
    s=replace(s,"+sum(seed.values())-500)","+sum(seed.values())-LIMIT)")
    ns={'__file__':str(p),'__name__':'expansion_model','BUILD':build,'MATERIALS':mat,'LIMIT':cap,'POLICY':policy}
    exec(compile(s,str(p),'exec'),ns)
    return ns
def main():
    w=csv.writer(sys.stdout)
    w.writerow(['policy','capacity_t','cost_multiplier','forcing','cases','annual_pass','full_gate','overflow_cases','min_labor_margin_h','mean_import_t','mean_labor_h'])
    for policy,cap,cost in [('strict',500,0)]+[('strict',cap,cost) for cap in (750,1000) for cost in (.5,1,2)]+[(policy,500,0) for policy in ('trade','processing','redistribute','discard')]+[('trade',750,1),('redistribute',750,1)]:
        ns=model(policy,cap,cost)
        for forcing in ('reference','favorable','crop_shock','trade_cut','compound'):
            out=[ns['run'](a,s,i,t,forcing,True,f) for a,s,i,t,f in itertools.product(ns['AREAS'],ns['STORES'],ns['IRR'],ns['TRADES'],['seasonal','seasonal_efficient'])]
            assert len(out)==72 and all(r['maxerr']<1e-7 for r,a,m in out)
            w.writerow([policy,cap,cost,forcing,len(out),sum(r['pass_all'] for r,a,m in out),sum(r['gate'] for r,a,m in out),sum(r['overflow_t']>1e-7 for r,a,m in out),round(min(r['min_margin'] for r,a,m in out),3),round(sum(r['total_import'] for r,a,m in out)/72,3),round(sum(sum(y['labor_h'] for y in a) for r,a,m in out)/72,3)])
if __name__=='__main__':main()
