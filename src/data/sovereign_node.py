import csv,itertools,math
from pathlib import Path

def screen():
    for h,a,t,d,l in itertools.product([400,600],[20,25,35,45,47.2],[48,60,70],[40,60,80,100],[25,50,100,200]):
        ra=101325/(287.05*(a+273.15)); rt=101325/(287.05*(t+273.15))
        head=9.81*h*0.3048*(ra-rt); mass=1e9/(1005*(t-a)); flow=mass/rt; v=flow/(math.pi*d*d/4); loss=rt*v*v; margin=head-l-loss
        yield dict(height_ft=h,ambient_C=a,exhaust_C=t,diameter_m=d,other_loss_Pa=l,stack_head_Pa=head,mass_kg_s=mass,volume_m3_s=flow,velocity_m_s=v,tower_loss_Pa=loss,margin_Pa=margin,positive_margin=margin>0,high_velocity_warning=v>100)

if __name__=='__main__':
    rows=list(screen()); assert len(rows)==480
    counts={h:sum(r['positive_margin'] for r in rows if r['height_ft']==h) for h in [400,600]}
    print(counts); assert counts=={400:58,600:83}
    with Path(__file__).with_name('sovereign_node_480.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
