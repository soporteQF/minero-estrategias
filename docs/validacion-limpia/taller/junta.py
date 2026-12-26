"""Une todo, aplica los niveles de confianza de criterio.md y escribe resultados.json, tabla.md y los archivos para el panel."""
import pickle,glob,json,sys,os,numpy as np,pandas as pd
C,panel,dest=sys.argv[1:4]; R=[];D={}
for f in sorted(glob.glob(C+'/l_*.pkl')): r,d=pickle.load(open(f,'rb')); R+=r; D.update(d)
def j(t):
    o={}
    for f in sorted(glob.glob(f'{C}/x_{t}_*.pkl')):
        for k,v in pickle.load(open(f,'rb')).items(): o[k]=o.get(k,[])+v if t=='ruido' else v
    return o
T,Q,N=j('tarde'),j('reloj'),j('ruido'); d=json.load(open(panel)); tit=d['titulos']; cl=lambda x:None if x is None or x!=x or abs(x)==np.inf else float(x)
out=[]
for r in R:
    n=r['nombre']; e=dict(nombre=n,titulo=tit.get(n,n),grupo=r['grupo'],pruebas={})
    if r['limpia']=='sin datos': e.update(confianza='sin datos'); e['pruebas']['anios_nuevos']=dict(estado='sin datos'); out.append(e); continue
    e['pruebas']['anios_nuevos']=dict(estado=r['limpia'],periodo='ene 2014 a jul 2016',**{k:(cl(r[k]) if not isinstance(r[k],(list,dict)) else r[k]) for k in('ops','pf','pf_ic90','neto','dd','racha','acierto','sharpe','p_gana','p_si_igual','sharpe_2022','pf_2022','pf_epoca','neto_epoca','anios') if k in r},media_op=r['media_op'],media_op_siempre=r.get('media_op_siempre'))
    h=r['hermano']; e['pruebas']['mercado_hermano']=dict(estado=h['estado'],mercado='ES' if True else '',ops=h['ops'],pf=cl(h['pf']),neto=h['neto'])
    ex=[h['estado']=='pasa']
    if n in T:
        t=T[n]; a=bool(t[2][1]>=1.05 and t[2][2]>=.5*t[0][2]); e['pruebas']['entrada_tarde']=dict(estado='pasa' if a else 'falla',pf={f'{k} min':cl(v[1]) for k,v in t.items()}); ex.append(a)
        q=[v[1] for v in Q[n].values() if v[0]>0]
        if q: b=bool(np.median(q)>=1.05); e['pruebas']['reloj_corrido']=dict(estado='pasa' if b else 'falla',pf_mediano=round(float(np.median(q)),3)); ex.append(b)
        else: e['pruebas']['reloj_corrido']=dict(estado='no aplica')
        x=np.array([v[1] for v in N[n]],float); c=bool((x>1).mean()>=.8); e['pruebas']['ruido']=dict(estado='pasa' if c else 'falla',pf_mediano=round(float(np.median(x)),3),pf_min=round(float(x.min()),3),corridas=len(x)); ex.append(c)
    l=r['limpia']; full=n in T
    e['confianza']='alerta' if l=='falla' else 'alto' if l=='pasa' and all(ex) and full else 'medio' if l=='pasa' or (l=='duda' and all(ex) and full) else 'bajo'
    if not full: e['confianza']='solo comparación'
    out.append(e)
sp={v['nombre']:v['spec'] for v in json.load(open('datos/validacion-rapida/lista-congelada.json'))['estrategias']}
for e in out:
    if 'mercado_hermano' in e['pruebas']: e['pruebas']['mercado_hermano']['mercado']='ES' if sp[e['nombre']]['simbolo']=='NQ' else 'NQ'
json.dump(dict(generado='2026-12-26',criterio='docs/validacion-limpia/criterio.md',estrategias=out),open('datos/validacion-rapida/resultados.json','w'),ensure_ascii=False,indent=1,allow_nan=False)
os.makedirs(dest,exist_ok=True)
for e in out:
    p=e['pruebas']['anios_nuevos']
    if p['estado']=='sin datos': continue
    pf=f"{p['pf']:.2f}".replace('.',','); ini={'pasa':'Pasa','duda':'En duda, no es un fallo','falla':'Alerta'}[p['estado']]
    json.dump(dict(estado='pasa' if p['estado']=='pasa' else 'no_pasa',veredicto=p['estado'],periodo=p['periodo'],texto=f"{ini}: {int(p['ops'])} operaciones entre {p['periodo'].replace(' a ',' y ')}, factor de beneficio {pf}. Confianza de todas las pruebas: {e['confianza']}.",ops=p['ops'],pf=p['pf'],neto=p['neto'],dd=p['dd'],confianza=e['confianza']),open(f"{dest}/{e['nombre']}.json",'w'),ensure_ascii=False,indent=1)
L=[]
for g in('papel','biblioteca'):
    for e in sorted([e for e in out if e['grupo']==g and e['confianza']!='sin datos'],key=lambda e:(dict(alto=0,medio=1,bajo=2,alerta=3)[e['confianza']],-e['pruebas']['anios_nuevos']['pf'])):
        p=e['pruebas']; a=p['anios_nuevos']; L.append(f"| {g[:3]} | {e['titulo']} (`{e['nombre']}`) | {a['estado']} | {int(a['ops'])} | {a['pf']:.2f} ({a['pf_ic90'][0]:.2f}-{a['pf_ic90'][1]:.2f}) | {a['pf_epoca']:.2f} | {a['neto']:.0f} | {a['dd']:.0f} | {a['racha']} | {100*a['p_gana']:.0f} | {a['pf_2022']:.2f} | {p['mercado_hermano']['pf']:.2f} | {p['entrada_tarde']['pf']['2 min']:.2f}{'' if p['entrada_tarde']['estado']=='pasa' else ' x'} | {p['reloj_corrido'].get('pf_mediano','n/a')}{' x' if p['reloj_corrido']['estado']=='falla' else ''} | {p['ruido']['pf_min']} | {e['confianza']} |")
open('datos/validacion-rapida/taller/tabla.md','w').write('\n'.join(L)); print('\n'.join(L))
P=[e['nombre'] for e in out if e['grupo']=='papel' and e['nombre'] in D]; X=pd.DataFrame({n:D[n] for n in P}).fillna(0); C2=X.corr(); print('corr media',(C2.values.sum()-len(P))/(len(P)**2-len(P)),'n efectivo',len(P)**2/C2.values.sum())
ps=[e['nombre'] for e in out if e['grupo']=='papel' and e['pruebas']['anios_nuevos']['estado']=='pasa']; print('pasan',len(ps),C2.loc['zona_de_ruido_A',ps].round(2).to_dict())
Z=X/X.std(); g=Z.mean(axis=1); print('grupo t',g.mean()/g.std()*len(g)**.5,'sharpe',g.mean()/g.std()*252**.5,'mediana sharpe clean',np.median([e['pruebas']['anios_nuevos']['sharpe'] for e in out if e['grupo']=='papel' and 'sharpe' in e['pruebas']['anios_nuevos']]),'2022',np.median([e['pruebas']['anios_nuevos']['sharpe_2022'] for e in out if e['grupo']=='papel' and 'sharpe' in e['pruebas']['anios_nuevos']]))
