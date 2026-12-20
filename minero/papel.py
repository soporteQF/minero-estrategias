"""Seguimiento en papel y detección de deterioro.

Cada estrategia guarda una "banda" esperada, calculada con su historia validada (remuestreo por
bloques de días): para cada número de sesiones k, el resultado acumulado típico (p50), el malo (p5)
y la caída máxima que solo empeora en el 5 % de los caminos. Cada noche se compara lo que la
estrategia hizo en papel desde su alta contra esa banda.
"""
import numpy as np
import pandas as pd
from .strategy import backtest
from .metrics import diario
from .validate import sesiones, recorte

HORIZONTE = 250


def banda(dias_pnl: np.ndarray, caminos=3000, bloque=5, seed=21):
    rng = np.random.default_rng(seed)
    n = len(dias_pnl)
    acum = np.empty((caminos, HORIZONTE)); dd = np.empty((caminos, HORIZONTE))
    for j in range(caminos):
        st = rng.integers(0, n - bloque, size=HORIZONTE // bloque + 1)
        x = np.concatenate([dias_pnl[i:i + bloque] for i in st])[:HORIZONTE]
        eq = np.cumsum(x)
        acum[j] = eq
        dd[j] = np.minimum.accumulate(eq - np.maximum.accumulate(np.r_[0.0, eq])[1:])
    return dict(p1=np.percentile(acum, 1, axis=0).round(1).tolist(),
                p5=np.percentile(acum, 5, axis=0).round(1).tolist(),
                p25=np.percentile(acum, 25, axis=0).round(1).tolist(),
                p50=np.percentile(acum, 50, axis=0).round(1).tolist(),
                dd_p95=np.percentile(dd, 5, axis=0).round(1).tolist(),
                dd_p99=np.percentile(dd, 1, axis=0).round(1).tolist())


def banda_de(spec, perfil, hasta_tday):
    sym = spec.get("simbolo", "NQ")
    tr = backtest(spec, perfil=perfil)
    d = diario(recorte(tr, 20170101, hasta_tday), sesiones(sym, 20170101, hasta_tday))
    return banda(d.values)


def seguir(spec, perfil, alta_tday):
    """Operaciones en papel desde alta_tday (incluido) hasta el último dato. Devuelve (dias, trades)."""
    sym = spec.get("simbolo", "NQ")
    tr = backtest(spec, perfil=perfil)
    tr = tr[tr.tday >= alta_tday]
    ses = sesiones(sym, alta_tday, 20991231)
    d = diario(tr, ses)
    ops = tr.groupby("tday").size().reindex(ses, fill_value=0)
    return [(int(t), float(d[t]), int(ops[t])) for t in ses], tr


def diagnostico(dias, b, min_ses=10, ses_viva=20):
    """Compara el papel con la banda. Devuelve (estado_sugerido, texto).
    Retiro: peor que el 1 % de los caminos simulados (acumulado o caída). Entre el 1 % y el 5 % es solo
    una alerta: revisar cada día no debe retirar estrategias sanas por mala suerte."""
    k = len(dias)
    if k == 0:
        return None, "sin sesiones en papel todavía"
    pnl = np.array([p for _, p, _ in dias])
    eq = np.cumsum(pnl)
    dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
    i = min(k, HORIZONTE) - 1
    acum = float(eq[-1])
    txt = (f"{k} sesiones en papel: acumulado {acum:.0f} USD (esperado {b['p50'][i]:.0f}, malo {b['p5'][i]:.0f}); "
           f"caída {dd:.0f} (límite {b['dd_p95'][i]:.0f})")
    if k >= min_ses and (acum < b["p1"][i] or dd < b["dd_p99"][i]):
        return "retirada", "deterioro: " + txt + f"; límites de retiro {b['p1'][i]:.0f} y {b['dd_p99'][i]:.0f}"
    if acum < b["p5"][i] or dd < b["dd_p95"][i]:
        return "alerta", "ALERTA, peor de lo esperado: " + txt
    if k >= ses_viva and acum >= b["p25"][i]:
        return "viva", "incubación superada: " + txt
    return None, txt
