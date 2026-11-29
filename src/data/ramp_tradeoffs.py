import math,csv,sys
w=csv.writer(sys.stdout)
w.writerow("payload_t angle_deg friction force_kN distance_m work_MJ".split())
for m in (2.5,60):
 for a in (7.5,26.5):
  for mu in (.1,.2,.3):
   t=math.radians(a); f=m*9.81*(math.sin(t)+mu*math.cos(t)); l=10/math.sin(t)
   w.writerow([m,a,mu,f,l,f*l/1000])
