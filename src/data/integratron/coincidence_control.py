"""Public analytical control; original simulation values are in coincidence.csv.
Independent uniform draws; nonoverlapping windows inside a 40 Hz band.
New seed, not exact reproduction of historical Monte Carlo draws.
"""
import random
r=random.Random(20261128)
for n in (1,3,6,12):
    targets=[1.5+3*i for i in range(n)]
    N=200000
    hits=sum(any(abs(x-t)<=.5 for t in targets) for x in (r.uniform(0,40) for _ in range(N)))
    print(n,hits/N,n/40)
