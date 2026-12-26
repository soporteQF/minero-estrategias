"""Zona A cerrando la mitad contra la original, evaluaciones 50K a la misma velocidad, 2014 a jul-2016. evalua.py k K salida"""
import sys,pickle; sys.path.insert(0,'datos/validacion-rapida/taller')
from comun import *
from minero.prop import reglas as RG
from minero.prop.adaptar import historial_de,_ses
from minero.prop.simulador import simular as sim,caminos
from minero.ajustar import FIRMAS
q={v['nombre']:v['spec'] for v in LISTA}; k,K0,sal=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
R=[{**RG.cargar(i),"fondeada":None} for i in FIRMAS]
from comun import _modo; _modo[0]='hoy'; S._MEMO_BT.clear(); h0,h1=historial_de(q['zona_de_ruido_A']),historial_de(q['zona_de_ruido_A_mitad']); _modo[0]='normal'
def curva(h,mic,pool,K,seed):
    o=[]
    for m in mic:
        x=[]
        for r in R:
            z=sim(h,r,dict(micros=m,stop_dia=0,meta_dia=0),None,caminos(pool,K,_ses(r),seed=seed)); x.append((z['pasa_pct'],z['ses_pasar_med'] if z['pasa_pct']>0 else np.nan))
        s=[b for _,b in x if b==b]
        if s: o.append((float(np.mean(s)),float(np.mean([a for a,_ in x])),m))
    return o
def comp(p0,p1,K,seed):
    a=curva(h0,(1,2,3,4,6,8,12),p0,K,seed); b=curva(h1,(2,4,6,8),p1,K,seed); xs=sorted((s,p) for s,p,_ in a); F=[]
    for s,p,m in b:
        o=float(np.interp(s,[x[0] for x in xs],[x[1] for x in xs])) if xs[0][0]<=s<=xs[-1][0] else None
        F.append(dict(unidades=m,sesiones=round(s,1),mitad=round(p,1),original=None if o is None else round(o,1)))
    return F,a
p0=h0.indices(*LIMPIA); p1=h1.indices(*LIMPIA); out={}
if k==0: out['base']=comp(p0,p1,500,3); out['pool']=(len(p0),len(p1)); print(out)
sem=[]
for r in range(32):
    if r%K0!=k: continue
    g=np.random.default_rng(500+r); st=g.integers(0,len(p0)-20,len(p0)//20+1); ix=np.concatenate([np.arange(i,i+20) for i in st])[:len(p0)]
    F,_=comp(p0[ix],p1[ix],200,3); sem.append([f['mitad']-f['original'] for f in F if f['original'] is not None])
out['remuestreo']=sem; pickle.dump(out,open(sal,'wb'))
