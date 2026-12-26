"""Lee los archivos de 15 años en hora de Nueva York y con las mismas columnas del almacén. Solo desde sep-2013 (2011-2013 es reserva)."""
import numpy as np, pandas as pd
R='datos/raw/parquet_15y/'
def leer(sym,anios):
    P=[]
    for y in anios:
        d=pd.read_parquet(f'{R}{sym.lower()}_1min_{y}.parquet'); d.columns=[c.lower() for c in d.columns]
        d['ts']=pd.to_datetime(d['date']+' '+d['time']); P.append(d)
    d=pd.concat(P,ignore_index=True)
    if sym=='ES': d['ts']=d.ts.dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.tz_localize(None)
    d=d.rename(columns=dict(open='o',high='h',low='l',close='c',volume='v'))[['ts','o','h','l','c','v']]
    n0=len(d); d=d.drop_duplicates('ts').sort_values('ts').reset_index(drop=True)
    d['tday']=(d.ts+pd.Timedelta(hours=6)).dt.strftime('%Y%m%d').astype(int); d['mod']=(d.ts.dt.hour*60+d.ts.dt.minute).astype('int16')
    d.attrs['dup']=n0-len(d); return d
