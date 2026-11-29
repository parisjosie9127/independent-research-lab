"""IRL-P18, synthetic five-year extension of P17. Standard library only.
Run python data/innovation_screen.py > innovation_screen.csv.
Parameters are illustrative, not calibrated historical estimates."""
import csv,itertools,sys,random,math
from network_screen import D, RATE, MASS, ADV, CAP, ALLOC, EDGES, SHOCKS
N=3; T=60
POL={'control':(0.,0.),'resilience':(.75,.25),'innovation':(.15,.85),'balanced':(.45,.55)}
def run(policy,network,shock,freight,loss,success,seed,matched_floor):
    rng=random.Random(seed)
    draws=[[rng.random() for i in range(N)] for m in range(T)]
    stock=[D.copy() for i in range(N)]
    start=[sum(x[r] for x in stock) for r in range(3)]
    prod=[0.]*3; used=[0.]*3; wasted=[0.]*3; invested=[0.]*3
    capital=[0.]*N; knowledge=[0.]*N; storage=[2.]*N
    bal=[0.]*N; prior=[[0.]*3 for i in range(N)]
    misses=0; short=[0.]*3; failed=0; attempts=0; surplus=0.; R_h=0.; I_h=0.; M_h=0.; freight_h=0.; work_h=0.; maxerr=0.; maint_gap=0.; disposal=0.
    for m in range(T):
        active=(6<=m<10 or 30<=m<34)
        edges=[(i,j,d) for i,j,d in EDGES[network] if not(active and shock in ('route_cut','compound') and 0 in (i,j))]
        labor=[0.]*N
        for i in range(N):
            # Losses and wear precede production. No physical material recycling credited.
            for r in range(3):
                w=stock[i][r]*loss; stock[i][r]-=w; wasted[r]+=w
            capital[i]*=.99; knowledge[i]*=.995; storage[i]=2+(storage[i]-2)*.998
            productivity=1+min(.6,.035*capital[i]+.06*knowledge[i]+.015*min(capital[i],knowledge[i]))
            feedback=max(.45,1-.35*prior[i][1]-.25*prior[i][2])
            rates=[]
            for r in range(3):
                force=1.
                if active and r==0 and ((shock in ('local_crop','compound') and i==0) or shock=='regional_crop'):force=.45
                if active and r==1 and i==1 and shock in ('fuel_shock','compound'):force=.4
                rates.append(ADV[i][r]*productivity*feedback*force/RATE[r])
            # Adaptive local output: first consumption, then replenish a common 1.25-month buffer.
            # Allocate at most 90% of labor to production, proportionally if short.
            for target in (1.,2.25):
                need=[max(0,target*D[r]-stock[i][r])/rates[r] for r in range(3)]
                room=max(0,.9*CAP-labor[i]); scale=min(1.,room/sum(need)) if sum(need)>0 else 0.
                for r in range(3):
                    h=need[r]*scale; q=h*rates[r]; stock[i][r]+=q;prod[r]+=q;labor[i]+=h
            # Storage limit is applied after consumption/exchange, i.e. harvest staging allowed.
        room={(i,j):35. for i,j,d in edges}
        for target in (1.,2.):
            for r in range(3):
                for i,j,d in edges:
                    for a,b in ((i,j),(j,i)):
                        h=freight*d*MASS[r]
                        q=min(max(0,target*D[r]-stock[b][r]),max(0,stock[a][r]-2*D[r]),room[i,j]/MASS[r],
                              max(0,CAP-labor[a])/h,max(0,100000+bal[b])/RATE[r])
                        stock[a][r]-=q;stock[b][r]+=q;room[i,j]-=q*MASS[r]
                        labor[a]+=q*h;freight_h+=q*h;bal[a]+=q*RATE[r];bal[b]-=q*RATE[r]
        for i in range(N):
            for r in range(3):
                q=min(D[r],stock[i][r]);stock[i][r]-=q;used[r]+=q
                short[r]+=D[r]-q;prior[i][r]=(D[r]-q)/D[r]
            healthy=max(prior[i])<1e-9
            misses+=not healthy
            # Pay upkeep out of spare hours and actual fuel/tools above half-month floor.
            due=80*capital[i]+50*knowledge[i]+100*(storage[i]-2)
            avail=max(0,CAP-labor[i]); fuel=max(0,stock[i][1]-.5*D[1]); tools=max(0,stock[i][2]-.5*D[2])
            paid=min(due,avail,fuel/.0002,tools/.0001)
            labor[i]+=paid;M_h+=paid;maint_gap+=due-paid
            for r,q in ((1,paid*.0002),(2,paid*.0001)):
                stock[i][r]-=q;invested[r]+=q
            if due>0:
                gap=1-paid/due;capital[i]*=1-.035*gap;knowledge[i]*=1-.02*gap;storage[i]=2+(storage[i]-2)*(1-.025*gap)
            if healthy and policy!='control':
                # Use at most 80% of remaining time; both investments consume fuel/tools.
                # Common minimum reserve (half month); resilience further prioritizes keeping a full month.
                budget=.8*max(0,CAP-labor[i]);rshare,ishare=POL[policy]
                floor=1. if matched_floor or policy=='resilience' else .5
                for typ,share in [('R',rshare),('I',ishare)]:
                    h=min(budget*share,max(0,stock[i][1]-floor*D[1])/.0005,max(0,stock[i][2]-floor*D[2])/.00025)
                    if typ=='R':h=min(h,max(0,4-storage[i])*4000)
                    if h<=1e-9:continue
                    labor[i]+=h
                    for r,q in ((1,h*.0005),(2,h*.00025)):
                        stock[i][r]-=q;invested[r]+=q
                    if typ=='R':
                        R_h+=h;storage[i]+=h/4000
                    else:
                        I_h+=h;capital[i]+=h*.5/3000;knowledge[i]+=h*.25/2500
                        attempts+=1
                        # Experimental quarter yields useful knowledge only on success; inputs still spent.
                        if draws[m][i]<success:knowledge[i]+=h*.25/1500
                        else:failed+=1
            for r in range(3):
                w=max(0,stock[i][r]-storage[i]*D[r]);stock[i][r]-=w;wasted[r]+=w;disposal+=w*MASS[r]
            assert labor[i]<=CAP+1e-7 and min(stock[i])>=-1e-7
            work_h+=labor[i]
            if healthy:surplus+=CAP-labor[i]
        for r in range(3):
            e=abs(start[r]+prod[r]-used[r]-invested[r]-wasted[r]-sum(x[r] for x in stock))
            maxerr=max(maxerr,e)
        assert maxerr<1e-7 and abs(sum(bal))<1e-6
    reset=all(stock[i][r]>=D[r]-1e-7 for i in range(N) for r in range(3))
    gain=sum(min(.6,.035*capital[i]+.06*knowledge[i]+.015*min(capital[i],knowledge[i])) for i in range(N))/N
    return dict(policy=policy,network=network,shock=shock,freight=freight,loss=loss,success=success,seed=seed,matched_floor=matched_floor,
      full_service=misses==0,reserve_reset=reset,full_gate=misses==0 and reset,missed_node_months=misses,
      food_short_t=round(short[0],6),fuel_short_t=round(short[1],6),tools_short=round(short[2],6),
      end_gain=round(gain,6),end_storage_months=round(sum(storage)/N,6),end_capital=round(sum(capital),6),end_knowledge=round(sum(knowledge),6),
      resilience_h=round(R_h,3),innovation_h=round(I_h,3),maintenance_h=round(M_h,3),maintenance_gap_h=round(maint_gap,3),
      freight_h=round(freight_h,3),work_h=round(work_h,3),eligible_spare_h=round(surplus,3),
      fuel_invested=round(invested[1],6),tools_invested=round(invested[2],6),discard_mass_t=round(disposal,6),
      attempts=attempts,failed=failed,closure_error=round(maxerr,10))
def main():
    rows=[run(*a) for a in itertools.product(POL,['isolated','mesh'],SHOCKS,[10.,33.3333333333],[0.,.02],[.25,.65],range(3),[False,True])]
    assert len(rows)==2304
    w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
