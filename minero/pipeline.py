"""Embudo completo: generar -> filtrar IS -> filtrar OOS -> examen de robustez -> ciego -> guardar.

Uso:
  python -m minero.pipeline --perfil dinero_real --islas 4 --poblacion 50 --generaciones 20 --semilla 1
"""
import argparse
import json
import time
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from .config import RESULTS_DIR
from .generator import evolucionar, huella, complejidad
from .validate import validar, resumen, sesiones, recorte, PERIODOS
from .metrics import diario_en, pbo
from .strategy import backtest
from . import profiles

# solo los avisos numéricos esperables (medias de listas vacías, divisiones por cero en métricas); antes se
# silenciaba cualquier RuntimeWarning
warnings.filterwarnings("ignore", category=RuntimeWarning,
                        message=r".*(invalid value|divide by zero|Mean of empty slice|Degrees of freedom|overflow).*")


def correr(perfil="dinero_real", islas=4, poblacion=50, generaciones=20, semilla=1, procesos=4,
           max_examen=25, sym="NQ", inicial=None, tfs=("M5", "M15", "M30"), carpeta=None, pruebas_previas=0):
    """pruebas_previas: estrategias evaluadas por las búsquedas anteriores (registro.pruebas_acumuladas).
    El Sharpe deflactado de cada candidata cuenta las de esta búsqueda más todas las anteriores."""
    p = profiles.cargar(perfil)
    carpeta = Path(carpeta or RESULTS_DIR / f"busqueda_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}_s{semilla}")
    carpeta.mkdir(parents=True, exist_ok=True)
    log_f = open(carpeta / "log.txt", "a", encoding="utf-8")
    def log(m):
        print(m, flush=True); log_f.write(m + "\n"); log_f.flush()
    log(f"Perfil {perfil}; islas {islas} x {poblacion}, {generaciones} generaciones, semilla {semilla}")
    vistos = evolucionar(semilla=semilla, islas=islas, poblacion=poblacion, generaciones=generaciones,
                         sym=sym, perfil=p, objetivo=p["filtros"]["is"], procesos=procesos, inicial=inicial,
                         log=log, tfs=tfs)
    n_pruebas = len(vistos)
    n_total = int(pruebas_previas) + n_pruebas
    cand = sorted([v for v in vistos.values() if v[0] > 0], key=lambda x: -x[0])
    log(f"Evaluadas {n_pruebas} ({n_total} contando las búsquedas anteriores); con puntaje positivo en IS: {len(cand)}")
    # PBO del lote: ¿el mejor en una mitad de los datos sigue arriba en la otra?
    top = cand[:60]
    if len(top) >= 4:
        a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
        dias = sesiones(sym, a, b)
        M = np.column_stack([diario_en(recorte(backtest(s, perfil=p), a, b), dias).values for _, _, s in top])
        prob = pbo(M, 8)
        log(f"PBO del lote (top {len(top)}, 2017-2023): {prob:.2f}  (menos de 0,5 es aceptable; cerca de 0 es ideal)")
    else:
        prob = np.nan
    filas = []
    aprobadas = []
    examinadas = 0
    for sc, st, s in cand:
        if examinadas >= max_examen:
            break
        s = dict(s); s["nombre"] = f"gen_{huella(s)}"
        R, _ = validar(s, perfil, n_pruebas=n_total, rapido=True)
        if not R["embudo_basico"]:
            filas.append(dict(nombre=s["nombre"], puntaje=round(sc, 3), etapa="IS/OOS", **{f"is_{k}": R["IS"].get(k) for k in ("pf", "ops", "neto")},
                              **{f"oos_{k}": R["OOS"].get(k) for k in ("pf", "neto")}))
            continue
        examinadas += 1
        R, _ = validar(s, perfil, n_pruebas=n_total)
        log(resumen(R))
        fila = dict(nombre=s["nombre"], puntaje=round(sc, 3), etapa="examen", robusta=R["robusta"], aprobada=R["aprobada"],
                    complejidad=complejidad(s), **{f"is_{k}": R["IS"].get(k) for k in ("pf", "ops", "neto", "dd", "sharpe")},
                    **{f"oos_{k}": R["OOS"].get(k) for k in ("pf", "neto", "dd", "sharpe")},
                    **{f"ciego_{k}": R["CIEGO"].get(k) for k in ("pf", "neto", "dd", "sharpe")},
                    sharpe_defl=R.get("sharpe_deflactado"))
        filas.append(fila)
        if R["aprobada"]:
            (carpeta / f"{s['nombre']}.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
            (carpeta / f"{s['nombre']}_informe.json").write_text(json.dumps(R, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
            aprobadas.append((s, R))
    pd.DataFrame(filas).to_csv(carpeta / "embudo.csv", index=False)
    resumen_run = dict(perfil=perfil, simbolo=sym, evaluadas=n_pruebas, pruebas_acumuladas=n_total, positivas_is=len(cand), examinadas=examinadas,
                       robustas=sum(1 for f in filas if f.get("robusta")), aprobadas=len(aprobadas), pbo=prob,
                       nombres_aprobadas=[s["nombre"] for s, _ in aprobadas])
    (carpeta / "resumen.json").write_text(json.dumps(resumen_run, indent=1, default=str), encoding="utf-8")
    log(json.dumps(resumen_run, default=str))
    return resumen_run, aprobadas, carpeta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--perfil", default="dinero_real")
    ap.add_argument("--islas", type=int, default=4)
    ap.add_argument("--poblacion", type=int, default=50)
    ap.add_argument("--generaciones", type=int, default=20)
    ap.add_argument("--semilla", type=int, default=1)
    ap.add_argument("--procesos", type=int, default=4)
    ap.add_argument("--max-examen", type=int, default=25)
    ap.add_argument("--tfs", default="M5,M15,M30")
    a = ap.parse_args()
    correr(a.perfil, a.islas, a.poblacion, a.generaciones, a.semilla, a.procesos, a.max_examen, tfs=tuple(a.tfs.split(",")))
