"""El examen de los años que nadie usó: enero de 2014 a julio de 2016, una sola vez por estrategia.

Solo lo da una estrategia que ya aprobó todo lo demás (las de la biblioteca). Es el mismo criterio con el que se
midieron las de papel el 25-dic-2026 y no se ajusta nada con su resultado:
  pasa   30 operaciones o más, factor de beneficio >= 1,05, probabilidad de ganar >= 90 % (bloques de 5 sesiones) y, si
         solo compra, ganar más por operación que entrar siempre; con los costos de entonces no puede quedar en pérdida
  falla  factor < 1 y además menos de 5 % de probabilidad de verlo si conservara lo que rinde desde 2022
  duda   todo lo demás (no es un fallo)
Confianza alta = pasa eso y las cuatro extra: mercado hermano en esos años y, desde 2022, entrar 2 minutos tarde, velas que
empiezan corridas y ruido en los precios. Con confianza alta la estrategia puede tomar el camino corto (minero/demo.py).

Los precios de esos años van en el repositorio con candado (minero/data/candado_velas.py). El trabajador los abre en cada
corrida y las aprobadas nuevas lo dan solas. Abiertos solo quedan los resultados, en estado/validacion_limpia/<nombre>.json,
y la cuenta de quién lo dio en estado/examen_limpio.json: cuantas más pasan por ahí, menos vale cada aprobado.
Los años 2011 a 2013 son la última reserva: los archivos empiezan en sep-2013 y solo para calentar indicadores.

  MINERO_EXAMEN=carpeta python -m minero.examen_limpio            # las aprobadas de NQ y ES que falten
  MINERO_EXAMEN=carpeta python -m minero.examen_limpio --procesos 4 --max 10
  python -m minero.examen_limpio --ver                            # cuántas lo dieron y cuáles faltan
"""
import argparse
import copy
import json
import os
import time
from functools import lru_cache
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from . import archivos, profiles
from .config import PRIVADO_DIR, ESTADO_DIR, SPECS
from .metrics import diario, stats

DESDE, HASTA = 20140102, 20160729
INICIO_ARCHIVO = 20130901          # antes de esto está la reserva: no se acepta
PERIODO = "ene 2014 a jul 2016"
HERMANO = {"NQ": "ES", "ES": "NQ"}
GRANDE = {"NQ": 20.0, "ES": 50.0}   # USD por punto del contrato grande (los micros no existían)
COMISION_EPOCA = 4.5
CORRIDOS = {5: (1, 2, 3), 15: (3, 5, 10), 30: (5, 10, 20)}
COLS = ["ts", "o", "h", "l", "c", "v", "tday", "mod", "dow"]


def carpeta_examen():
    return Path(os.environ.get("MINERO_EXAMEN") or PRIVADO_DIR / "examen")


def _actual(sym):
    from .data.store import m1
    return m1(sym)


@lru_cache(maxsize=2)
def velas(sym):
    """Las velas del examen al nivel del almacén de hoy (empalme en dic-2016), hasta el final del periodo."""
    from .data.build import _tday
    d = pd.read_parquet(carpeta_examen() / f"{sym}_examen.parquet")
    d["tday"] = _tday(d["ts"])
    if int(d["tday"].min()) < INICIO_ARCHIVO:
        raise ValueError(f"{sym}_examen.parquet trae velas de la reserva (antes de {INICIO_ARCHIVO}): no se usa")
    d["raw_c"] = d["c"]
    for k in ("o", "h", "l", "c"):
        d[k] = d[k] * d["ajuste"]
    a = _actual(sym)
    j = d.loc[d["tday"] >= 20161220, ["ts", "c"]].merge(a[["ts", "c"]].drop_duplicates("ts"), on="ts", suffixes=("", "_a"))
    if len(j) < 500:
        raise ValueError(f"{sym}: el examen no se puede empalmar con el almacén ({len(j)} velas en común)")
    nivel = float((j["c_a"] / j["c"]).median())
    for k in ("o", "h", "l", "c"):
        d[k] = d[k] * nivel
    d = d[d["tday"] <= HASTA].reset_index(drop=True)
    d["mod"] = (d["ts"].dt.hour * 60 + d["ts"].dt.minute).astype(np.int16)
    d["dow"] = d["ts"].dt.day_of_week.astype(np.int8)
    return d


def _sesiones(d, a, b):
    n = d[(d["mod"] >= 570) & (d["mod"] < 960)].groupby("tday").size()
    x = n.index[n >= 300].values
    return x[(x >= a) & (x <= b)]


def _operar(s, sym, perfil, d, costos="almacen", tarde=0):
    """Operaciones con las velas d. costos: 'hoy' = el mismo % que cuesta operar ahora; 'epoca' = 1 tick real por lado y
    4,50 USD por contrato grande; 'almacen' = los de siempre. tarde: minutos de retraso al entrar."""
    from .strategy import preparar, simular
    hoy = float(_actual(sym)["c"].values[-1])
    if costos == "hoy":
        d = d.assign(raw_c=hoy)
    (O, H, L, C, mod, tday), a = preparar(s, sym, perfil, d)
    if costos == "epoca":
        a = dict(a, comm=0.0)
    if tarde:
        a = dict(a)
        for k in ("sig", "lvl", "sd", "td", "tr_act", "tr_dist"):
            x = np.empty_like(a[k]); x[tarde:] = a[k][:-tarde]; x[:tarde] = 0 if k == "sig" else np.nan
            a[k] = x
        a["rel_last"] = a["rel_last"] + tarde
    e, _, dr, px, _, pnl, *_ = simular((O, H, L, C, mod, tday), a)
    pnl = np.asarray(pnl, float)
    if costos == "epoca" and len(pnl):
        real = px * d["raw_c"].values[e] / C[e]
        pnl = pnl - COMISION_EPOCA / (GRANDE[sym] * real) * hoy * SPECS[sym]["pv"]
    return pd.DataFrame({"tday": tday[e], "dir": dr, "pnl": pnl})


def _medir(t, dias):
    t = t[(t["tday"] >= dias[0]) & (t["tday"] <= dias[-1])]
    return t, diario(t, dias), stats(t, dias)


def _remuestreo(x, k=10000, b=5, semilla=1):
    """Medias de k remuestreos por bloques de b sesiones seguidas."""
    r = np.random.default_rng(semilla); x = np.asarray(x, float); n = len(x)
    i = r.integers(0, n - b + 1, (k, n // b + 1)); c = np.r_[0, np.cumsum(x)]
    return (c[i + b] - c[i]).sum(1) / ((n // b + 1) * b)


def _pf(s):
    return s["pf"] if s["pf"] == s["pf"] else 0.0


def veredicto(ops, pf, p_gana, media_op, media_siempre, neto_epoca, p_si_igual):
    if ops >= 30 and pf >= 1.05 and p_gana >= 0.90 and (media_siempre is None or media_op > media_siempre):
        return "duda" if neto_epoca <= 0 else "pasa"
    return "falla" if pf < 1 and ops > 0 and p_si_igual < 0.05 else "duda"


def confianza(v, extras):
    if v == "falla":
        return "alerta"
    bien = all(e for e in extras.values() if e is not None)
    if v == "pasa":
        return "alto" if bien else "medio"
    return "medio" if bien else "bajo"


def examinar(s, perfil_nombre="dinero_real"):
    """Corre el examen. No guarda nada."""
    from .data import store
    from .validate import SIEMPRE, MIN_TF
    perfil = profiles.cargar(perfil_nombre)
    sym = s.get("simbolo", "NQ"); otro = HERMANO[sym]
    from .indicators import con_otros
    d = velas(sym); dias = _sesiones(d, DESDE, HASTA)
    epoca_velas = {sym: d, otro: velas(otro)}     # NQ contra ES: el otro mercado también con las velas del examen
    with con_otros(epoca_velas):
        t, dd, st = _medir(_operar(s, sym, perfil, d, "hoy"), dias)
        epoca = _medir(_operar(s, sym, perfil, d, "epoca"), dias)[2]
    # desde 2022, con el almacén de siempre: un año y medio antes para calentar
    a = _actual(sym); rec = a[a["tday"] >= 20200601].reset_index(drop=True)
    r_dias = _sesiones_hoy(sym)
    _, rd, rs = _medir(_operar(s, sym, perfil, rec), r_dias)
    siempre = None
    if s.get("lados") == "largo":
        b = copy.deepcopy(s); b["entrada_larga"] = copy.deepcopy(SIEMPRE)
        with con_otros(epoca_velas):
            siempre = _medir(_operar(b, sym, perfil, d, "hoy"), dias)[2]["media_op"]
    m = _remuestreo(dd.values)
    sr = rd.mean() / rd.std() if rd.std() > 0 else 0.0
    p_igual = NormalDist().cdf((dd.mean() - sr * dd.std()) / m.std()) if m.std() > 0 else 0.5
    v = veredicto(st["ops"], _pf(st), float((m > 0).mean()), st["media_op"], siempre, epoca["neto"], p_igual)
    # las cuatro extra
    with con_otros(epoca_velas):
        h = _medir(_operar(s, otro, perfil, velas(otro), "hoy"), _sesiones(velas(otro), DESDE, HASTA))[2]
    tarde = _medir(_operar(s, sym, perfil, rec, tarde=2), r_dias)[2]
    n = MIN_TF[s.get("tf", "M5")]
    corridos = []
    try:
        for k in CORRIDOS.get(n, (n // 6, n // 3, n // 2)):
            store.RTH_OPEN = 570 + k
            x = _medir(_operar(s, sym, perfil, rec), r_dias)[2]
            if x["ops"] > 0:
                corridos.append(_pf(x))
    finally:
        store.RTH_OPEN = 570
    q0 = a[a["tday"] >= 20210901].reset_index(drop=True)
    rango = pd.Series(q0["h"].values - q0["l"].values).rolling(60, min_periods=1).mean().values
    ruido = []
    for k in range(20):
        g = np.random.default_rng(100 + k); q = q0.copy(); sel = g.random(len(q)) < 0.3
        for c in ("o", "h", "l", "c"):
            q[c] = q[c].values + g.uniform(-0.25, 0.25, len(q)) * rango * sel
        q["h"] = q[["o", "h", "l", "c"]].max(axis=1); q["l"] = q[["o", "h", "l", "c"]].min(axis=1)
        ruido.append(_pf(_medir(_operar(s, sym, perfil, q), r_dias)[2]))
    extras = dict(mercado_hermano=_pf(h) >= 1, entrada_tarde=_pf(tarde) >= 1.05 and tarde["neto"] >= 0.5 * rs["neto"],
                  reloj_corrido=float(np.median(corridos)) >= 1.05 if corridos else None,
                  ruido=float(np.mean(np.array(ruido) > 1)) >= 0.8)
    extras = {k: None if x is None else bool(x) for k, x in extras.items()}
    conf = confianza(v, extras)
    ini = {"pasa": "Pasa", "duda": "En duda, no es un fallo", "falla": "Alerta"}[v]
    pf = f"{_pf(st):.2f}".replace(".", ",")
    return dict(estado="pasa" if v == "pasa" else "no_pasa", veredicto="no_pasa" if v == "falla" else v, periodo=PERIODO,
                texto=f"{ini}: {st['ops']} operaciones entre {PERIODO.replace(' a ', ' y ')}, factor de beneficio {pf}. "
                      f"Confianza de todas las pruebas: {conf}.",
                ops=float(st["ops"]), pf=round(_pf(st), 3), neto=float(st["neto"]), dd=float(st["dd"]), confianza=conf,
                extras=extras, p_gana=round(float((m > 0).mean()), 3), sharpe=st["sharpe"], sharpe_2022=rs["sharpe"])


def _sesiones_hoy(sym):
    from .validate import sesiones
    return sesiones(sym, 20220101, 20991231)


# ---------------------------------------------------------------- una sola vez y contado
def _ruta(nombre):
    return ESTADO_DIR / "validacion_limpia" / f"{nombre}.json"


def cuenta():
    try:
        return json.loads((ESTADO_DIR / "examen_limpio.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # las que lo dieron antes de llevar la cuenta
        previas = sorted(p.stem for p in (ESTADO_DIR / "validacion_limpia").glob("*.json"))
        return dict(nota="Cada estrategia da este examen una sola vez. Cuantas más lo dan, menos vale cada aprobado.",
                    dadas=[dict(nombre=n, huella=None, fecha="2026-12-25") for n in previas])


def pendientes(c):
    """Aprobadas de la biblioteca (NQ y ES) que no lo han dado. Una copia exacta de otra no lo repite."""
    hechas = cuenta()["dadas"]; nombres = {x["nombre"] for x in hechas}; huellas = {x["huella"] for x in hechas if x["huella"]}
    out = []
    for h, nombre, sym, spec in c.execute("SELECT huella, nombre, simbolo, spec FROM biblioteca ORDER BY fecha, nombre").fetchall():
        if sym in HERMANO and nombre not in nombres and h not in huellas and not _ruta(nombre).exists():
            out.append((nombre, h, json.loads(spec))); huellas.add(h)
    return out


def _uno(x):
    nombre, h, spec = x
    try:
        return nombre, h, examinar(spec), None
    except Exception as e:
        return nombre, h, None, f"{type(e).__name__}: {e}"


def guardar(nombre, h, r):
    k = cuenta()        # antes de escribir el resultado: si no, la cuenta lo toma por uno viejo y pierde su huella
    archivos.texto(_ruta(nombre), json.dumps(r, ensure_ascii=False, indent=1))
    if nombre not in {x["nombre"] for x in k["dadas"]}:
        k["dadas"].append(dict(nombre=nombre, huella=h, fecha=time.strftime("%Y-%m-%d", time.gmtime())))
    k["total"] = len(k["dadas"])
    archivos.texto(ESTADO_DIR / "examen_limpio.json", json.dumps(k, ensure_ascii=False, indent=1))


def paso_examen(c, conf, log=print):
    """En la corrida del trabajador: las aprobadas nuevas lo dan solas, si los precios están abiertos."""
    faltan = pendientes(c)
    if not faltan or not all((carpeta_examen() / f"{s}_examen.parquet").exists() for s in HERMANO):
        if faltan:
            log(f"examen de 2014 a 2016: {len(faltan)} esperan (los precios de esos años no están abiertos en esta corrida)")
        return 0
    log(f"examen de 2014 a 2016: lo dan {len(faltan)} por única vez")
    main(["--procesos", str(conf.get("busqueda", {}).get("procesos", 2))], c)
    return len(faltan)


def main(argv=None, c=None):
    from multiprocessing import get_context
    from . import registro as reg
    ap = argparse.ArgumentParser(description="Examen de enero de 2014 a julio de 2016, una vez por estrategia")
    ap.add_argument("--procesos", type=int, default=2); ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--ver", action="store_true")
    a = ap.parse_args(argv)
    c = c or reg.conectar(); faltan = pendientes(c)
    print(f"ya lo dieron {len(cuenta()['dadas'])}; faltan {len(faltan)}: {', '.join(n for n, _, _ in faltan) or 'ninguna'}", flush=True)
    if a.ver or not faltan:
        return 0
    if not all((carpeta_examen() / f"{s}_examen.parquet").exists() for s in HERMANO):
        print(f"No están los precios de esos años en {carpeta_examen()}: nada que hacer (define MINERO_EXAMEN)")
        return 2
    malas = 0
    with get_context("spawn").Pool(a.procesos) as pool:
        for n, h, r, err in pool.imap_unordered(_uno, faltan[:a.max] if a.max else faltan):
            if err:
                malas += 1; print(f"{n}: error, no se cuenta ({err})", flush=True); continue
            guardar(n, h, r); print(f"{n}: {r['veredicto']}, confianza {r['confianza']}", flush=True)
    return 1 if malas else 0


if __name__ == "__main__":
    raise SystemExit(main())
