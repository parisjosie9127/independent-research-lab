"""Cyrene F04: years 2–5, conditional resource ledger; synthetic scenarios, not historical predictions.
Uses exact F03 year-one state; no new people or free imports. Model extension, not field validation.
"""
import sys, itertools, json, csv, math, collections
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'prior/data/f03'));import f03 as p
b=p.b
_,_,ledger=p.sim('reference','R400_plus','advance_party','raised','rebalance')
START=ledger['year_end'][0]; AREA=p.AREA['rebalance']; DAYS=p.DAYS
# Alternative cropping plans: acreage held at 460; extra first planting seed purchased if required.
AREAS={'inherited':AREA,'oil_priority':{'grain':250.,'pulse':115.,'oilseed':95.},'pulse_oil':{'grain':235.,'pulse':125.,'oilseed':100.}}
# Assumed annual losses, additional cost relative to raised F03 storage. Better irrigation = reduced conveyance loss ONLY.
STORES={'raised':(.10,0,0,0),'sealed':(.05,1800,5,30)}
IRR={'existing':(.70,0,0,0),'lined':(.85,6000,20,10)} # hours, stone t, clay t
# Purchased stock each month, costed with F03 labor-exchange and haul proxy. No promise of market supply.
TRADES={'none':(0,0,0),'small':(1.5,.75,.30),'buffer':(3.,1.5,.55)}
# Identical forcing for matched interventions. One-time shock in year 3 (not annual).
FORCING={'reference':{},'dry':{'env':'dry'},'favorable':{'env':'favorable'},'crop_shock':{'yield':.65},'source_outage':{'outage':14},'trade_cut':{'cut':True},'compound':{'yield':.65,'outage':14,'cut':True,'work':.75}}

def run(area_name,store,irr,trade,forcing,repair_materials=False,fuel_policy="reactive"):
    area=AREAS[area_name];loss,sh,st,se=STORES[store];eff,ih,ist,icl=IRR[irr];imports=TRADES[trade]
    inv=START['food']|START['materials']|{'fuel':START['fuel']}; seed=START['seed'].copy();water=START['water']; houses=START['houses']; cap=400
    rows=[];fail=collections.Counter();annual=[]; maxerr=0; total_trade=0; total_build=sh+ih+(2400 if fuel_policy=="seasonal_efficient" else 0); overflow_total=0; flags=FORCING[forcing]; min_surplus=1e9
    for y in range(2,6):
        opening_year=inv.copy(); opening_water=water; before_fail=fail.copy(); year_margin=0; peak_labor=0; annual_labor=0; year_import=0; irrigation=target=0.; year_spill=0; minwater=water; minfood=inv['oil']; year_maxerr=0; year_wood=0.; year_fuelneed=0.
        for m,days in zip(b.MONTHS,DAYS):
            env=flags.get('env','reference');_,dt,spring,stream,yld,fuelcap=b.CLIMATE[env];shock=flags if y==3 else {}; cut=shock.get('cut',False); work=shock.get('work',1); capacity=450*work*6*min(days,26)
            start=inv.copy(); s0=seed.copy(); w0=water; added=collections.Counter(); used=collections.Counter(); lost=collections.Counter(); seedadd=collections.Counter(); seeduse=collections.Counter(); seedloss=collections.Counter(); trade_h=0; month_build=0; shortwater=0; supplied=consumed=leak=spill=0.; monthfail=fail.copy()
            def take(k,v,tag):
                u=min(inv[k],v);inv[k]-=u;used[k]+=u;fail[tag]+=v-u;return u
            def buy(k,v):
                nonlocal trade_h,total_trade,year_import
                if cut:fail['trade_'+k]+=v;return
                inv[k]+=v;added[k]+=v;trade_h+=v*(p.RATE[k]+p.DIST[k]*p.HAUL_H_T_KM);total_trade+=v;year_import+=v
            if y==2 and m==10:
                month_build=sh+ih+(2400 if fuel_policy=='seasonal_efficient' else 0);take('timber',st+(3 if fuel_policy=='seasonal_efficient' else 0),'timber');take('earth',se,'earth');take('stone',ist,'stone');take('clay',icl+(2 if fuel_policy=='seasonal_efficient' else 0),'clay')
            # Annual repair stocks explicitly bought when needed; no unexplained local production. Same costs as F03.
            if repair_materials and m==10:
                for k,v in [('timber',2.4),('earth',12),('stone',3),('clay',2.4),('tools',.12)]:buy(k,v)
            for k,v in zip(('grain','pulse','oil'),imports):buy(k,v)
            # Inherited produce contract: 100 g/person/day; NOT proof of nutritional adequacy.
            produce=days*.1
            if cut:fail['produce_t']+=produce
            else:trade_h+=produce*(p.RATE['produce']+p.DIST['produce']*p.HAUL_H_T_KM);total_trade+=produce;year_import+=produce
            for d in range(days):
                incoming=(spring+.25)*b.FLOW[m-1]*86400*.7*.7/1000
                if m==9 and d<shock.get('outage',0):incoming=0
                l=water*(1-.95**(1/days));water-=l;leak+=l;water+=incoming;supplied+=incoming;u=min(20.,water);water-=u;consumed+=u;shortwater+=20-u;sp=max(0,water-cap);water-=sp;spill+=sp;minwater=min(minwater,water)
            fail['water_m3']+=shortwater;year_spill+=spill
            # Separate irrigation stream; 30% ecological allocation unchanged. No extra extraction credited.
            demand=sum(area.values())*10000*.1/4 if m in (4,5,6,7) else 0
            irrigation+=min(demand,stream*b.FLOW[m-1]*86400*days*.7*eff/1000);target+=demand
            for k in seed:
                l=seed[k]*.005;seed[k]-=l;seedloss[k]+=l
                if (k=='grain' and m==10) or (k!='grain' and m==3):
                    need=area[k]*b.SEED_RATE[k];missing=max(0,need-seed[k]);
                    # Buy only incremental seed due to deliberate crop reallocations in first year; not rescue harvest failure.
                    if y==2 and area_name!='inherited' and missing and not cut:
                        seed[k]+=missing;seedadd[k]+=missing;trade_h+=missing*(p.RATE['seed']+p.DIST['seed']*p.HAUL_H_T_KM);total_trade+=missing;year_import+=missing
                    u=min(seed[k],need);seed[k]-=u;seeduse[k]+=u;fail['seed_t']+=need-u
            for k in ('grain','pulse','oil'):
                l=inv[k]*(1-(1-loss)**(days/365));inv[k]-=l;lost[k]+=l;take(k,1000*2300*b.SHARES[k]*days/b.KCALS[k]/1000,'food_'+k)
            if m in (7,8,9):
                k={7:'grain',8:'pulse',9:'oilseed'}[m];penalty=.65+.35*(irrigation/target if target else 0);gross=area[k]*yld*{'grain':1,'pulse':.65,'oilseed':.5}[k]*penalty*shock.get('yield',1);ret=min(gross,area[k]*b.SEED_RATE[k]*1.1);seed[k]+=ret;seedadd[k]+=ret;edible=(gross-ret)*(.25 if k=='oilseed' else 1)*.95;dest='oil' if k=='oilseed' else k;inv[dest]+=edible;added[dest]+=edible
            # Overcapacity is a failed storage capacity constraint even if surplus discarded.
            over=max(0,sum(inv[k] for k in ('grain','pulse','oil'))+sum(seed.values())-500);overflow_total+=over
            if over:fail['storage_over_t']+=over;take('grain',over,'overflow_unremoved')
            for k,v in [('timber',.20),('earth',1.),('stone',.25),('clay',.20),('tools',.01)]:take(k,v,'material_'+k)
            t=b.TEMP[m-1]+dt;boil=1000*5*4.186*80/1000/(.25*14)/1000*days;heat=1000*(1.5 if t<10 else .5 if t<17 else .05)/1000*days;cooking=1000*.30/1000*days
            # Only cut fuel required to meet monthly use plus 90 t buffer, bounded by inherited harvest cap. This does not establish sustainable yield.
            fuelneed=boil+(heat+cooking)*(.95 if fuel_policy=='seasonal_efficient' else 1);reserve=START['fuel'] if fuel_policy in ('seasonal','seasonal_efficient') else 90;wood=min(fuelcap,max(0,fuelneed+reserve-inv['fuel'])) if repair_materials else fuelcap;inv['fuel']+=wood;added['fuel']+=wood;take('fuel',fuelneed,'fuel_t');year_wood+=wood;year_fuelneed+=fuelneed
            farm=sum(area[k]*b.ANNUAL_HA[k]*b.PROFILE[k][m-1]/sum(b.PROFILE[k]) for k in area)
            labor=farm+1000*days*(.30+.15+20/20/6+.08)+wood*10+month_build+2000+trade_h+cap*.10+(200 if irr=='lined' else 0)
            fail['labor_h']+=max(0,labor-capacity);margin=capacity-labor;min_surplus=min(min_surplus,margin);year_margin+=margin;annual_labor+=labor;peak_labor=max(peak_labor,labor/capacity)
            errs=[abs(start[k]+added[k]-used[k]-lost[k]-inv[k]) for k in inv]+[abs(s0[k]+seedadd[k]-seeduse[k]-seedloss[k]-seed[k]) for k in seed]+[abs(w0+supplied-consumed-leak-spill-water)]
            year_maxerr=max(year_maxerr,*errs);maxerr=max(maxerr,*errs);assert min(*inv.values(),*seed.values(),water)>=-1e-8 and water<=cap+1e-8
            rows.append(dict(year=y,month=m,**{k:inv[k] for k in inv},seed_t=sum(seed.values()),seed_grain=seed['grain'],seed_pulse=seed['pulse'],seed_oilseed=seed['oilseed'],water_m3=water,water_short_m3=shortwater,labor_h=labor,capacity_h=capacity,margin_h=margin,food_fail_t=sum(fail['food_'+k]-monthfail['food_'+k] for k in ('grain','pulse','oil'))))
        # Full next planting and a 90-day buffer, fuel floor, reservoir reset. Failure cannot be erased by later inventory.
        gates={**{k:max(0,fail[k]-before_fail[k]) for k in fail},'seed_buffer':sum(max(0,area[k]*b.SEED_RATE[k]-seed[k]) for k in seed),'food_buffer':sum(max(0,1000*2300*b.SHARES[k]*90/b.KCALS[k]/1000-inv[k]) for k in ('grain','pulse','oil')),'fuel_buffer':max(0,30-inv['fuel']),'water_reset':max(0,opening_water-water)}
        annual.append(dict(year=y,grain=inv['grain'],pulse=inv['pulse'],oil=inv['oil'],fuel=inv['fuel'],water=water,seed=sum(seed.values()),labor_h=annual_labor,labor_margin_h=year_margin,peak_labor_fraction=peak_labor,import_t=year_import,irrigation_fraction=irrigation/target,pass_gate=not any(v>1e-7 for v in gates.values()),failure=';'.join(k for k,v in gates.items() if v>1e-7),minwater=minwater,closure_error=year_maxerr,wood_harvest_t=year_wood,fuel_demand_t=year_fuelneed))
    assert maxerr<1e-7
    foodreset=all(inv[k]>=START['food'][k]-1e-7 for k in START['food']); fuelreset=inv['fuel']>=START['fuel']-1e-7; good=all(a['pass_gate'] for a in annual)
    return dict(area=area_name,storage=store,irrigation=irr,trade=trade,forcing=forcing,replenish=repair_materials,fuel_policy=fuel_policy,pass_all=good,food_reset=foodreset,fuel_reset=fuelreset,gate=good and foodreset and fuelreset,end_grain=inv['grain'],end_pulse=inv['pulse'],end_oil=inv['oil'],end_fuel=inv['fuel'],min_margin=min_surplus,total_import=total_trade,build_h=total_build,overflow_t=overflow_total,maxerr=maxerr,failed_years=';'.join(str(a['year']) for a in annual if not a['pass_gate'])),annual,rows

def main():
    baseline,aa,mm=run('inherited','raised','existing','none','reference',False)
    assert max(abs(aa[0][k]-ledger['year_end'][1]['food'][k]) for k in ('grain','pulse','oil'))<1e-9
    assert abs(aa[0]['fuel']-ledger['year_end'][1]['fuel'])<1e-9
    out=[]; annually=[]; details={}
    for i,args in enumerate(itertools.product(AREAS,STORES,IRR,TRADES,FORCING,[True],['seasonal','seasonal_efficient'])):
        r,a,m=run(*args);id=f'F04-{i+1:04d}';out.append(dict(id=id,**r));annually.extend(dict(id=id,**v) for v in a);details[id]=m
    candidates=[x for x in out if x['forcing']=='reference' and x['gate'] and x['replenish']];candidates.sort(key=lambda r:(r['total_import'],r['build_h'],-r['min_margin'])); selected=candidates[0] if candidates else None
    def write(name,rows):
        with (D/name).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    write('scenarios.csv',out);write('annual.csv',annually)
    if selected:write('selected_monthly.csv',details[selected['id']])
    summary={'initial':START,'baseline':baseline,'baseline_annual':aa,'cases':len(out),'by_forcing':{f:{'count':sum(r['forcing']==f for r in out),'passes':sum(r['forcing']==f and r['pass_all'] for r in out),'reset_passes':sum(r['forcing']==f and r['gate'] for r in out)} for f in FORCING},'selected':selected,'selected_annual':[a for a in annually if selected and a['id']==selected['id']],'selected_matched':[r for r in out if selected and all(r[k]==selected[k] for k in ['area','storage','irrigation','trade','replenish','fuel_policy'])],'reference_candidates':candidates,'max_closure_error':max(r['maxerr'] for r in out)}
    (D/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({k:v for k,v in summary.items() if k!='reference_candidates'},indent=2))
if __name__=='__main__':main()
