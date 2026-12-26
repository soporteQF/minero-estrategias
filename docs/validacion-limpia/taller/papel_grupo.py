"""Papel en grupo: cuántas sesiones para distinguir 'el conjunto rinde como prometía' de 'no tiene ventaja'. Solo 2022+."""
import json,sys,numpy as np
d=json.load(open(sys.argv[1])); F=np.array(d['fechas'])
E=[s for s in d['estrategias'] if s['simbolo'] in('NQ','ES')]; N=[s['nombre'] for s in E]
X=np.array([np.diff(np.r_[0,s['equity']]) for s in E],float).T[F>=20220101]; X=X/X.std(0); mu=X.mean(0)
C=np.corrcoef(X.T); iA=N.index('zona_de_ruido_A')
print('correlacion con zona A',{n[:26]:round(C[iA,j],2) for j,n in enumerate(N)})
def ses(sh_d,a=1.645,b=.842): return int(np.ceil(((a+b)/sh_d)**2))
g=X.mean(1); print('grupo igual riesgo sharpe',round(g.mean()/g.std()*252**.5,2),'sesiones detectar (5%/80%)',ses(g.mean()/g.std()))
ind=[ses(x) if x>0 else 9999 for x in mu]; print('individual mediana',np.median(ind),'min',min(ind),'zonaA',ind[iA], 'con media ventaja grupo',ses(.5*g.mean()/g.std()))
# grupo descontando que 2022+ esta inflado: peso minimo varianza ingenuo por familias (corr>0.5)
fam=[];
for j in np.argsort(-mu):
    for f in fam:
        if C[f[0],j]>.5: f.append(j); break
    else: fam.append([j])
h=np.mean([X[:,f].mean(1)/X[:,f].mean(1).std() for f in fam],0); print('familias',len(fam),[len(f) for f in fam],'sharpe',round(h.mean()/h.std()*252**.5,2),'sesiones',ses(h.mean()/h.std()),'media ventaja',ses(.5*h.mean()/h.std()))
