"""Antes de mirar los años guardados: qué puede y qué no puede concluir la prueba. Solo usa 2022+ del panel (datos ya vistos)."""
import json,sys,numpy as np
d=json.load(open(sys.argv[1])); F=np.array(d['fechas'])
E=[s for s in d['estrategias'] if s['simbolo'] in('NQ','ES')]
N=[s['nombre'] for s in E]
X=np.array([np.diff(np.r_[0,s['equity']]) for s in E],float).T
m=F>=20220101; X=X[m]; X=X/X.std(0)            # en unidades de riesgo
mu=X.mean(0); A=np.sqrt(252)
rng=np.random.default_rng(1)
def bloques(n,b=5): 
    st=rng.integers(0,len(X)-b,(n//b+1)); return np.concatenate([np.arange(i,i+b) for i in st])[:n]
def sims(n,edge,K=4000):
    Z=X-mu*(1-edge); z=np.empty((K,X.shape[1]))
    for k in range(K):
        y=Z[bloques(n)]; z[k]=y.mean(0)/(y.std(0)+1e-9)*np.sqrt(n)
    return z
C=np.corrcoef(X.T); print('correlacion media',round((C.sum()-len(C))/(len(C)**2-len(C)),2),'n efectivo',round(len(C)**2/C.sum(),1))
print('sharpe 2022+ mediana',np.round(np.median(mu)*A,2))
for tit,n in (('2014-oct2016',710),('2011-oct2016',1460)):
    z0=sims(n,0);zh=sims(n,.5);z1=sims(n,1)
    for corte in(1.0,1.28,1.645):
        c0=(z0>corte).sum(1)
        print(tit,'corte',corte,'pasan sin ventaja',c0.mean().round(1),'p95',np.percentile(c0,95),'| media ventaja',(zh>corte).sum(1).mean().round(1),'| toda',(z1>corte).sum(1).mean().round(1),'| P(PF<1) toda',(z1<0).mean().round(3),'media',(zh<0).mean().round(3),'nada',(z0<0).mean().round(3))
    i=N.index('zona_de_ruido_A'); print('  zona A pasa(1.28): nada/media/toda',[(q[:,i]>1.28).mean().round(2) for q in(z0,zh,z1)])
