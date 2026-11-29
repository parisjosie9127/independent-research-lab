"""P20: historical diffusion calibration + bounded energy-pathway counterfactual.
Run python data/transition_screen.py > transition_screen.csv
Synthetic engineering parameters; historical data used only for diffusion-rate anchor."""
import csv,math,itertools,random,statistics as st,sys
from network_screen import D,RATE,ADV,CAP
# EIA October 2026, table p.1, quadrillion Btu; coal/(coal+wood), not all-energy share.
HIST=[(1850,.219,2.138),(1855,.421,2.389),(1860,.518,2.641),(1865,.632,2.767),(1870,1.048,2.893),(1875,1.44,2.872),(1880,2.054,2.851),(1885,2.84,2.683),(1890,4.062,2.515),(1895,4.95,2.306),(1900,6.841,2.015)]
def fit():
    train=[(y-1850,math.log(c/w)) for y,c,w in HIST if y<=1880]
    x=st.mean(a for a,b in train); z=st.mean(b for a,b in train)
    k=sum((a-x)*(b-z) for a,b in train)/sum((a-x)**2 for a,b in train)
    b=z-k*x
    return k,b
K,B=fit()
def calibration():
    return [(y,c,w,c/(c+w),1/(1+math.exp(-(B+K*(y-1850)))),'train' if y<=1880 else 'holdout') for y,c,w in HIST]
POL=['legacy','efficiency','carrier','new_source']
SHOCK=['reference','wood_shock','mine_shock','compound']
def run(policy,shock,cost,diffusion,deposit,seed,work_value):
    rng=random.Random(seed); draws=[[rng.random() for i in range(3)] for y in range(75)]
    a=[0.]*3; discovered=[False]*3; wood=[800.]*3; coal=[deposit*x for x in (.75,1.,1.25)]
    coal0=sum(coal);wood0=sum(wood);regrown=0.;wood_spill=0.;wused=0.;cused=0.
    stock=[[D[0],D[2]] for _ in range(3)]; initial=[sum(x[r] for x in stock) for r in range(2)]
    made=[0.,0.]; consumed=[0.,0.]; discarded=[0.,0.]; installed_tools=0.
    heat=0.;work=0.;conversion_loss=0.;heat_short=0.;miss=0;invest=0.;maintenance=0.;spare=0.;late_spare=0.;spare_period=[0.,0.,0.];depleted_years=0;first_discovery=None
    maxerr=0.
    for y in range(75):
        active=14<=y<18 or 39<=y<43 or 64<=y<68
        prior=a.copy()
        for i in range(3):
            if policy!='legacy' and y>=5 and (draws[y][i]<.10 or max(prior)>.05):
                discovered[i]=True
                if first_discovery is None:first_discovery=y+1
            # Renewable growth and finite standing stock; fossil reserve never regenerates.
            regen=540*(.45 if active and shock in ('wood_shock','compound') else 1)
            regrown+=regen;wood[i]+=regen;overflow=max(0,wood[i]-1000);wood[i]-=overflow;wood_spill+=overflow
            wood_cap=min(wood[i],650.);coal_cap=min(coal[i],650*a[i]*(.2 if active and shock in ('mine_shock','compound') else 1)) if policy=='new_source' else 0.
            labor=0.;labor_cap=12*CAP
            extract={'wood':400/ADV[i][1],'coal':180/ADV[i][1]}
            def fuel(source,requested):
                nonlocal wood_cap,coal_cap,labor,wused,cused
                cap=wood_cap if source=='wood' else coal_cap
                q=min(requested,cap,max(0,.55*labor_cap-labor)/extract[source])
                labor+=q*extract[source]
                if source=='wood':wood_cap-=q;wood[i]-=q;wused+=q
                else:coal_cap-=q;coal[i]-=q;cused+=q
                return q
            eta=.5+.15*a[i] if policy=='efficiency' else .5
            # Heat prioritized. Coal can replace wood heat only if wood is insufficient.
            heat_need=12*D[1]*.5
            q=fuel('wood',heat_need/eta);h=q*eta;conversion_loss+=q-h
            q=fuel('coal',max(0,heat_need-h)/.5);h+=q*.5;conversion_loss+=q*.5
            heat+=h;heat_short+=max(0,heat_need-h)
            # Motive work is a separate physical energy pathway, not an automatic gain.
            crop=.55 if active and shock=='compound' else 1.
            food_rate=ADV[i][0]*crop/RATE[0];tool_rate=ADV[i][2]/RATE[2]
            manual=12*D[0]/food_rate+12*D[2]/tool_rate
            motor_target=.35*a[i]*manual/work_value if policy in ('carrier','new_source') else 0.
            motor=0.
            for source in ('coal','wood'):
                q=fuel(source,max(0,motor_target-motor)/.2);motor+=q*.2;conversion_loss+=q*.8
            work+=motor
            # A useful motor-energy unit substitutes the tested manual labor hours, capped
            # at 35% of baseline annual food/tool labor. No extra output without inputs.
            saving=min(.35,work_value*motor/manual)
            healthy=h>=heat_need-1e-8
            for r,rate,need in ((0,food_rate,12*D[0]),(1,tool_rate,12*D[2])):
                lost=stock[i][r]*.05;stock[i][r]-=lost;discarded[r]+=lost
                required=max(0,need+D[0 if r==0 else 2]-stock[i][r])
                rate=rate/(1-saving)
                q=min(required,max(0,labor_cap-labor)*rate)
                stock[i][r]+=q;made[r]+=q;labor+=q/rate
                take=min(need,stock[i][r]);stock[i][r]-=take;consumed[r]+=take
                healthy &= take>=need-1e-8
            miss+=not healthy
            # Costed upkeep and adoption after service; manufacture tools explicitly.
            # One unit of adoption costs 12,000 hours + 20 tools, scaled by cost.
            # Upkeep: 3,000 h per adopted fraction and replace 2% of installed capacity.
            def build(desired):
                nonlocal labor,installed_tools
                unit_h=12000*cost+20*cost/tool_rate
                x=min(desired,max(0,labor_cap-labor)/unit_h)
                q=20*cost*x;made[1]+=q;installed_tools+=q;labor+=x*unit_h
                return x
            if policy!='legacy':
                # Pay ordinary upkeep and replacement only after full essential service.
                due=3000*a[i]*cost
                paid=min(due,max(0,labor_cap-labor)) if healthy else 0.
                labor+=paid;maintenance+=paid
                wear=.02*a[i]+.08*a[i]*(1-paid/due if due else 0)
                a[i]=max(0,a[i]-wear)
                if healthy:
                    rep=build(wear);a[i]+=rep;maintenance+=rep*(12000*cost+20*cost/tool_rate)
                    if discovered[i]:
                        # Aggregate coal-share slope is an illustrative diffusion clock,
                        # not an empirically estimated settlement adoption probability.
                        desired=min(1-a[i],.05 if a[i]<.01 else diffusion*K*a[i]*(1-a[i]))
                        delta=build(desired);a[i]+=delta;invest+=delta*(12000*cost+20*cost/tool_rate)
            for r in range(2):
                cap=2*D[0 if r==0 else 2]
                w=max(0,stock[i][r]-cap);stock[i][r]-=w;discarded[r]+=w
            assert labor<=labor_cap+1e-6 and min(stock[i])>=-1e-8 and wood[i]>=-1e-8 and coal[i]>=-1e-8
            if healthy:
                spare+=labor_cap-labor;spare_period[min(2,y//25)]+=labor_cap-labor
                if y>=50:late_spare+=labor_cap-labor
            depleted_years+=coal[i]<1e-8 and policy=='new_source'
        errors=[abs(wood0+regrown-wood_spill-wused-sum(wood)),abs(coal0-cused-sum(coal)),
                abs(wused+cused-heat-work-conversion_loss)]
        errors += [abs(initial[r]+made[r]-consumed[r]-discarded[r]-(installed_tools if r==1 else 0)-sum(x[r] for x in stock)) for r in range(2)]
        maxerr=max(maxerr,*errors);assert maxerr<1e-6
    reset=all(stock[i][r]>=D[0 if r==0 else 2]-1e-7 for i in range(3) for r in range(2))
    return dict(policy=policy,shock=shock,cost=cost,diffusion=diffusion,deposit=deposit,seed=seed,work_value=work_value,
        full_gate=miss==0 and reset,full_service=miss==0,missed_node_years=miss,heat_short=round(heat_short,6),
        end_adoption=round(st.mean(a),6),discovery_year=first_discovery or 0,wood_used=round(wused,6),coal_used=round(cused,6),coal_remaining=round(sum(coal),6),
        motor_work=round(work,6),investment_h=round(invest,6),maintenance_h=round(maintenance,6),spare_h=round(spare,6),
        late_spare_h=round(late_spare,6),spare_y1_25=round(spare_period[0],6),spare_y26_50=round(spare_period[1],6),spare_y51_75=round(spare_period[2],6),depleted_node_years=depleted_years,closure_error=round(maxerr,9))
def main():
    rows=[run(*a) for a in itertools.product(POL,SHOCK,[1.,4.],[.5,1.,2.],[6000.,24000.],range(3),[500.,1000.,2000.])]
    assert len(rows)==1728
    w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
