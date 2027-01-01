"""Filones: qué familias de piezas todavía dan estrategias nuevas, y cuáles ya se agotaron.

Cinco ideas, todas con los mismos exámenes de siempre (nada de esto cambia cómo se aprueba una estrategia):

1. Reparto del tiempo (bandido): cada isla de la búsqueda se dedica a una familia de piezas ("filón"). El
   filón se elige con muestreo de Thompson sobre lo que cada uno rindió en las búsquedas recientes: estrategias
   aprobadas que son ideas NUEVAS (no se parecen a nada de la biblioteca) por cada mil probadas. Lo viejo pesa
   cada vez menos (decaimiento por búsqueda) y un piso de exploración reparte islas al azar, así un filón
   olvidado vuelve a probarse.
2. Premio a lo distinto: el puntaje de la búsqueda (solo 2017-2021) sube para la estrategia que se parece poco
   al equipo y a las que están en papel, y que gana en los días en que el equipo pierde; baja para la que repite
   lo que ya hay (ver generator.puntaje).
3. Familias nuevas: calendario (vencimientos, Fed, fin de mes, día de la semana), NQ contra ES, sesión de la
   noche, operaciones de varios días (H1/H4/diario) y reglas libres.
4. Reglas libres: comparaciones entre dos series cualesquiera (o su distancia en ATR) en vez de los bloques fijos.
5. Aprender de los fracasos: cada pieza lleva la cuenta de cuántas candidatas con ella llegaron al examen y
   cuántas lo pasaron. La que casi nunca pasa se genera menos (nunca menos que un piso), sin prohibirla.

El estado vive en estado/filones.json (uno por clase de activo) y se actualiza al final de cada búsqueda.
"""
import json
import math
import random

import numpy as np

from .config import ESTADO_DIR, clase_de

ARCHIVO = ESTADO_DIR / "filones.json"

FILONES = {
    "precio": "precio contra un nivel",
    "osc": "osciladores",
    "estructura": "estructura del día",
    "estadistica": "rango del día y niveles previos",
    "regimen": "régimen de opciones (DIX, GEX, VIX)",
    "calendario": "días especiales (vencimientos, Fed, fin de mes, día de la semana)",
    "nq_es": "NQ contra ES (fuerza relativa y divergencias)",
    "noche": "sesión de la noche (Asia y Londres)",
    "varios_dias": "operaciones de varios días (H1, H4 y diario)",
    "libre": "reglas libres (comparaciones nuevas entre indicadores)",
}
# qué filones tienen sentido en cada clase de activo
POR_CLASE = {
    "indices": list(FILONES),
    "cripto": ["precio", "osc", "estructura", "estadistica", "calendario", "libre"],
    "forex": ["precio", "osc", "estructura", "estadistica", "calendario", "libre"],
}
BLOQUE_DE = {"_cond_precio": "precio", "_cond_osc": "osc", "_cond_estructura": "estructura",
             "_cond_estadistica": "estadistica", "_cond_regimen": "regimen", "_cond_calendario": "calendario",
             "_cond_nq_es": "nq_es", "_cond_libre": "libre"}

# premios por candidata revisada en el embudo (lo que cuenta es la idea nueva, no el clon aprobado)
PREMIO = {"nueva": 1.0, "clon": 0.05, "robusta": 0.05, "embudo": 0.01}
DEFAULT = dict(activo=True, piso=0.2, decaimiento=0.85, decaimiento_piezas=0.93, premio_distinto=1.0,
               max_clones=3, prior_a=1.0, prior_b=2.0, piso_pieza=0.25, encogimiento=8.0)


def conf_de(conf):
    """La sección 'filones' de minero.json con sus valores por defecto."""
    c = dict(DEFAULT)
    c.update((conf or {}).get("busqueda", {}).get("filones") or {})
    return c


# ---------------------------------------------------------------- qué piezas lleva una estrategia
def _inds(x, out):
    if isinstance(x, dict):
        if "i" in x:
            out.add(x["i"])
        for v in x.values():
            _inds(v, out)
    elif isinstance(x, list):
        for v in x:
            _inds(v, out)
    return out


OSC = {"rsi", "stoch", "roc", "body", "range_atr", "vgr"}
ESTADISTICA = {"rango_pct", "p_max", "p_min", "ext_up", "ext_dn", "rev_up", "rev_dn"}
NQ_ES = {"rel", "rel_ap", "div"}


def filon_cond(c):
    """A qué filón pertenece una condición de entrada."""
    if not isinstance(c, dict):
        return "precio"
    if "cal" in c or "dia" in c or ("no" in c and isinstance(c["no"], dict) and "dia" in c["no"]):
        return "calendario"
    if "reg" in c:
        return "regimen"
    if c.get("libre") or "no" in c:
        return "libre"
    inds = _inds(c, set())
    if "dif" in inds:
        return "libre"
    if inds & NQ_ES:
        return "nq_es"
    if inds & ESTADISTICA:
        return "estadistica"
    if inds & OSC:
        return "osc"
    par = next((c[k] for k in ("gt", "lt", "xa", "xb") if k in c), None)
    if par and all(isinstance(x, dict) and x.get("i") not in (None, "close") for x in par):
        return "estructura"
    return "precio"


def _rel(t):
    h, m = map(int, t.split(":"))
    return (h * 60 + m - 1080) % 1440


def es_noche(s):
    """Entra antes de las 9:30 de Nueva York (índices)."""
    ini = (s.get("sesion") or {}).get("inicio", "09:30")
    return clase_de(s.get("simbolo", "NQ")) == "indices" and _rel(ini) < _rel("09:30")


def filones_de(s):
    e = s.get("entrada_larga", {})
    conds = e.get("y", [e])
    f = {filon_cond(c) for c in conds}
    if s.get("dias"):
        f.add("varios_dias")
    if es_noche(s):
        f.add("noche")
    return f


def pieza_cond(c):
    """Nombre corto de la pieza (para la cuenta de fracasos): filón + indicadores que usa."""
    f = filon_cond(c)
    if "cal" in c:
        return f"calendario:{c['cal'].get('tipo')}:{c['cal'].get('si', 1)}"
    if "dia" in c or "no" in c and isinstance(c.get("no"), dict) and "dia" in c["no"]:
        return "calendario:dia"
    if "reg" in c:
        return f"regimen:{c['reg'].get('var')}"
    inds = sorted(_inds(c, set()) - {"close", "dif"})
    return f"{f}:{'+'.join(inds[:3]) or 'valor'}"


def piezas_de(s):
    e = s.get("entrada_larga", {})
    conds = e.get("y", [e])
    p = {pieza_cond(c) for c in conds}
    p.add(f"tf:{s.get('tf', 'M5')}")
    if "salida_larga" in s:
        p.add(f"salida:{'+'.join(sorted(_inds(s['salida_larga'], set()) - {'close'})) or 'regla'}")
    if s.get("orden", {}).get("tipo", "mercado") != "mercado":
        p.add("orden:" + s["orden"]["tipo"])
    if s.get("dias"):
        p.add(f"dias:{s['dias']}")
    if es_noche(s):
        p.add("sesion:noche")
    return p


# ---------------------------------------------------------------- estado
def cargar():
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar(est):
    from . import archivos
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    archivos.texto(ARCHIVO, json.dumps(est, indent=1, ensure_ascii=False, sort_keys=True))


def _clase(est, sym):
    return est.setdefault(clase_de(sym), {"bandido": {}, "piezas": {}, "corridas": []})


# ---------------------------------------------------------------- 1. reparto del tiempo
def disponibles(sym, regimen=False):
    f = list(POR_CLASE.get(clase_de(sym), POR_CLASE["indices"]))
    if not regimen and "regimen" in f:
        f.remove("regimen")
    return f


def rendimiento(est, sym, conf=None):
    """Por filón: premio y esfuerzo (miles de probadas) con su decaimiento, y la tasa esperada."""
    cf = conf_de(conf)
    b = _clase(est, sym)["bandido"]
    out = {}
    for f in POR_CLASE.get(clase_de(sym), POR_CLASE["indices"]):
        x = b.get(f, {})
        R, E = float(x.get("R", 0.0)), float(x.get("E", 0.0))
        out[f] = dict(R=round(R, 3), E=round(E, 3), tasa=round((cf["prior_a"] + R) / (cf["prior_b"] + E), 3))
    return out


def elegir_islas(n, sym, semilla, est=None, conf=None, regimen=False):
    """Un filón por isla: muestreo de Thompson (Gamma) sobre premio / esfuerzo, con un piso de exploración."""
    cf = conf_de(conf)
    est = cargar() if est is None else est
    disp = disponibles(sym, regimen)
    r = random.Random(semilla * 7919 + 17)
    rnd = rendimiento(est, sym, conf)
    out = []
    for _ in range(n):
        if r.random() < cf["piso"]:
            out.append(r.choice(disp)); continue
        mejor, mv = None, -1.0
        for f in disp:
            a = cf["prior_a"] + rnd[f]["R"]; bb = cf["prior_b"] + rnd[f]["E"]
            v = r.gammavariate(a, 1.0 / bb)
            if v > mv:
                mejor, mv = f, v
        out.append(mejor)
    return out


# ---------------------------------------------------------------- 5. aprender de los fracasos
def pesos_piezas(est, sym, conf=None):
    """Multiplicador por pieza: tasa (encogida) de llegar a robusta entre las revisadas, contra la media."""
    cf = conf_de(conf)
    P = _clase(est, sym)["piezas"]
    tot_r = sum(v.get("revisadas", 0.0) for v in P.values())
    tot_ok = sum(v.get("robustas", 0.0) for v in P.values())
    if tot_r <= 0:
        return {}
    g = max(tot_ok / tot_r, 1e-3)
    k = cf["encogimiento"]
    out = {}
    for p, v in P.items():
        rv = v.get("revisadas", 0.0)
        tasa = (v.get("robustas", 0.0) + k * g) / (rv + k)
        out[p] = float(np.clip(tasa / g, cf["piso_pieza"], 1.5))
    return out


# ---------------------------------------------------------------- registro de una búsqueda
def registrar(sym, vistos, revisadas, conf=None, est=None, guardar_archivo=True, islas=None):
    """vistos: todas las evaluadas ({huella: (puntaje, stats, spec)}). revisadas: lista de dicts
    {spec, etapa} con etapa en 'is', 'embudo', 'robusta', 'clon', 'nueva' (lo que llegó a revisar el embudo).
    Actualiza el bandido (premio y esfuerzo por filón) y la cuenta de piezas."""
    cf = conf_de(conf)
    est = cargar() if est is None else est
    C = _clase(est, sym)
    B, P = C["bandido"], C["piezas"]
    for x in B.values():
        x["R"] = x.get("R", 0.0) * cf["decaimiento"]; x["E"] = x.get("E", 0.0) * cf["decaimiento"]
    for x in P.values():
        for k in list(x):
            x[k] = x[k] * cf["decaimiento_piezas"]
    esfuerzo = {}
    for _, _, s in vistos.values():
        fs = filones_de(s)
        for f in fs:
            esfuerzo[f] = esfuerzo.get(f, 0.0) + 1.0 / len(fs)
    for f, e in esfuerzo.items():
        B.setdefault(f, {"R": 0.0, "E": 0.0})["E"] += e / 1000.0
    cuenta = {}
    for rv in revisadas:
        s, et = rv["spec"], rv["etapa"]
        pr = PREMIO.get(et, 0.0) if et != "robusta" else PREMIO["robusta"]
        fs = filones_de(s)
        for f in fs:
            B.setdefault(f, {"R": 0.0, "E": 0.0})["R"] += pr / len(fs)
        for p in piezas_de(s):
            x = P.setdefault(p, {})
            x["revisadas"] = x.get("revisadas", 0.0) + 1
            if et in ("embudo", "robusta", "clon", "nueva"):
                x["embudo"] = x.get("embudo", 0.0) + 1
            if et in ("robusta", "clon", "nueva"):
                x["robustas"] = x.get("robustas", 0.0) + 1
            if et == "nueva":
                x["nuevas"] = x.get("nuevas", 0.0) + 1
        cuenta[et] = cuenta.get(et, 0) + 1
    import time
    C["corridas"] = (C.get("corridas") or [])[-29:] + [dict(
        fecha=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), simbolo=sym, islas=islas or [],
        evaluadas=len(vistos), etapas=cuenta, esfuerzo={f: round(e) for f, e in esfuerzo.items()})]
    if guardar_archivo:
        guardar(est)
    return est


def resumen(sym=None, est=None, conf=None):
    """Texto corto para el registro y el panel."""
    est = cargar() if est is None else est
    lin = []
    for clase, C in est.items():
        if sym and clase != clase_de(sym):
            continue
        ej = {"indices": "NQ", "cripto": "BTC", "forex": "EURUSD"}[clase]
        rnd = rendimiento(est, ej, conf)
        orden = sorted(rnd.items(), key=lambda kv: -kv[1]["tasa"])
        lin.append(f"{clase}: " + ", ".join(f"{k} {v['tasa']:.2f}" for k, v in orden))
    return "; ".join(lin)


# ---------------------------------------------------------------- 2. referencias para premiar lo distinto
def referencias(c, conf, sym, log=print):
    """Resultado diario 2017-2021 del equipo del director (con sus micros) y de cada estrategia en papel,
    alineado con las sesiones del mercado de la búsqueda. Solo el periodo IS: el premio no mira 2022+."""
    from .strategy import backtest
    from .validate import sesiones, PERIODOS
    from .metrics import diario_en
    from . import profiles, registro as reg
    a, b = PERIODOS["IS"]
    dias = sesiones(sym, a, b)
    perfil = profiles.cargar(conf.get("perfil", "dinero_real"))
    equipo = (conf.get("director") or {}).get("equipo") or {}
    specs = {}
    for e in reg.todas(c):
        specs[e["nombre"]] = json.loads(e["spec"])
    try:
        for nom, sp in c.execute("SELECT nombre, spec FROM biblioteca").fetchall():
            specs.setdefault(nom, json.loads(sp))
    except Exception:
        pass
    activas = [e["nombre"] for e in reg.activas(c)]

    def serie(sp):
        t = backtest(sp, perfil=perfil, hasta=b)
        t = t[(t.tday >= a) & (t.tday <= b)]
        return diario_en(t, dias).to_numpy(float)

    T = np.zeros(len(dias)); n_eq = 0
    for nom, mic in equipo.items():
        if nom in specs:
            try:
                T += float(mic) * serie(specs[nom]); n_eq += 1
            except Exception as ex:
                log(f"  filones: {nom} sin simular ({ex})")
    A = []
    for nom in activas:
        if nom in equipo or nom not in specs:
            continue
        try:
            A.append(serie(specs[nom]))
        except Exception as ex:
            log(f"  filones: {nom} sin simular ({ex})")
    return dict(dias=np.asarray(dias, np.int64), equipo=T if n_eq else None,
                activas=np.array(A) if A else np.zeros((0, len(dias))))


def multiplicador_distinto(x, ref, peso=1.0):
    """x: resultado diario IS de la candidata (alineado con ref['dias']). Devuelve (multiplicador, detalle).
    Parecido d = la mayor correlación con el equipo o con una en papel. m1 premia d bajo (0,3 = neutro),
    m2 premia ganar en los días en que el equipo pierde (media / desvío de la candidata en esos días)."""
    if ref is None or peso <= 0:
        return 1.0, {}
    sd = float(np.std(x))
    if not np.isfinite(sd) or sd <= 0:
        return 1.0, {}
    cors = []
    T = ref.get("equipo")
    if T is not None and np.std(T) > 0:
        cors.append(float(np.corrcoef(x, T)[0, 1]))
    A = ref.get("activas")
    if A is not None and len(A):
        with np.errstate(invalid="ignore", divide="ignore"):
            for fila in A:
                if np.std(fila) > 0:
                    cors.append(float(np.corrcoef(x, fila)[0, 1]))
    cors = [v for v in cors if np.isfinite(v)]
    d = max(cors) if cors else 0.0
    m1 = float(np.clip(1 + 0.5 * (0.3 - d), 0.65, 1.15))
    h = 0.0
    if T is not None and (T < 0).sum() >= 20:
        h = float(np.mean(x[T < 0]) / sd)
    m2 = float(np.clip(1 + 2.0 * h, 0.85, 1.15))
    m = 1 + peso * (m1 * m2 - 1)
    return m, dict(parecido=round(d, 3), dias_malos=round(h, 3), mult=round(m, 3))
