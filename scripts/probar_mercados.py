"""Prueba rápida de los mercados nuevos: calidad de los datos y una estrategia conocida en cada uno."""
import json
import sys
import warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
import numpy as np
from minero.data.store import m1
from minero.strategy import backtest
from minero.validate import sesiones, st_periodo
from minero import profiles

p = profiles.cargar("dinero_real")
base = json.load(open("strategies/zona_de_ruido_A.json", encoding="utf-8"))
from minero.config import STORE_DIR
for sym in sys.argv[1:]:
    if not (STORE_DIR / f"{sym}_M1.parquet").exists():
        print(f"== {sym}: sin datos, se salta"); continue
    d = m1(sym)
    ses = sesiones(sym)
    por_dia = d.groupby("tday").size()
    print(f"== {sym}: {len(d):,} velas, {d.ts.min()} a {d.ts.max()}, {len(ses)} sesiones completas; "
          f"velas por sesión mediana {int(por_dia.median())}; precio último {d.c.iloc[-1]}")
    s = dict(base); s["simbolo"] = sym; s.pop("stop", None); s["stop"] = {"atr": 2.0}
    tr = backtest(s, perfil=p)
    for k in ("IS", "OOS", "CIEGO"):
        st = st_periodo(tr, sym, k)
        print(f"   zona de ruido A ({k}): ops {st['ops']}, PF {st.get('pf')}, neto {st.get('neto')}, DD {st.get('dd')}")
