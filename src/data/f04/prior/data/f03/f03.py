"""CYRENE 100 F03: synthetic two-cycle resource/cost screen, not field validation.
Python standard library; F02 baseline constants preserved in prior/f02.py.
"""
import sys, itertools, csv, json, math, collections
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'prior')); import f02 as b
MONTHS=b.MONTHS; DAYS=[31,30,31,31,28,31,30,31,30,31,31,30]
# Per-tonne exchange/work-hour equivalents are assumed opportunity costs, not ancient prices.
RATE={'grain':110,'pulse':150,'oil':650,'seed':180,'fuel':10,'timber':45,'earth':2,'stone':6,'clay':12,'tools':1800,'produce':95}
# Reservoir construction conceptual bill of materials: m3 excavation (1.8 t/m3), lining/cover materials, hours, water lost for building.
# No structural dimensions approved; stone/earth/clay in tonnes; timber tonnes; labor hours.
WATER={'direct':(0,0,0,0,0,0,0,0),'R400':(400,.05,520,110,35,14,8500,15),'R500':(500,.10,650,138,44,18,10625,19),'R250_plus':(250,.05,325,70,22,9,6500,10)}
# R250_plus adds a separate hypothetical .25 L/s spring, same seasonal forcing and allocation; intake included in cost.
EXTRA_WATER={'dual_direct':(0,0,0,20,8,5,2200,0),'R400_plus':(400,.05,520,130,43,19,10700,15)}
PROV={'immediate':(0,0,150),'advance_party':(200,92,150),'preprovision':(450,183,150)}
STORE={'ordinary':(.20,0,0,0),'raised':(.10,2400,10,30),'sealed':(.05,4200,15,60)}
# All receive same opening food, seed, shelter inventory, fuel and tools; charge transfer/replacement equivalent.
# Inherited assets: standing granary 500 t capacity, 460 ha prepared field/ditch access, 150 houses.
# Costs are conditional exchange equivalents, not verified actual stock acquisition.
HAUL_H_T_KM=2/(.02*3) # 20 kg per load, 3 km/h, return travel; illustrative manual freight
DIST={'grain':5,'pulse':5,'oil':5,'seed':5,'fuel':1,'timber':1,'earth':.2,'stone':.5,'clay':.5,'tools':5,'produce':5}
BASE_GRANARY_H=15000; FIELD_PREP_H=9200
# Transferred assets need a land/ownership agreement. Contract capacity represents 12 months of pre-founding work,
# distinct from on-site advance work. Neither is established historically.
OPEN={'grain':240.,'pulse':65.,'oil':15.,'fuel':250.,'timber':100.,'earth':1000.,'stone':180.,'clay':65.,'tools':2.}
BASE_AREA={'grain':300.,'pulse':100.,'oilseed':60.}; SEED_RATE=b.SEED_RATE
# Two bounded redesigns: R1 redistribute the same acreage; R2 fund food exchange with labor and storage instead.
AREA={'base':BASE_AREA,'rebalance':{'grain':265.,'pulse':115.,'oilseed':80.},'exchange':BASE_AREA}
SHOCKS={'none':{},'delay':{'delay':2},'harvest':{'yield':.55},'leak':{'leak':.10},'interruption':{'interrupt':14},'workforce':{'workers':.75},'combined':{'yield':.55,'leak':.10,'interrupt':14,'workers':.75,'flow':.7,'delay':2}}
SENS={'opening_food_80':{'food':.8},'opening_food_120':{'food':1.2},'rainfed_yield_low':{'rainfed':.45},'rainfed_yield_high':{'rainfed':.8},'storage_loss_high':{'storeloss':.10},'ecological_50':{'eco':.5},'trade_cost_double':{'trade':2},'build_cost_double':{'build':2},'fuel_cap_half':{'fuel':.5},'diet_produce_double':{'produce':2},'trade_interruption':{'trade_cut':True}}

def sim(env,water,prov,store,repair='base',shock='none',settings=None):
    s=dict(SHOCKS.get(shock,{}));s.update(settings or {}); area=AREA[repair]; loss,sh,st,se=STORE[store]; loss=min(.8,loss+s.get('storeloss',0)); cap,leak,exc,stone,clay,wood,wh,buildwater=(WATER|EXTRA_WATER)[water]; mult=s.get('build',1);exc*=mult;stone*=mult;clay*=mult;wood*=mult;wh*=mult;buildwater*=mult; sh*=mult;st*=mult;se*=mult
    extra=.25 if water in ('R250_plus','dual_direct','R400_plus') else 0; rain,dt,spring,stream,yld,fuelcap=b.CLIMATE[env]; eco=s.get('eco',.30); eff=.7*(1-eco); flow=s.get('flow',1); workers=450*s.get('workers',1); crew,lead,_=PROV[prov]; rate=s.get('trade',1)
    # Stocks are transferred/provisioned in advance, charged once. Seed is separate. House transfer billed as 375 h per home.
    inv={k:v for k,v in OPEN.items()};inv.update({k:OPEN[k]*s.get('food',1) for k in ('grain','pulse','oil')});seed={k:area[k]*SEED_RATE[k]*1.1 for k in area}
    # Pre-founding contracted acquisition labor and advance-party consumption included separately.
    opening_asset_h=(sum(inv[k]*RATE[k] for k in inv)+sum(seed.values())*RATE['seed']+150*375+BASE_GRANARY_H+FIELD_PREP_H)*rate
    opening_haul_h=(sum(inv[k]*DIST[k] for k in inv)+sum(seed.values())*DIST['seed'])*HAUL_H_T_KM
    opening_cost=opening_asset_h+opening_haul_h
    pre_food={k:crew*lead*2300*b.SHARES[k]/b.KCALS[k]/1000 for k in ('grain','pulse','oil')}; pre_months=[9 if day>=lead-30 else 8 if day>=lead-61 else 7 if day>=lead-92 else 4+(day//30)%3 for day in range(lead)]; pre_fuel=sum(crew*(.30+5*4.186*80/1000/(.25*14)+(1.5 if b.TEMP[m-1]+dt<10 else .5 if b.TEMP[m-1]+dt<17 else .05))/1000 for m in pre_months)
    pre_produce=crew*lead*.1/1000*s.get('produce',1);pre_cost=(sum(v*RATE[k] for k,v in pre_food.items())+pre_fuel*RATE['fuel']+pre_produce*RATE['produce'])*rate+(sum(v*DIST[k] for k,v in pre_food.items())+pre_fuel*DIST['fuel']+pre_produce*DIST['produce'])*HAUL_H_T_KM
    # Pre-founding crew builds using materials drawn from transferred inventories; excavation spoil is not credited.
    # Fixed pre-work cost includes shelter/food processing/sanitation and field preparation, not credited to harvest.
    pre_capacity=crew*6*lead*26/30; pre_support=crew*lead*(.30+.15+20/20/6)+lead*40
    prep=crew>0 and pre_capacity>=pre_support+wh+sh+3000*mult and not s.get('delay',0)
    ready=0 if prep else (0 if cap==0 and sh==0 else 1+s.get('delay',0)) # at start month 0 if complete, otherwise month 1+delay
    # build direct source protection, treatment hearth, conveyance, sanitation regardless of storage. Work charged once.
    infra_h=3000*mult; infra_stone=20*mult; infra_clay=8*mult; infra_wood=5*mult
    # Before founding, supply from same source in days preceding Oct (Jul-Sep, low flows); precrew consumes 20 L/day.
    stock=0.; pre_water_unmet=0.; prewater_in=prewater_use=prewater_loss=prewater_spill=0.
    if crew:
        for day in range(lead):
            m=9 if day>=lead-30 else 8 if day>=lead-61 else 7 if day>=lead-92 else 4+(day//30)%3
            daily=(spring+extra)*b.FLOW[m-1]*86400*eff/1000*flow
            demand=crew*.02; prewater_in+=daily; used=min(daily,demand);prewater_use+=used;pre_water_unmet+=demand-used
            # Only final month after construction may charge storage. Initial inventory is never conjured.
            # Construction draw before commissioning; charge only available surplus.
            if prep and day<lead-30:
                construction_need=buildwater/max(1,lead-30);taken=min(daily-used,construction_need);used+=taken;prewater_use+=taken;pre_water_unmet+=construction_need-taken
            if prep and day>=lead-30:
                l=stock*(1-(1-min(.8,leak+s.get('leak',0)))**(1/30));stock-=l;prewater_loss+=l;stock+=daily-used
                spill=max(0,stock-cap);stock-=spill;prewater_spill+=spill
            else:prewater_spill+=daily-used
    if abs(prewater_in-prewater_use-prewater_loss-prewater_spill-stock)>1e-7:raise AssertionError('prewater closure')
    # construction water is a separately recorded material draw, from captured reserve if prebuilt;
    # direct surplus from pre-founding water rejected/spill is available only if timing assumed prebuilt.
    # Pre-construction water charged above, no additional withdrawal at commissioning.
    assert abs(prewater_in-prewater_use-prewater_loss-prewater_spill-stock)<1e-7
    initialwater=stock; houses=150; losses=collections.Counter(); details=[]; maxerr=0.; fail=collections.Counter(); spend=collections.Counter(); imported=collections.Counter(); harvest=collections.Counter(); oilcake=0; discarded=0; woodcut=0.; water_used=0.; water_lost=0.; irrigation=0.; target=0.; yrpass=[]; year_start=[]; year_end=[]; material_used=collections.Counter(); actual_labor=0.; reserve_stock=stock
    def consume(k,need,tag):
        got=min(inv[k],need);inv[k]-=got;fail[tag]+=need-got;spend[k]+=got;return got
    def charge_materials():
        for k,v in [('stone',stone+infra_stone),('clay',clay+infra_clay),('timber',wood+st+infra_wood),('earth',se)]:
            got=consume(k,v,'material_'+k);material_used[k]+=got
    if prep:charge_materials()
    # Pre-work only if enough capacity; initial houses are transferred. Work cost of storage, excavation, cover/lining included.
    contract_cap=450*6*26*12; pre_total=opening_cost+pre_cost;fail['pre_contract_hours']+=max(0,pre_total-contract_cap);fail['pre_water_m3']+=pre_water_unmet
    if prep:fail['pre_labor_h']+=max(0,pre_support+wh+sh+infra_h-pre_capacity)
    elif crew:fail['pre_labor_h']+=max(0,pre_support-pre_capacity)
    for y in range(2):
        before_fail=dict(fail);year_start.append(dict(food={k:inv[k] for k in ('grain','pulse','oil')},seed=dict(seed),water=stock,fuel=inv['fuel'],materials={k:inv[k] for k in ('timber','earth','stone','clay','tools')},houses=houses));irrigation=target=0
        for i,(m,days) in enumerate(zip(MONTHS,DAYS)):
            opening=dict(inv);oldseed=dict(seed);oldwater=stock;oldspend=dict(spend);oldloss=dict(losses);oldimport=dict(imported);oldharv=dict(harvest);local_prod=collections.Counter(); local_seed_h=collections.Counter();local_seed_use=collections.Counter();local_seed_loss=collections.Counter();day_water_in=day_water_use=day_water_loss=day_water_spill=0.;shortwater=0.;
            active=cap if y>0 or i>=ready else 0;build_h=0.
            if y==0 and not prep and i==max(0,ready-1):
                charge_materials();build_h=wh+sh+infra_h
            # Water used for cistern construction on commissioning month; source yield reduced under shock.
            wneed=20+((buildwater/days) if y==0 and not prep and i==max(0,ready-1) else 0)
            for day in range(days):
                w_in=(spring+extra)*b.FLOW[m-1]*86400*eff/1000*flow
                if m==9 and day<s.get('interrupt',0):w_in=0
                l=stock*(1-(1-min(.8,leak+s.get('leak',0)))**(1/days));stock-=l;day_water_loss+=l;stock+=w_in;day_water_in+=w_in
                u=min(stock,wneed);stock-=u;day_water_use+=u;shortwater+=wneed-u;spill=max(0,stock-active);stock-=spill;day_water_spill+=spill
            maxerr=max(maxerr,abs(oldwater+day_water_in-day_water_use-day_water_loss-day_water_spill-stock));fail['water_m3']+=shortwater;water_used+=day_water_use;water_lost+=day_water_loss
            irr_need=sum(area.values())*10000*.1/4 if m in (4,5,6,7) else 0
            irr_supply=stream*b.FLOW[m-1]*86400*days*eff/1000*flow; irrigation+=min(irr_need,irr_supply);target+=irr_need
            for k in seed:
                l=seed[k]*.005;seed[k]-=l;local_seed_loss[k]+=l
                if (k=='grain' and m==10) or (k!='grain' and m==3):
                    need=area[k]*SEED_RATE[k];u=min(seed[k],need);seed[k]-=u;local_seed_use[k]+=u;fail['seed_t']+=need-u
            # Food trade repair explicitly charged labor and imports each month; no credit for unknown cash.
            trade_h=0.
            if repair=='exchange' and not s.get('trade_cut'):
                for k,amt in [('pulse',1.4),('oil',.45)]:
                    inv[k]+=amt;imported[k]+=amt;trade_h+=amt*(RATE[k]*rate+DIST[k]*HAUL_H_T_KM)
            # Fresh/dried produce equivalent not claimed nutritionally adequate; monthly contracted input and cost.
            produce=1000*days*.1/1000*s.get('produce',1);fail['produce_t']+=produce if s.get('trade_cut') else 0;produce=0 if s.get('trade_cut') else produce;imported['produce']+=produce;spend['produce']+=produce;trade_h+=produce*(RATE['produce']*rate+DIST['produce']*HAUL_H_T_KM)
            for k in ('grain','pulse','oil'):
                l=inv[k]*(1-(1-loss)**(days/365));inv[k]-=l;losses[k]+=l
                need=1000*2300*b.SHARES[k]*days/b.KCALS[k]/1000;consume(k,need,'food_'+k+'_t')
            if m in (7,8,9):
                k={7:'grain',8:'pulse',9:'oilseed'}[m];rf=s.get('rainfed',.65);penalty=rf+(1-rf)*(irrigation/target if target else 0);gross=area[k]*yld*{'grain':1,'pulse':.65,'oilseed':.5}[k]*penalty*s.get('yield',1)
                ret=min(gross,area[k]*SEED_RATE[k]*1.1);seed[k]+=ret;local_seed_h[k]+=ret
                edible=(gross-ret)*(.25 if k=='oilseed' else 1)*.95; dest='oil' if k=='oilseed' else k;inv[dest]+=edible;harvest[dest]+=edible;local_prod[dest]+=edible
                discarded+=(gross-ret)-edible
            # Bins capacity includes seed. Overflow discarded, flagged and charged.
            over=max(0,sum(inv[k] for k in ('grain','pulse','oil'))+sum(seed.values())-500)
            if over:fail['storage_over_t']+=over;consume('grain',over,'overflow_unremoved_t')
            built=min(200-houses,50) if y==0 and m in (10,11) else 0;houses+=built
            if built:consume('timber',built*.8,'material_timber');consume('earth',built*8,'material_earth')
            if m in (12,1,2):fail['shelter_people']+=max(0,1000-houses*5)
            # Maintenance + repair all years; no raw material replenishment credited.
            for k,v in [('timber',.20),('earth',1.0),('stone',.25 if cap else .10),('clay',.20 if cap else .10),('tools',.01)]:
                # Monthly repair draw, inventory transfers not automatically renewed.
                consume(k,v,'material_'+k)
            t=b.TEMP[m-1]+dt;boil=1000*5*4.186*80/1000/(.25*14)/1000*days
            heat=1000*(1.5 if t<10 else .5 if t<17 else .05)/1000*days; cooking=1000*.30/1000*days
            woodharvest=fuelcap*s.get('fuel',1);inv['fuel']+=woodharvest;woodcut+=woodharvest;local_prod['fuel']+=woodharvest;consume('fuel',boil+heat+cooking,'fuel_t')
            farm=sum(area[k]*b.ANNUAL_HA[k]*b.PROFILE[k][m-1]/sum(b.PROFILE[k]) for k in area)
            labor=farm+1000*days*(.30+.15+20/20/6+.08)+woodharvest*10+built*375+build_h+2000+trade_h+cap*.10
            capacity=workers*6*min(days,26);actual_labor+=labor;fail['labor_h']+=max(0,labor-capacity)
            for k in opening:
                delta=opening[k]+local_prod[k]+imported[k]-oldimport.get(k,0)-spend[k]+oldspend.get(k,0)-losses[k]+oldloss.get(k,0)-inv[k]
                maxerr=max(maxerr,abs(delta))
            for k in seed:maxerr=max(maxerr,abs(oldseed[k]+local_seed_h[k]-local_seed_use[k]-local_seed_loss[k]-seed[k]))
            assert all(v>=-1e-8 for v in list(inv.values())+list(seed.values())+[stock]);assert stock<=active+1e-8
            details.append(dict(year=y+1,month=m,water_m3=stock,unmet_water_m3=shortwater,water_in_m3=day_water_in,water_used_m3=day_water_use,water_lost_m3=day_water_loss,water_spilled_m3=day_water_spill,grain_t=inv['grain'],pulse_t=inv['pulse'],oil_t=inv['oil'],seed_t=sum(seed.values()),fuel_t=inv['fuel'],timber_t=inv['timber'],earth_t=inv['earth'],stone_t=inv['stone'],clay_t=inv['clay'],tools_t=inv['tools'],labor_h=labor,capacity_h=capacity,unmet_labor_h=max(0,labor-capacity),houses=houses,irrigation_fraction=irrigation/target if target else 0))
        yrpass.append(not any(v>1e-7 for v in fail.values()));year_end.append(dict(food={k:inv[k] for k in ('grain','pulse','oil')},seed=dict(seed),water=stock,fuel=inv['fuel'],materials={k:inv[k] for k in ('timber','earth','stone','clay','tools')},houses=houses))
    assert maxerr<1e-7, maxerr
    # Second-cycle gate also requires next planting stocks and 90 days food/fuel contingency (not full indefinite repeatability).
    for k in seed:fail['next_seed_t']+=max(0,area[k]*SEED_RATE[k]-seed[k])
    for k in ('grain','pulse','oil'):fail['next_90day_food_t']+=max(0,1000*2300*b.SHARES[k]*90/b.KCALS[k]/1000-inv[k])
    fail['next_water_reset_m3']+=max(0,initialwater-stock);fail['next_fuel_t']+=max(0,30-inv['fuel'])
    # 1st-year cumulative status includes pre-founding and work constraints. 2-year gate includes 90d reserve.
    failures={k:v for k,v in fail.items() if v>1e-7}
    result=dict(env=env,water=water,provision=prov,storage=store,repair=repair,shock=shock,year1_pass=yrpass[0],two_cycle_pass=yrpass[1],gate_pass=not failures,failures=';'.join(sorted(failures)),pre_contract_h=pre_total,opening_asset_h=opening_asset_h,opening_haul_h=opening_haul_h,pre_consumption_exchange_h=pre_cost,pre_contract_capacity_h=contract_cap,pre_crew=crew,pre_days=lead,pre_labor_h=pre_support+(wh+sh+infra_h if prep else 0),pre_water_m3=initialwater,build_ready_month=ready,excavation_m3=exc,construction_h=wh+sh+infra_h,construction_stone_t=stone+infra_stone,construction_clay_t=clay+infra_clay,construction_timber_t=wood+st+infra_wood,construction_earth_t=se,unmet_water_m3=fail['water_m3']+fail['pre_water_m3'],unmet_grain_t=fail['food_grain_t'],unmet_pulse_t=fail['food_pulse_t'],unmet_oil_t=fail['food_oil_t'],unmet_labor_h=fail['labor_h']+fail['pre_labor_h'],end_water_m3=stock,end_grain_t=inv['grain'],end_pulse_t=inv['pulse'],end_oil_t=inv['oil'],end_seed_t=sum(seed.values()),end_fuel_t=inv['fuel'],import_food_t=sum(imported[k] for k in ('grain','pulse','oil','produce')),wood_harvest_t=woodcut,total_labor_h=actual_labor,closure_error=maxerr)
    return result,details,dict(failures=failures,year_start=year_start,year_end=year_end,pre_food=pre_food,pre_fuel=pre_fuel,pre_produce=pre_produce,pre_water={'in_m3':prewater_in,'used_m3':prewater_use,'loss_m3':prewater_loss,'spill_m3':prewater_spill,'end_m3':initialwater},imports=dict(imported),spend=dict(spend),losses=dict(losses),harvest=dict(harvest),crop_processing_and_residue_t=discarded)

def write(name,rows):
    with (D/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    cases=list(itertools.product(b.CLIMATE,WATER,PROV,STORE)); results=[]; monthly=[]; ledgers={}
    for repair in AREA:
        for args in cases:
            a,ms,ledger=sim(*args,repair);cid=f'{repair}-{len(results)+1:03d}';results.append(dict(id=cid,**a));monthly.extend(dict(id=cid,**m) for m in ms);ledgers[cid]=ledger
    write('scenarios.csv',results);write('monthly.csv',monthly);(D/'ledgers.json').write_text(json.dumps(ledgers,indent=2)+'\n')
    # matched same design shocks for every base and repair scenario, including failures.
    stress=[]
    for r in results:
        for shock in list(SHOCKS)[1:]:
            a,_,_=sim(r['env'],r['water'],r['provision'],r['storage'],r['repair'],shock);stress.append(dict(id=r['id'],**a))
    write('stress.csv',stress)
    # sensitivity around reference designs regardless of whether any pass; favorable counterpart for comparison.
    sens=[]
    for r in results:
        if r['env'] in ('reference','favorable') and r['provision']=='preprovision' and r['water'] in ('R400','R500','R250_plus') and r['storage']=='raised':
            for name,settings in SENS.items():
                a,_,_=sim(r['env'],r['water'],r['provision'],r['storage'],r['repair'],name,settings);sens.append(dict(id=r['id'],**a))
    write('sensitivity.csv',sens)
    # Source/storage ablation and bounded emergency-reserve revision, matched resource access and timing.
    ablation=[]; ablation_monthly=[]; ablation_ledgers={}
    for args in itertools.product(b.CLIMATE,('dual_direct','R250_plus','R400_plus'),PROV,STORE,('base','rebalance','exchange'),('none','interruption','combined')):
        a,ms,l=sim(*args);cid=f'A-{len(ablation)+1:04d}';ablation.append(dict(id=cid,**a));
        if args[-1]=='none':
            ablation_monthly.extend(dict(id=cid,**m) for m in ms);ablation_ledgers[cid]=l
    write('ablation.csv',ablation);write('ablation_monthly.csv',ablation_monthly);(D/'ablation_ledgers.json').write_text(json.dumps(ablation_ledgers,indent=2)+'\n')
    assert len(ablation)==729

    assert len(results)==324 and len(monthly)==7776 and len(stress)==1944 and len(sens)==198
    stats={rep:{'cases':108,'year1':sum(r['year1_pass'] for r in results if r['repair']==rep),'two_cycle':sum(r['two_cycle_pass'] for r in results if r['repair']==rep),'gate':sum(r['gate_pass'] for r in results if r['repair']==rep),'by_env':{e:sum(r['gate_pass'] for r in results if r['repair']==rep and r['env']==e) for e in b.CLIMATE}} for rep in AREA}
    passing=[r for r in results if r['gate_pass']];passing.sort(key=lambda r:(r['env']!='reference',r['import_food_t'],r['pre_contract_h']+r['pre_labor_h']+r['total_labor_h'],r['excavation_m3']))
    failure_counts=collections.Counter(k for r in results if r['repair']=='base' for k in r['failures'].split(';') if k)
    summary=dict(ablation_count=len(ablation),ablation_by_water={w:{sh:sum(r['gate_pass'] for r in ablation if r['water']==w and r['shock']==sh) for sh in ('none','interruption','combined')} for w in ('dual_direct','R250_plus','R400_plus')},ablation_reference=[r for r in ablation if r['env']=='reference' and r['provision']=='advance_party' and r['storage']=='raised' and r['repair']=='rebalance'],stats=stats,stress_count=len(stress),sensitivity_count=len(sens),stress_gate_by_shock={s:sum(r['gate_pass'] for r in stress if r['shock']==s) for s in list(SHOCKS)[1:]},max_closure_error=max(r['closure_error'] for r in results+stress+sens+ablation),base_failure_counts=failure_counts,selected=passing[:5],passing_ids=[r['id'] for r in passing],reference_candidates=[r for r in results if r['env']=='reference' and r['water']=='R500' and r['provision']=='preprovision' and r['storage']=='raised'])
    (D/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
