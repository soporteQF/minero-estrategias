"""P(13 o más por suerte) y cuánto se pierde con 1 micro si una estrategia que subió no tenía ventaja (60 sesiones)."""
import json,sys,numpy as np
d=json.load(open(sys.argv[1])); F=np.array(d['fechas']); E=[s for s in d['estrategias'] if s['simbolo'] in('NQ','ES')]
X=np.array([np.diff(np.r_[0,s['equity']]) for s in E],float).T[F>=20220101]; r=np.random.default_rng(4)
def ix(n): st=r.integers(0,len(X)-5,n//5+1); return (st[:,None]+np.arange(5)).ravel()[:n]
for e in(0,.5,1):
    Z=X-X.mean(0)*(1-e); c=np.array([(lambda y:(y.mean(0)/y.std(0)*637**.5>1.28).sum())(Z[ix(637)]) for _ in range(6000)]); print('ventaja',e,'P(>=13)',(c>=13).mean(),'P(>=7)',(c>=7).mean())
Z=X-X.mean(0)
for n in(60,):
    S=np.array([Z[ix(n)].sum(0) for _ in range(4000)]); q=np.percentile(S,5,axis=0); i=[s['nombre'] for s in E].index('zona_de_ruido_A'); print(n,'sin ventaja: pérdida del peor 5% mediana',np.median(q),'zona A',q[i],'max',q.min())
