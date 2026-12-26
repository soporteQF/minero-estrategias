"""La única pasada por 2014 a jul-2016. Aplica criterio.md tal cual. Uso: limpia.py parte total salida"""
import sys,copy,pickle; sys.path.insert(0,'datos/validacion-rapida/taller')
from comun import *
from minero.validate import SIEMPRE
from minero.metrics import racha_max
from statistics import NormalDist
nd=NormalDist(); k,K,sal=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; a,b=LIMPIA; R=[];DIA={}
def med(t,sy):
    u=corta(t,a,b); d=diario(u,sesiones(sy,a,b)); s=stats(u,sesiones(sy,a,b)); return u,d,s
def prueba(spec,sy=None,extra=True):
    sy=sy or spec.get('simbolo','NQ'); t=corre(spec,'hoy',sy); u,d,s=med(t,sy); o=dict(ops=s['ops'],pf=s['pf'],neto=s['neto'],dd=s['dd'],acierto=s['acierto'],sharpe=s['sharpe'],media_op=s['media_op'],racha=int(racha_max(u.pnl.values)) if len(u) else 0,
        anios={int(y):[len(g),round(float(g.pnl.sum()))] for y,g in u.groupby(u.tday//10000)})
    bt=boot(d.values); o['p_gana']=float((bt>0).mean())
    pb=boot(u.pnl.values,b=min(3,max(1,len(u)))) if len(u)>5 else None
    if len(u)>5:
        r=np.random.default_rng(2); q=u.pnl.values[r.integers(0,len(u),(4000,len(u)))]; pfb=np.where(q>0,q,0).sum(1)/np.maximum(-np.where(q<0,q,0).sum(1),1e-9); o['pf_ic90']=[round(float(x),2) for x in np.percentile(pfb,(5,95))]
    if extra:
        ue,de,se=med(corre(spec,'epoca',sy),sy); o.update(pf_epoca=se['pf'],neto_epoca=se['neto'])
    return o,d,u
for i,v in enumerate(LISTA):
    if i%K!=k: continue
    sp=v['spec']; sy=sp.get('simbolo','NQ')
    if sy not in('NQ','ES'): R.append(dict(nombre=v['nombre'],grupo=v['grupo'],limpia='sin datos')); continue
    o,d,u=prueba(sp); DIA[v['nombre']]=d
    tf=corta(corre(sp),20220101,20991231); df=diario(tf,sesiones(sy,20220101,20991231)); st=stats(tf,sesiones(sy,20220101,20991231)); sr=df.mean()/df.std(); n=len(d)
    bt=boot(d.values); se=bt.std(); p_exp=nd.cdf((d.mean()-sr*d.std())/se) if se>0 else .5
    o.update(p_si_igual=round(p_exp,4),sharpe_2022=st['sharpe'],pf_2022=st['pf'],sesiones=n)
    base=None
    if sp.get('lados')=='largo':
        s0=copy.deepcopy(sp); s0.pop('gestion',None) if v['grupo']!='version_gestion' else None; s0['entrada_larga']=copy.deepcopy(SIEMPRE); s0['orden']={'tipo':'mercado'} if sp['orden']['tipo']!='mercado' and 'nivel' in sp['orden'] and False else sp['orden']
        base=med(corre(s0,'hoy'),sy)[2]['media_op']; o['media_op_siempre']=base
    pf=o['pf'] if o['pf']==o['pf'] else 0
    if o['ops']>=30 and pf>=1.05 and o['p_gana']>=.9 and (base is None or o['media_op']>base): e='pasa'
    elif pf<1 and o['ops']>0 and p_exp<.05: e='falla'
    else: e='duda'
    o['antes_de_costos_epoca']=e
    if e=='pasa' and o['neto_epoca']<=0: e='duda'
    h,_,_=prueba(sp,'ES' if sy=='NQ' else 'NQ',False); o['hermano']=dict(ops=h['ops'],pf=h['pf'],neto=h['neto'],p_gana=h['p_gana'],estado='pasa' if (h['pf']==h['pf'] and h['pf']>=1) else 'falla')
    R.append(dict(nombre=v['nombre'],grupo=v['grupo'],limpia=e,**o)); print(k,i,flush=True)
pickle.dump((R,DIA),open(sal,'wb'))
