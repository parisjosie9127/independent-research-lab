"""IRL-P17: synthetic 3-settlement network; no historical calibration.
Run python data/network_screen.py > network_screen.csv."""
import itertools,csv,sys,math
N=3; R=3; MONTHS=24
D=[20.,40.,10.] # tonnes food, tonnes fuel, tool units per settlement per month
PRICE=[800.,400.,600.] # accounting labor-hour equivalents per unit, not money
MASS=[1.,1.,.02] # tonnes per unit for freight
RATE=PRICE
CAP=50000. # monthly labor hours each
ALLOC={'diversified':[[18000,18000,9000]]*3,
       'specialized':[[30000,9000,6000],[9000,30000,6000],[11000,11000,23000]]}
ADV=[[1.45,.8,.8],[.8,1.45,.8],[.8,.8,1.45]]
ALLOC['local_balanced']=[[1.03*D[r]*RATE[r]/ADV[i][r] for r in range(R)] for i in range(N)]
EDGES={'isolated':[], 'chain':[(0,1,5),(1,2,5)], 'mesh':[(0,1,5),(1,2,5),(0,2,10)]}
SHOCKS=['reference','local_crop','regional_crop','route_cut','fuel_shock','compound']
def run(layout,network,shock,freight,credit,reserve,feedback):
    stock=[[d*reserve for d in D] for _ in range(N)]
    opening=[sum(x[r] for x in stock) for r in range(R)]
    balance=[0.]*N; prior=[[0.]*R for _ in range(N)]
    prod=[0.]*R; used=[0.]*R; shortage=[0.]*R
    labor_sum=0.; freight_sum=0.; surplus_hours=0.; specialist_months=0; service_months=0
    total_sent=0.; gross=[0.]*N; cascade=0; max_error=0.; worst=0.; min_stock=1e9
    for month in range(MONTHS):
        labor=[sum(x) for x in ALLOC[layout]]
        active=6<=month<10
        edges=[(i,j,dist) for i,j,dist in EDGES[network] if not(active and shock in ('route_cut','compound') and (i==0 or j==0))]
        for i in range(N):
            factor=1.
            if feedback:factor=max(.45,1-.35*prior[i][1]-.25*prior[i][2])
            if factor<1-1e-9:cascade+=1
            for r in range(R):
                forcing=1.
                if active and r==0 and (shock in ('local_crop','compound') and i==0 or shock=='regional_crop'):forcing=.45
                if active and r==1 and i==1 and shock in ('fuel_shock','compound'):forcing=.4
                amount=ALLOC[layout][i][r]/RATE[r]*ADV[i][r]*forcing*factor
                stock[i][r]+=amount;prod[r]+=amount
        # Two priorities: essential consumption first, then replenish reserve.
        # Direct routes only, finite shared two-way freight capacity per link.
        room={(i,j):35. for i,j,dist in edges}
        for target in (1.,1.+reserve):
            for r in range(R):
                for i,j,dist in edges:
                    for src,dst in ((i,j),(j,i)):
                        need=max(0,target*D[r]-stock[dst][r])
                        available=max(0,stock[src][r]-(1.+reserve)*D[r])
                        h=freight*dist*MASS[r]
                        limit=min(room[i,j]/MASS[r],max(0,CAP-labor[src])/h if h else math.inf,
                                  max(0,credit+balance[dst])/PRICE[r])
                        qty=min(need,available,limit)
                        if qty<=1e-10:continue
                        stock[src][r]-=qty;stock[dst][r]+=qty
                        room[i,j]-=qty*MASS[r];labor[src]+=qty*h;freight_sum+=qty*h
                        balance[src]+=qty*PRICE[r];balance[dst]-=qty*PRICE[r]
                        total_sent+=qty*MASS[r];gross[src]+=qty*PRICE[r]
        for i in range(N):
            for r in range(R):
                take=min(D[r],stock[i][r]);stock[i][r]-=take;used[r]+=take
                miss=D[r]-take;shortage[r]+=miss;prior[i][r]=miss/D[r]
                min_stock=min(min_stock,stock[i][r])
            worst=max(worst,max(prior[i]));labor_sum+=labor[i]
            assert labor[i]<=CAP+1e-7
            healthy=max(prior[i])<1e-9
            service_months+=healthy
            # only service-complete months with >=4000 unallocated hours count as potential
            if healthy:
                surplus_hours+=max(0,CAP-labor[i])
                specialist_months+=CAP-labor[i]>=4000
        for r in range(R):
            err=abs(opening[r]+prod[r]-used[r]-sum(x[r] for x in stock))
            max_error=max(max_error,err)
        assert max_error<1e-7 and abs(sum(balance))<1e-6 and min_stock>=-1e-7
    reset=all(stock[i][r]>=D[r]*reserve-1e-7 for i in range(N) for r in range(R))
    return dict(layout=layout,network=network,shock=shock,freight_h_t_km=freight,credit_h=credit,reserve_months=reserve,feedback=feedback,
      full_service=service_months==N*MONTHS,reserve_reset=reset,full_gate=service_months==N*MONTHS and reset,
      service_months=service_months,food_short_t=round(shortage[0],6),fuel_short_t=round(shortage[1],6),tools_short_units=round(shortage[2],6),
      max_monthly_short_fraction=round(worst,6),transferred_t=round(total_sent,6),freight_h=round(freight_sum,6),labor_h=round(labor_sum,6),
      eligible_spare_h=round(surplus_hours,6),specialist_months=specialist_months,derated_months=cascade,
      end_debt_h=round(max(0,-min(balance)),6),reciprocal_nodes=sum(x>1e-7 and x-balance[i]>1e-7 for i,x in enumerate(gross)),
      closure_error=round(max_error,10))
def main():
    rows=[run(*args) for args in itertools.product(ALLOC,EDGES,SHOCKS,[10.,33.3333333333,80.],[20000.,100000.,1e12],[.5,1.,2.],[False,True])]
    assert len(rows)==2916
    w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
