import sys; sys.path.insert(0,'datos/validacion-rapida/taller')
from comun import *
import os
q={v['nombre']:v['spec'] for v in LISTA}
for n in('zona_de_ruido_A','VWAP_Dual_M5','gen_e463d7b7b4'):
    sy=q[n]['simbolo']; t=corre(q[n]); d=sesiones(sy,20170101,20181231); r=stats(corta(t,20170101,20181231),d)
    e=stats(corta(t,20240101,20261223),sesiones(sy,20240101,20261223)) if 'ctl' not in os.environ['MINERO_DATA'] else {}
    print(os.environ['MINERO_DATA'][-5:],n,'2017-18:',r['ops'],r['pf'],r['neto'],len(d),'| 2024+:',e.get('ops'),e.get('pf'))
