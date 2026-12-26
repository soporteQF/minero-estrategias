import json,sys,hashlib,copy
panel,mit,out,commit,commit_aj=sys.argv[1:6]
d=json.load(open(panel)); import sqlite3
db=sqlite3.connect(sys.argv[6]); db.row_factory=sqlite3.Row
def h(s): return hashlib.sha256(json.dumps({k:v for k,v in s.items() if k not in('nombre','descripcion')},sort_keys=True).encode()).hexdigest()[:16]
V=[];vist=set()
for r in db.execute("select * from estrategias where estado!='retirada' order by id"):
    s=json.loads(r['spec']); V.append(dict(nombre=r['nombre'],grupo='papel',spec=s,sha=h(s))); vist.add(h(s))
papel_h=set(vist)
bib={r['huella']:r for r in db.execute('select * from biblioteca')}
n=0
for uso in('real','evaluacion','fondeada'):
    k=0
    for q in sorted(d['biblioteca']['rankings'][uso],key=lambda q:q['puesto']):
        r=bib.get(q['huella'])
        if r is None or r['simbolo'] not in('NQ','ES'): continue
        s=json.loads(r['spec']); 
        if h(s) in papel_h: continue
        k+=1
        if h(s) not in vist: V.append(dict(nombre=r['nombre'],grupo='biblioteca',uso=uso,puesto=q['puesto'],spec=s,sha=h(s))); vist.add(h(s))
        if k==5: break
for v in json.load(open(mit))['versiones']: V.append(dict(nombre=v['nombre'],grupo='version_gestion',base=v['base'],spec=v['spec'],sha=h(v['spec'])))
json.dump(dict(fecha=__import__('datetime').datetime.now(__import__('datetime').UTC).isoformat(),commit_main=commit,commit_ajuste_general=commit_aj,estrategias=V),open(out,'w'),ensure_ascii=False,indent=1)
for g in('papel','biblioteca','version_gestion'): print(g,[v['nombre'] for v in V if v['grupo']==g])
