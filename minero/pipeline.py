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


def _referencias_biblioteca(c, sym, p, log):
    """Resultado diario 2017-2023 (lo que ya se usa para agrupar la biblioteca) de las estrategias guardadas del
    mismo mercado, para no gastar el examen en clones de ideas que ya están."""
    if c is None:
        return []
    try:
        # hasta 3 por familia de la biblioteca (NQ tiene 147 en 19 familias): casi el mismo criterio, un tercio del tiempo
        filas = c.execute("SELECT spec, familia FROM biblioteca WHERE simbolo=? ORDER BY rowid", (sym,)).fetchall()
    except Exception:
        return []
    cuenta, elegidas = {}, []
    for sp, fam in filas:
        if fam is None or cuenta.get(fam, 0) < 3:
            elegidas.append((sp,)); cuenta[fam] = cuenta.get(fam, 0) + 1
    filas = elegidas
    a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    dias = sesiones(sym, a, b)
    out = []
    for (sp,) in filas:
        try:
            out.append(diario_en(recorte(backtest(json.loads(sp), perfil=p), a, b), dias).values)
        except Exception as ex:
            log(f"  biblioteca: una estrategia no se pudo simular para comparar ({ex})")
    return out


def correr(perfil="dinero_real", islas=4, poblacion=50, generaciones=20, semilla=1, procesos=4,
           max_examen=25, sym="NQ", inicial=None, tfs=("M5", "M15", "M30"), carpeta=None, pruebas_previas=0,
           conf=None, conexion=None):
    """pruebas_previas: estrategias evaluadas por las búsquedas anteriores (registro.pruebas_acumuladas).
    El Sharpe deflactado de cada candidata cuenta las de esta búsqueda más todas las anteriores.
    conf / conexion: con minero.json -> busqueda -> filones -> activo, la búsqueda reparte las islas por filón,
    premia lo distinto, no gasta el examen en clones y aprende qué piezas fallan (filones.py)."""
    p = profiles.cargar(perfil)
    from . import filones as FL
    from .generator import usar_filones
    cf = FL.conf_de(conf)
    usar_f = bool(conf and cf.get("activo"))
    carpeta = Path(carpeta or RESULTS_DIR / f"busqueda_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}_s{semilla}")
    carpeta.mkdir(parents=True, exist_ok=True)
    log_f = open(carpeta / "log.txt", "a", encoding="utf-8")
    def log(m):
        print(m, flush=True); log_f.write(m + "\n"); log_f.flush()
    log(f"Perfil {perfil}; islas {islas} x {poblacion}, {generaciones} generaciones, semilla {semilla}")
    fil_islas, ref, est = None, None, None
    if usar_f:
        from .generator import BLOQUES, _cond_regimen
        est = FL.cargar()
        regimen = any(f is _cond_regimen for f, _ in BLOQUES)
        usar_filones(True, sym, FL.pesos_piezas(est, sym, conf))
        fil_islas = FL.elegir_islas(islas, sym, semilla, est, conf, regimen=regimen)
        log(f"Filones por isla: {', '.join(fil_islas)} ({FL.resumen(sym, est, conf) or 'sin historia todavía'})")
        if conexion is not None and cf.get("premio_distinto", 0) > 0:
            try:
                ref = FL.referencias(conexion, conf, sym, log)
                ref["peso"] = float(cf["premio_distinto"])
            except Exception as ex:
                log(f"  filones: sin referencias para premiar lo distinto ({ex})")
    else:
        usar_filones(False)
    vistos = evolucionar(semilla=semilla, islas=islas, poblacion=poblacion, generaciones=generaciones,
                         sym=sym, perfil=p, objetivo=p["filtros"]["is"], procesos=procesos, inicial=inicial,
                         log=log, tfs=tfs, filones_islas=fil_islas, ref=ref)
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
    revisadas = []          # para filones: hasta dónde llegó cada candidata revisada
    umbral = ((conf or {}).get("diversidad") or {}).get("correlacion_max", 0.6)
    bib = _referencias_biblioteca(conexion, sym, p, log) if usar_f else []
    examinadas_d = []       # resultado diario 2017-2023 de las ya examinadas en esta búsqueda
    clones = 0
    a_io, b_io = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    dias_io = sesiones(sym, a_io, b_io)
    from .biblioteca import corr_max
    for sc, st, s in cand:
        if examinadas >= max_examen:
            break
        s = dict(s); s["nombre"] = f"gen_{huella(s)}"
        R, _ = validar(s, perfil, n_pruebas=n_total, rapido=True)
        if not R["embudo_basico"]:
            filas.append(dict(nombre=s["nombre"], puntaje=round(sc, 3), etapa="IS/OOS", **{f"is_{k}": R["IS"].get(k) for k in ("pf", "ops", "neto")},
                              **{f"oos_{k}": R["OOS"].get(k) for k in ("pf", "neto")}))
            revisadas.append(dict(spec=s, etapa="is"))
            continue
        es_clon = False
        if usar_f:
            # ¿ya está en la biblioteca o ya se examinó hoy? (parecido diario en 2017-2023, como las familias)
            d = diario_en(recorte(backtest(s, perfil=p), a_io, b_io), dias_io).values
            # repetir una ya examinada hoy no aporta nada; el clon de una de la biblioteca puede ser una versión
            # mejor, así que se examinan unos pocos ('max_clones')
            repetida = corr_max(d, examinadas_d) > umbral
            es_clon = repetida or corr_max(d, bib) > umbral
            if repetida or (es_clon and clones >= cf.get("max_clones", 3)):
                filas.append(dict(nombre=s["nombre"], puntaje=round(sc, 3), etapa="clon (sin examen)"))
                revisadas.append(dict(spec=s, etapa="embudo"))
                continue
            clones += int(es_clon)
            examinadas_d.append(d)
        examinadas += 1
        R, _ = validar(s, perfil, n_pruebas=n_total)
        revisadas.append(dict(spec=s, etapa=("clon" if es_clon else "nueva") if R["aprobada"] else ("robusta" if R["robusta"] else "embudo")))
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
    if usar_f:
        nuevas = [rv["spec"]["nombre"] for rv in revisadas if rv["etapa"] == "nueva"]
        resumen_run.update(filones_islas=fil_islas, ideas_nuevas=len(nuevas), nombres_ideas_nuevas=nuevas,
                           clones_aprobados=sum(1 for rv in revisadas if rv["etapa"] == "clon"))
        try:
            FL.registrar(sym, vistos, revisadas, conf, est, islas=fil_islas)
        except Exception as ex:
            log(f"  filones: no se pudo guardar lo aprendido ({ex})")
    usar_filones(False)     # lo que siga en la corrida (afinar, ajuste) usa el generador de siempre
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
