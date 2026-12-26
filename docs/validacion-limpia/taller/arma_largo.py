"""Almacén largo: sep-2013 a dic-2016 del archivo de 15 años + almacén actual desde 2017. Y variante de control con 2017-2018 del archivo de 15 años."""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from base15 import *
sym,act,largo,control=sys.argv[1:5]
A=pd.read_parquet(f'{act}/{sym}_M1.parquet'); d=leer(sym,range(2013,2019)); d=d[d.tday>=20130901].reset_index(drop=True)
d['raw_c']=d.c; d['seg']=5
SP={'NQ':lambda y:-.0008,'ES':lambda y:-.0042 if y<2016 else -.0038}[sym]
pre=d[d.tday<=20161230].copy(); f=np.ones(len(pre))
for y in(2013,2014,2015,2016):
    for m in(3,6,9,12):
        t=pd.Timestamp(y,m,1); lunes=int((t+pd.Timedelta(days=(4-t.weekday())%7+14-4)).strftime('%Y%m%d'))
        if lunes>int(pre.tday.min()): f[pre.tday.values<lunes]*=1+SP(y)
x=pre.assign(k=f).merge(A[['ts','c']].drop_duplicates('ts'),on='ts',suffixes=('','_a')); x=x[x.tday>=20161220]; niv=float((x.c_a/x.c).median()); print(sym,'nivel',niv,'velas',len(x),'dispersion',float((x.c_a/x.c/niv-1).abs().median()))
for c in'ohlc': pre[c]*=f*niv
cols=['ts','o','h','l','c','v','raw_c','tday','seg','mod']
L=pd.concat([pre[cols],A[A.tday>=20170101][cols]],ignore_index=True); L.to_parquet(f'{largo}/{sym}_M1.parquet',index=False)
# control: mismas proporciones por sesion, velas del archivo de 15 años en 2017-2018
q=d[(d.tday>=20170101)&(d.tday<20190101)].copy(); j=q.merge(A[['ts','c']].drop_duplicates('ts'),on='ts',suffixes=('','_a')); k=(j.c_a/j.c).groupby(j.tday).median(); q=q[q.tday.isin(k.index)]; kk=k.reindex(q.tday).values
for c in'ohlc': q[c]*=kk
pd.concat([pre[cols],q[cols],A[A.tday>=20190101][cols]],ignore_index=True).to_parquet(f'{control}/{sym}_M1.parquet',index=False)
g=np.log(L.c.values[1:]/L.c.values[:-1]); u=L[(L.tday>=20140101)&(L.tday<20160801)]; print(len(L),L.ts.min(),L.ts.max(),'sesiones limpia',u.tday.nunique(),'mayor salto',float(np.abs(g).max()))
