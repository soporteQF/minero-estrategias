"""Pruebas extra desde 2022: entrada tarde, reloj corrido y ruido. Uso: extras.py tarea k K salida"""
import sys,pickle; sys.path.insert(0,'datos/validacion-rapida/taller')
from comun import *
import comun
from minero.data import store
tarea,k,K,sal=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
V=[v for v in LISTA if v['grupo']!='version_gestion' and v['spec'].get('simbolo','NQ') in('NQ','ES')]; A,B=20220101,20991231; out={}
s0=S.simular; ret=[0]
def sim(v,a):
    n=ret[0]
    if n:
        a=dict(a)
        for c in('sig','lvl','sd','td','tr_act','tr_dist'):
            x=np.empty_like(a[c]); x[n:]=a[c][:-n]; x[:n]=0 if c=='sig' else np.nan; a[c]=x
        a['rel_last']=a['rel_last']+n
    return s0(v,a)
S.simular=sim
def pf(t,sy): q=stats(corta(t,A,B),sesiones(sy,A,B)); return [q['ops'],q['pf'],q['neto']]
if tarea=='tarde':
    for i,v in enumerate(V):
        if i%K!=k: continue
        sy=v['spec']['simbolo']; o={}
        for n in(0,1,2,5): ret[0]=n; o[n]=pf(corre(v['spec']),sy)
        out[v['nombre']]=o
if tarea=='reloj':
    OFF={'M5':(1,2,3),'M15':(3,5,10),'M30':(5,10,20)}
    for i,v in enumerate(V):
        if i%K!=k: continue
        sy=v['spec']['simbolo']; o={}
        for n in OFF[v['spec']['tf']]:
            store.RTH_OPEN=570+n; store.barras.cache_clear(); S._CACHE_IND.clear(); o[n]=pf(corre(v['spec']),sy)
        out[v['nombre']]=o
if tarea=='ruido':
    for run in range(20):
        if run%K!=k: continue
        for sy in('NQ','ES'):
            d=store.m1(sy); d=d.loc[d.tday>=20210901].reset_index(drop=True).copy(); r=np.random.default_rng(100+run)
            rg=pd.Series(d.h.values-d.l.values).rolling(60,min_periods=1).mean().values; m=r.random(len(d))<.3
            for c in'ohlc': d[c]=d[c].values+r.uniform(-.25,.25,len(d))*rg*m
            d['h']=d[['o','h','l','c']].max(axis=1); d['l']=d[['o','h','l','c']].min(axis=1)
            for v in V:
                if v['spec']['simbolo']==sy: out.setdefault(v['nombre'],[]).append(pf(corre(v['spec'],m1df=d),sy))
pickle.dump(out,open(sal,'wb')); print('ok')
