"""CYRENE 100 F02, transparent monthly scenario screen, not calibrated. Python 3 stdlib."""
import csv, itertools, calendar, json
from pathlib import Path
D=Path(__file__).resolve().parent
MONTHS=[10,11,12,1,2,3,4,5,6,7,8,9]
TEMP=[1.1,3.2,8.1,13.4,18.6,24.3,28.3,27.9,23.2,16.3,8.5,2.9]
RAIN=[43.3,41.8,43.7,51.3,40.5,10.2,4.9,4.1,8.7,35.5,33.7,37.2]
FLOW=[.85,.90,1.10,1.35,1.45,1.15,.75,.60,.55,.65,.75,.80]
CLIMATE={'dry':(.70,1.5,.35,10,.60,30),'reference':(1,0,.65,35,1,45),'favorable':(1.25,-1,1.1,60,1.4,60)} # rain multiplier,temp offset,spring L/s,stream L/s,potential grain t/ha,fuel t/mo
DESIGNS={'ordinary':(.20,0,0,0),'raised_bins':(.10,2400,10,30),'sealed_cells':(.05,4200,15,60)} # annual losses, added work hours, timber tonnes, earth tonnes. Assumed not measured.
AREA={'grain':300,'pulse':100,'oilseed':60}; SEED_RATE={'grain':.12,'pulse':.10,'oilseed':.012}
KCALS={'grain':3400,'pulse':3400,'oil':8840}; SHARES={'grain':.70,'pulse':.20,'oil':.10}
# Annual field labor profiles by calendar month (normalized independently).
PROFILE={'grain':[.04,.03,.06,.07,.06,.08,.28,.07,.02,.14,.13,.02], 'pulse':[.02,.02,.12,.19,.13,.10,.12,.19,.02,.04,.04,.01], 'oilseed':[.01,.01,.12,.15,.12,.13,.10,.13,.14,.04,.04,.01]}
ANNUAL_HA={'grain':180,'pulse':210,'oilseed':180}
POP=1000; NEED_KCAL=2300; INIT_FUEL=250; STORE_CAP=500

def use(stock,need):
    taken=min(stock,need);return stock-taken,need-taken

def simulate(climate,design,grain_open,houses,workers):
    rain_mult,dt,spring,stream,yield_g,woodcap=CLIMATE[climate]; aloss,improve_h,improve_timber,improve_earth=DESIGNS[design]
    # All opening food and fuel are founding assets, not output; additional dietary stocks explicit.
    food={'grain':grain_open,'pulse':65.,'oil':15.}; seed={k:AREA[k]*SEED_RATE[k]*1.10 for k in AREA}
    fuel=INIT_FUEL; timber=100.;earth=1000.; homes=houses; allrows=[]; irrigation=0; target=0; unmet_food=0; unmet_water=0; unmet_fuel=0; unmet_labor=0; unmet_seed=0; overflow=0; mass_error=0; prev_food=sum(food.values()); harvest_total=0; total_loss=0
    # Model capacity/needs only: labor deficits flag failure, outputs are conditional on labor being found.
    for i,m in enumerate(MONTHS):
        days=calendar.monthrange(2025,m)[1]; t=TEMP[m-1]+dt; rain=RAIN[m-1]*rain_mult; opening=sum(food.values()); seed_open=sum(seed.values()); fuel_open=fuel
        # Separate protected spring and irrigation stream. No transfer or return flows credited.
        q=spring*FLOW[m-1]; domestic=q*86400*days*.7*.7; domestic_need=POP*20*days; wshort=max(0,domestic_need-domestic);unmet_water+=wshort
        irr_need=AREA['grain']*10000*.1/4 + AREA['pulse']*10000*.1/4 + AREA['oilseed']*10000*.1/4 if m in [4,5,6,7] else 0
        irr_supply=stream*FLOW[m-1]*86400*days*.7*.7/1000; irr_delivered=min(irr_need,irr_supply);irrigation+=irr_delivered;target+=irr_need
        # Reserve seeds for planting and explicitly consume at sowing.
        seed_used=0.; seed_loss=0.; seed_harvest=0.
        for k in seed:
            lost=seed[k]*.005;seed[k]-=lost;seed_loss+=lost
            if (k=='grain' and m==10) or (k=='pulse' and m==3) or (k=='oilseed' and m==3):
                need=AREA[k]*SEED_RATE[k];seed[k],short=use(seed[k],need);seed_used+=need-short;unmet_seed+=short
        # Food stores lose quantity monthly; losses annualized, not observed performance.
        loss=0.;consumed=0.;short_food=0.;added=0.
        rate=1-(1-aloss)**(days/365)
        for k in food:
            l=food[k]*rate;food[k]-=l;loss+=l
            need=POP*NEED_KCAL*SHARES[k]*days/KCALS[k]/1000
            food[k],short=use(food[k],need);consumed+=need-short;short_food+=short*1000*KCALS[k]
        # Yield response is an explicit hypothetical coupling, not agronomic calibration.
        water_frac=irrigation/target if target else 0
        penalty=.65+.35*water_frac
        if m in [7,8,9]:
            k={7:'grain',8:'pulse',9:'oilseed'}[m]; gross=AREA[k]*yield_g*({'grain':1,'pulse':.65,'oilseed':.5}[k])*penalty
            retained=min(gross,AREA[k]*SEED_RATE[k]*1.10);seed[k]+=retained;seed_harvest+=retained
            # Oil extraction mass yield 25%; remaining press cake not credited to diet or fuel.
            edible=(gross-retained)*(.25 if k=='oilseed' else 1)*.95
            food['oil' if k=='oilseed' else k]+=edible;added+=edible
        excess=max(0,sum(food.values())+sum(seed.values())-STORE_CAP)
        if excess:
            take=min(food['grain'],excess);food['grain']-=take;overflow+=take;excess=take
        mass_error=max(mass_error,abs(opening+added-loss-consumed-excess-sum(food.values())),abs(seed_open+seed_harvest-seed_used-seed_loss-sum(seed.values())))
        unmet_food+=short_food;total_loss+=loss;harvest_total+=added
        # Housing: construction before winter; 200 homes, five occupants each, 25 m2 each.
        build=min(200-homes,50) if m in [10,11] else 0
        homes+=build; timber-=build*.8+(improve_timber if i==0 else 0);earth-=build*8+(improve_earth if i==0 else 0)
        # Fuel: water heat 5 L/person/day to near boiling, 25% useful efficiency; separate cooking/heat.
        boil=POP*5*4.186*80/1000/(.25*14)/1000*days
        cooking=POP*.30/1000*days; heat=POP*(1.5 if t<10 else .5 if t<17 else .05)/1000*days
        woodneed=boil+cooking+heat; woodharvest=woodcap;fuel+=woodharvest;fuel,fshort=use(fuel,woodneed);unmet_fuel+=fshort
        mass_error=max(mass_error,abs(fuel_open+woodharvest-(woodneed-fshort)-fuel))
        farm=sum(AREA[k]*ANNUAL_HA[k]*PROFILE[k][m-1]/sum(PROFILE[k]) for k in AREA)
        labor=farm+POP*days*(.30+.10+20/20/6)+woodharvest*10+build*375+(improve_h if i==0 else 0)+2000 # food processing,sanitation,water hauling,fuel,building,maintenance
        capacity=workers*6*min(days,26);lshort=max(0,labor-capacity);unmet_labor+=lshort
        allrows.append(dict(month=m,days=days,temp_C=t,rain_mm=rain,grain_t=food['grain'],pulse_t=food['pulse'],oil_t=food['oil'],seed_t=sum(seed.values()),food_loss_t=loss,food_harvest_t=added,unmet_food_kcal=short_food,domestic_available_L=domestic,domestic_need_L=domestic_need,unmet_water_L=wshort,irrigation_delivered_m3=irr_delivered,irrigation_target_m3=irr_need,fuel_t=fuel,unmet_fuel_t=fshort,houses=homes,timber_t=timber,earth_t=earth,labor_h=labor,labor_capacity_h=capacity,unmet_labor_h=lshort))
    failures=[]
    for name,val in [('diet_energy',unmet_food),('domestic_water_quantity',unmet_water),('fuel',unmet_fuel),('labor',unmet_labor),('seed',unmet_seed),('storage_capacity',overflow),('timber',-timber),('earth',-earth),('shelter',200-min(r['houses'] for r in allrows if r['month'] in [12,1,2]))]:
        if val>1e-7: failures.append(name)
    assert mass_error<1e-8
    summary=dict(climate=climate,design=design,grain_open_t=grain_open,initial_houses=houses,workers=workers,screen_pass=not failures,failures=';'.join(failures),unmet_food_kcal=unmet_food,unmet_water_L=unmet_water,unmet_fuel_t=unmet_fuel,unmet_labor_h=unmet_labor,irrigation_fraction=irrigation/target,end_grain_t=food['grain'],end_pulse_t=food['pulse'],end_oil_t=food['oil'],end_seed_t=sum(seed.values()),end_fuel_t=fuel,food_loss_t=total_loss,harvest_t=harvest_total,closure_error_t=mass_error)
    return summary,allrows

def write_csv(name,rows):
    with (D/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    summaries=[];monthly=[]
    for args in itertools.product(CLIMATE,DESIGNS,[120,180,240],[100,150,200],[350,450,550]):
        s,r=simulate(*args); summaries.append(s);monthly.extend([dict(case=len(summaries),**x) for x in r])
    write_csv('scenarios.csv',summaries);write_csv('monthly.csv',monthly)
    assert len(summaries)==243 and len(monthly)==2916
    assert all(r['grain_t']>=0 and r['fuel_t']>=0 for r in monthly)
    result={'cases':len(summaries),'monthly_rows':len(monthly),'pass':sum(r['screen_pass'] for r in summaries),'by_climate':{c:sum(r['screen_pass'] for r in summaries if r['climate']==c) for c in CLIMATE},'by_design':{c:sum(r['screen_pass'] for r in summaries if r['design']==c) for c in DESIGNS},'failure_counts':{k:sum(k in r['failures'].split(';') for r in summaries) for k in ['diet_energy','domestic_water_quantity','fuel','labor','seed','storage_capacity','timber','earth','shelter']},'max_closure_error_t':max(r['closure_error_t'] for r in summaries),'nominal':[r for r in summaries if r['climate']=='reference' and r['grain_open_t']==240 and r['initial_houses']==150 and r['workers']==450]}
    (D/'summary.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
if __name__=='__main__':main()
