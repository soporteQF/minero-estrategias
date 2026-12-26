"""Escalera actual contra propuestas, con días de 2022+ remuestreados (bloques de 5) y ventaja quitada en parte o del todo."""
import json,sys,ast,numpy as np
from statistics import NormalDist
d=json.load(open(sys.argv[1])); F=np.array(d['fechas']); src=open(sys.argv[2]).read()
ns={'np':np}
for n in ast.parse(src).body:
    if (isinstance(n,ast.Assign) and n.targets[0].id=='ETAPAS') or (isinstance(n,ast.FunctionDef) and n.name=='consistencia'): exec(ast.get_source_segment(src,n),ns)
cons=ns['consistencia']; conf=d['config']['papel']
rng=np.random.default_rng(3); K=300; T=252; m=F>=20220101
res={}
for s in d['estrategias']:
    if s['simbolo'] not in('NQ','ES'): continue
    x=np.diff(np.r_[0,s['equity']]).astype(float)[m]; on=x!=0; mu=x.mean(); sd=x.std(ddof=1)
    ops_ses=s['evidencia'].get('ops_por_sesion') or on.mean(); w=max(1.,ops_ses/on.mean())
    exp=dict(mu=mu,sd=sd,mu_fuera=mu,sd_fuera=sd,n_fuera=len(x),ops_ses=ops_ses)
    for e in(0,.5,1):
        y=np.where(on,x-mu*(1-e)/on.mean(),0); t3=[]
        q={k:0 for k in('q15','q20','q30')}; per=[]
        for k in range(K):
            st=rng.integers(0,len(y)-5,T//5+1); z=np.concatenate([y[i:i+5] for i in st])[:T]; oo=np.cumsum((z!=0)*w); t=None
            c=np.cumsum(z)
            for n in range(5,T+1,5):         # se revisa una vez por semana
                if oo[n-1]<10: continue
                r=cons([(0,z[j],(z[j]!=0)*w) for j in range(n)],exp,25,conf)
                if r['etapa']==0: t=-n; break
                if r['etapa']>=3: t=n; break
            t3.append(t)
            for a,N in(('q15',15),('q20',20),('q30',30)):
                zz=(z[:N].mean()-mu)/(sd*np.sqrt(1/N+1/len(x))); q[a]+=NormalDist().cdf(zz)>=.05
        ok=[t for t in t3 if t and t>0]
        res[s['nombre'],e]=dict(sube=len(ok)/K,med=np.median(ok) if ok else None,**{a:b/K for a,b in q.items()},ops_ses=ops_ses)
for e in(0,.5,1):
    R=[v for (n,q),v in res.items() if q==e]
    print('ventaja',e,'sube a etapa 3 en 1 año',round(np.mean([r['sube'] for r in R]),3),'mediana sesiones',np.median([r['med'] for r in R if r['med']]),'| pasa el control corto 15/20/30',[round(np.mean([r[k] for r in R]),3) for k in('q15','q20','q30')])
    print('   zona A',res['zona_de_ruido_A',e])
print('sesiones hasta 30 ops: mediana',np.median([30/v['ops_ses'] for (n,q),v in res.items() if q==0]),'| hasta 10:',np.median([10/v['ops_ses'] for (n,q),v in res.items() if q==0]))
