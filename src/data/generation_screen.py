"""P19: annual 75-year synthetic extension of P17/P18. No historical calibration.
Run python data/generation_screen.py > generation_screen.csv."""
import csv,itertools,sys,random,math,statistics
from network_screen import D,RATE,MASS,ADV,CAP,EDGES
N=3; YEARS=75
POL={'control':(0.,0.),'resilience':(.75,.25),'innovation':(.15,.85),'balanced':(.45,.55)}
CURVES=['null','capped','log','linear']
SHOCKS=['reference','regional_crop','compound']
def gain(curve,k,q,p):
    score=(.035*k+.06*q+.015*min(k,q))/p
    return {'null':lambda:0.,'capped':lambda:min(.6,score),
            'log':lambda:.6*math.log1p(score/.6),'linear':lambda:score}[curve]()
def run(policy,curve,network,shock,retention,adaptive,seed):
    rng=random.Random(seed); draws=[[rng.random() for i in range(N)] for y in range(YEARS)]
    pop=[1.]*N; stock=[D.copy() for i in range(N)]; capital=[0.]*N; knowledge=[0.]*N; storage=[2.]*N
    start=[sum(x[r] for x in stock) for r in range(3)]
    made=[0.]*3; used=[0.]*3; loss=[0.]*3; spent=[0.]*3; debt=[0.]*N
    prev=[[0.]*3 for i in range(N)]; targets=[1.5]*N
    peak=3.; max_drop=0.; severe=0; longest=0; streak=0; misses=0; shortage=[0.]*3
    totals={'investment_h':0.,'maintenance_h':0.,'freight_h':0.,'production_h':0.,'spare_h':0.,'failed':0,'attempts':0,'breakthroughs':0,'lost_knowledge':0.,'replacement_h':0.}
    history=[]; maxerr=0.
    for y in range(YEARS):
        active=14<=y<18 or 39<=y<43 or 64<=y<68
        edges=[(i,j,d) for i,j,d in EDGES[network] if not(active and shock=='compound' and 0 in (i,j))]
        labor=[0.]*N; limit=[12*CAP*p for p in pop]; dem=[[12*d*p for d in D] for p in pop]
        for i in range(N):
            for r in range(3):
                w=stock[i][r]*.1;stock[i][r]-=w;loss[r]+=w
            capital[i]*=.90; knowledge[i]*=.96; storage[i]*=.97
            if y in (25,50):
                lost=knowledge[i]*(1-retention);knowledge[i]-=lost;totals['lost_knowledge']+=lost
            if adaptive:
                targets[i]=min(3.,targets[i]+.5) if max(prev[i])>.01 else max(1.5,targets[i]-.05)
            desired=min(targets[i],storage[i]/pop[i])
            g=gain(curve,capital[i],knowledge[i],pop[i])
            feedback=max(.45,1-.35*prev[i][1]-.25*prev[i][2])
            rates=[]
            for r in range(3):
                force=1.
                if active and r==0 and shock=='regional_crop':force=.45
                if active and shock=='compound':
                    if r==0 and i==0:force=.45
                    if r==1 and i==1:force=.4
                land=1/(1+.4*max(0,pop[i]-1)) if r==0 else 1.
                rates.append(ADV[i][r]*(1+g)*feedback*force*land/RATE[r])
            for factor in (0.,desired):
                need=[max(0,dem[i][r]+factor*D[r]*pop[i]-stock[i][r])/rates[r] for r in range(3)]
                room=max(0,.9*limit[i]-labor[i]); scale=min(1.,room/sum(need)) if sum(need)>0 else 0.
                for r in range(3):
                    h=need[r]*scale;q=h*rates[r];stock[i][r]+=q;made[r]+=q;labor[i]+=h;totals['production_h']+=h
        room={(i,j):420. for i,j,d in edges}
        for buffer in (0.,1.):
            for r in range(3):
                for i,j,d in edges:
                    for a,b in ((i,j),(j,i)):
                        h=33.3333333333*d*MASS[r]
                        q=min(max(0,dem[b][r]+buffer*D[r]*pop[b]-stock[b][r]),max(0,stock[a][r]-dem[a][r]-min(targets[a],storage[a]/pop[a])*D[r]*pop[a]),room[i,j]/MASS[r],max(0,limit[a]-labor[a])/h,max(0,100000+debt[b])/RATE[r])
                        stock[a][r]-=q;stock[b][r]+=q;room[i,j]-=q*MASS[r];labor[a]+=q*h;totals['freight_h']+=q*h;debt[a]+=q*RATE[r];debt[b]-=q*RATE[r]
        year_severe=False
        for i in range(N):
            for r in range(3):
                q=min(dem[i][r],stock[i][r]);stock[i][r]-=q;used[r]+=q;shortage[r]+=dem[i][r]-q;prev[i][r]=(dem[i][r]-q)/dem[i][r]
            bad=max(prev[i]);healthy=bad<1e-9;misses+=not healthy;year_severe|=bad>.1
            next_pop=pop[i]*(1+.008-.08*bad)
            # Annual maintenance and replacement, with one-month stock floor.
            due=960*capital[i]+600*knowledge[i]+1200*storage[i]
            def affordable(h):
                return min(h,max(0,limit[i]-labor[i]),max(0,stock[i][1]-D[1]*next_pop)/.0005,max(0,stock[i][2]-D[2]*next_pop)/.00025)
            def pay(h):
                labor[i]+=h
                for r,q in ((1,h*.0005),(2,h*.00025)):
                    stock[i][r]-=q;spent[r]+=q
            h=affordable(due);pay(h);totals['maintenance_h']+=h
            if due:
                gap=1-h/due;capital[i]*=1-.12*gap;knowledge[i]*=1-.08*gap;storage[i]*=1-.1*gap
            # Replace annual storage wear first, under every policy including control.
            h=affordable(max(0,2*pop[i]-storage[i])*4000)
            pay(h);storage[i]+=h/4000;totals['replacement_h']+=h
            if healthy and policy!='control':
                budget=.8*max(0,limit[i]-labor[i]);rs,ins=POL[policy]
                # Reserve target affects production and storage, not the common floor.
                h=affordable(min(budget*rs,max(0,(targets[i]+.25)*pop[i]-storage[i])*4000))
                pay(h);storage[i]+=h/4000;totals['investment_h']+=h
                h=affordable(budget*ins);pay(h);totals['investment_h']+=h
                capital[i]+=h*.5/3000;knowledge[i]+=h*.25/2500
                if h>1e-9:
                    totals['attempts']+=1
                    if draws[y][i]<1-math.exp(-h*.25/15000):
                        knowledge[i]+=h*.25/1500;totals['breakthroughs']+=1
                    else:totals['failed']+=1
            for r in range(3):
                w=max(0,stock[i][r]-storage[i]*D[r]);stock[i][r]-=w;loss[r]+=w
            assert labor[i]<=limit[i]+1e-6 and min(stock[i])>=-1e-7
            if healthy:totals['spare_h']+=limit[i]-labor[i]
        severe+=year_severe;streak=streak+1 if year_severe else 0;longest=max(longest,streak)
        # Abstract population index: net growth .8% if healthy; declines in proportion to shortages.
        # A demographic proxy, not a mortality or fertility estimate.
        pop=[p*(1+.008-.08*max(prev[i])) for i,p in enumerate(pop)]
        peak=max(peak,sum(pop));max_drop=max(max_drop,1-sum(pop)/peak)
        # Account for all materials, including annual spoilage and capacity discard.
        for r in range(3):
            e=abs(start[r]+made[r]-used[r]-spent[r]-loss[r]-sum(x[r] for x in stock))
            maxerr=max(maxerr,e)
        assert maxerr<1e-6 and abs(sum(debt))<1e-6
        history.append(statistics.mean(gain(curve,capital[i],knowledge[i],pop[i]) for i in range(N)))
    reset=all(stock[i][r]>=D[r]*pop[i]-1e-7 for i in range(N) for r in range(3))
    first=(history[24]-history[0])/24;last=(history[-1]-history[49])/25
    return dict(policy=policy,curve=curve,network=network,shock=shock,retention=retention,adaptive=adaptive,seed=seed,
      full_service=misses==0,reserve_reset=reset,full_gate=misses==0 and reset,
      missed_node_years=misses,severe_years=severe,longest_severe_streak=longest,collapse_proxy=longest>=3 or max_drop>=.2,
      end_pop=round(sum(pop),6),max_pop_drawdown=round(max_drop,6),gain_y25=round(history[24],6),gain_y50=round(history[49],6),gain_y75=round(history[-1],6),
      accelerating=last>first+.001,late_gain_slope=round(last,6),early_gain_slope=round(first,6),
      **{k:round(v,6) for k,v in totals.items()},max_closure_error=round(maxerr,9))
def main():
    rows=[run(*a) for a in itertools.product(POL,CURVES,['isolated','mesh'],SHOCKS,[.4,.9],[False,True],range(3))]
    assert len(rows)==1152
    w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
