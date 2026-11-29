import calendar,itertools,random,statistics
FLOW=[.85,.90,1.10,1.35,1.45,1.15,.75,.60,.55,.65,.75,.80]
def water(cap,backup,outage,month,scope,loss):
 stock=cap; short=0; source=back=used=leak=spill=0
 months=[10,11,12,1,2,3,4,5,6,7,8,9]
 for m in months:
  days=calendar.monthrange(2025,m)[1]
  for d in range(days):
   raw=(0 if scope=='both' else .25) if m==month and d<outage else .9
   incoming=raw*FLOW[m-1]*86.4*.7*.7
   l=stock*(1-(1-loss)**(1/days));stock-=l
   b=min(backup,max(0,cap+20-stock-incoming)) if months.index(m)>=months.index(month) else 0.
   stock+=incoming+b;u=min(stock,20);stock-=u;s=max(0,stock-cap);stock-=s
   source+=incoming;back+=b;used+=u;short+=20-u;spill+=s;leak+=l
 assert abs(cap+source+back-used-leak-spill-stock)<1e-7
 return short<1e-7,short<1e-7 and cap-stock<1e-7
def synthetic(seed,regime):
 rng=random.Random(seed);truth=rng.uniform(1000,3000);rows=[]
 for j in range(30):
  kind=rng.choices(['short','wood'],[.25,.75])[0]
  age=rng.expovariate(1/(2 if kind=='short' else (30 if regime=='low' else 100)))
  reuse=rng.expovariate(1/80) if rng.random()<(0.1 if regime=='low' else .4) and kind=='wood' else 0
  if rng.random()>(.35 if kind=='short' else .85):continue
  rows.append((kind,truth+age+reuse+rng.gauss(0,35),age+reuse))
 return truth,rows
grid=[water(*x) for x in itertools.product([400,600,800],[0,5,10,20],[7,14,21],[4,9],['both','primary'],[.02,.05,.10])]
print(len(grid),sum(x[0] for x in grid),sum(x[1] for x in grid))
train=[synthetic(i,'low' if i%2 else 'high') for i in range(400)]
offset={k:statistics.mean(a for _,rs in train for kind,v,a in rs if kind==k) for k in ['short','wood']}
errors=[]
for regime in ['low','high']:
 for i in range(1000,1500):
  truth,rs=synthetic(i,regime)
  naive=statistics.mean(v for k,v,a in rs);short=[v for k,v,a in rs if k=='short']
  errors.append([abs(v-truth) for v in (naive,statistics.mean(short) if short else naive,statistics.mean(v-offset[k] for k,v,a in rs))])
print(len(errors),*[statistics.mean(x[j] for x in errors) for j in range(3)])
