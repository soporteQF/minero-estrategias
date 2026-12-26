"""Corre una estrategia con costos 'hoy' (mismo % que hoy), 'epoca' (1 tick real + 4,50 USD por contrato grande) o 'normal' (los del minero)."""
import json,numpy as np,pandas as pd
import minero.strategy as S
from minero import profiles
from minero.config import SPECS
from minero.metrics import stats,diario
from minero.validate import sesiones
PERFIL=profiles.cargar('dinero_real'); GRANDE={'NQ':20.,'ES':50.,'YM':5.}
LISTA=json.load(open('datos/validacion-rapida/lista-congelada.json'))['estrategias']
LIMPIA=(20140102,20160729); _sim=S.simular; _modo=['normal']; _ctx={}
def simular(v,a):
    if _modo[0]=='hoy': a=dict(a,esc=v[3]/v[3][-1])
    if _modo[0]=='epoca': a=dict(a,comm=0.)
    return _sim(v,a)
S.simular=simular
def corre(spec,modo='normal',sym=None,m1df=None):
    _modo[0]=modo; S._MEMO_BT.clear(); sy=sym or spec.get('simbolo','NQ')
    t=S.backtest(spec,simbolo=sym,perfil=PERFIL,m1df=m1df); _modo[0]='normal'
    if modo=='epoca' and len(t):
        d=S.m1(sy); raw=pd.Series((d.c/d.raw_c).values,index=d.ts.values); raw=raw[~raw.index.duplicated()]
        px=t.px_ent.values/raw.reindex(t.entrada.values).values; pv=float(d.c.values[-1])*SPECS[sy]['pv']
        t['pnl']=t.pnl.values-4.5/(GRANDE[sy]*px)*pv
    return t
def corta(t,a,b): return t[(t.tday>=a)&(t.tday<=b)]
def boot(x,K=10000,b=5,seed=1):
    r=np.random.default_rng(seed); x=np.asarray(x,float); n=len(x); st=r.integers(0,n-b+1,(K,n//b+1)); c=np.r_[0,np.cumsum(x)]
    return (c[st+b]-c[st]).sum(1)/((n//b+1)*b)
