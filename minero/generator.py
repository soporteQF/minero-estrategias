"""Generador genético de estrategias (el "Builder" de StrategyQuant, a nuestra medida).

* Genoma = estrategia en JSON: 1 a 3 condiciones de entrada (unidas con Y), tipo de orden,
  stop, objetivo, trailing, ventana horaria y temporalidad. El lado corto es el espejo del largo.
* Islas que evolucionan por separado y migran; cruce de bloques entre padres; mutación de
  parámetros o de bloques; "sangre nueva" que reemplaza duplicados y a las más débiles.
* El puntaje se calcula SOLO con 2017-2021 (IS). 2022-2023 y 2024+ quedan para el validador.
* Castigo por complejidad: con igual resultado gana la estrategia más simple.
"""
import copy
import json
import random
import time
import hashlib
import numpy as np
import pandas as pd
from multiprocessing import Pool
from .rapido import operaciones
from .metrics import stats
from .validate import sesiones, recorte, PERIODOS

# ---------------------------------------------------------------- bloques
NIVELES = [  # niveles de precio con los que se compara el cierre (el corto usa su espejo)
    lambda r: {"i": "vwap"},
    lambda r: {"i": "vwap_eth"},
    lambda r: {"i": "or_high", "min": r.choice([5, 15, 30, 60])},
    lambda r: {"i": "pdh"},
    lambda r: {"i": "pdc"},
    lambda r: {"i": "onh"},
    lambda r: {"i": "rth_open"},
    lambda r: {"i": "ema", "n": r.choice([9, 20, 50, 100, 200])},
    lambda r: {"i": "sma", "n": r.choice([10, 20, 50, 100, 200])},
    lambda r: {"i": "donch_hi", "n": r.choice([5, 10, 20, 40])},
    lambda r: {"i": "bb_up", "n": r.choice([20, 40]), "k": r.choice([1.5, 2.0, 2.5])},
    lambda r: {"i": "noise_up", "k": r.choice([0.8, 1.0, 1.2, 1.5]), "look": r.choice([10, 14, 20])},
    lambda r: {"i": "pwh"},
]


NIVELES_PESOS = [1.0] * len(NIVELES)   # el aprendizaje los ajusta según lo que aguanta en papel


def _cond_precio(r):
    nivel = r.choices(NIVELES, weights=NIVELES_PESOS[:len(NIVELES)])[0](r)
    op = r.choice(["gt", "gt", "xa", "lt"])
    c = {op: [{"i": "close"}, nivel]}
    if r.random() < 0.3:
        c["atr"] = round(r.uniform(0.1, 1.0), 2)
    return c


def _cond_osc(r):
    t = r.choice(["rsi", "stoch", "roc", "body", "range_atr", "vela_grande"])
    if t == "rsi":
        n = r.choice([2, 5, 9, 14, 21])
        return r.choice([{"gt": [{"i": "rsi", "n": n}, {"v": r.choice([50, 55, 60, 70])}]},
                         {"lt": [{"i": "rsi", "n": n}, {"v": r.choice([10, 20, 30, 40])}]}])
    if t == "stoch":
        n = r.choice([5, 14, 21])
        return r.choice([{"gt": [{"i": "stoch", "n": n}, {"v": r.choice([60, 80])}]},
                         {"lt": [{"i": "stoch", "n": n}, {"v": r.choice([10, 20, 30])}]}])
    if t == "roc":
        return {"gt": [{"i": "roc", "n": r.choice([3, 6, 12, 24])}, {"v": round(r.uniform(0.0, 0.5), 2)}]}
    if t == "body":
        return {"gt": [{"i": "body"}, {"v": round(r.uniform(0.2, 1.2), 2)}]}
    if t == "vela_grande":   # cuerpo en rangos típicos de la sesión regular (reel del 30-dic-2026: Vela_grande_alcista_M15)
        return {"gt": [{"i": "vgr", "look": 20}, {"v": r.choice([0.03, 0.05, 0.1, 0.15])}]}
    return {"gt": [{"i": "range_atr"}, {"v": round(r.uniform(0.8, 2.0), 2)}]}


def _cond_estructura(r):
    t = r.choice(["ema", "vwaps", "gap", "sobre_apertura", "rango_previo", "vwap_dual"])
    if t == "vwap_dual":   # señal del indicador VWAP Dual de Miguel (cruce y/o continuación)
        return {"gt": [{"i": "dual", "tipo": r.choice([2, 2, 3]), "maxc": r.choice([1, 2, 3]),
                        "cfin": r.choice([660, 720, 960]), "fin": 960, "filt": r.choice([0, 1]),
                        "thr": r.choice([0.02, 0.026, 0.035])}, {"v": 0.5}]}
    if t == "ema":
        a, b = sorted(r.sample([9, 20, 50, 100, 200], 2))
        return {"gt": [{"i": "ema", "n": a}, {"i": "ema", "n": b}]}
    if t == "vwaps":
        return {"gt": [{"i": "vwap"}, {"i": "vwap_eth"}]}
    if t == "gap":
        return {"gt": [{"i": "rth_open"}, {"i": "pdc"}]}
    if t == "sobre_apertura":
        return {"gt": [{"i": "close"}, {"i": "rth_open"}]}
    return {"gt": [{"i": "close"}, {"i": "pdh"}]}


NIVELES_REVISITA = ["pdh", "pwh", "onh"]


def _cond_estadistica(r):
    """Rango estadístico del día y niveles que el precio suele volver a tocar (sin mirar el futuro)."""
    t = r.choice(["no_tarde", "no_tarde", "minimo_hecho", "maximo_abierto", "espacio", "revisita"])
    if t == "no_tarde":       # no entrar si el día ya recorrió buena parte de su rango típico
        return {"lt": [{"i": "rango_pct", "look": r.choice([10, 20, 40])}, {"v": r.choice([50, 60, 70, 80, 90])}]}
    if t == "minimo_hecho":   # para comprar: el mínimo del día probablemente ya se hizo
        return {"gt": [{"i": "p_min", "look": r.choice([120, 250])}, {"v": r.choice([0.5, 0.6, 0.7, 0.8])}]}
    if t == "maximo_abierto":  # para comprar: el máximo del día probablemente todavía no se hizo
        return {"lt": [{"i": "p_max", "look": r.choice([120, 250])}, {"v": r.choice([0.3, 0.4, 0.5])}]}
    if t == "espacio":        # todavía hay recorrido hasta el extremo proyectado del día
        # cierre por debajo del extremo proyectado, con un margen en ATR
        return {"lt": [{"i": "close"}, {"i": "ext_up", "look": r.choice([10, 20, 40])}], "atr": round(r.uniform(0.2, 1.5), 2)}
    return {"gt": [{"i": "rev_up", "nivel": r.choice(NIVELES_REVISITA), "look": r.choice([120, 250])},
                   {"v": r.choice([0.4, 0.5, 0.6, 0.7])}]}


VARS_REGIMEN = ["gex_pct", "gex_pct", "dix_pct", "dix_pct", "vix_pct", "vix_ts", "gex_cambio"]


def _cond_regimen(r):
    """Régimen de opciones del día (regimen.py): gamma de los dealers baja/alta, VIX, DIX. Se conoce antes de abrir."""
    var = r.choice(VARS_REGIMEN)
    if var == "vix_ts":     # VIX / VIX3M: más de 1 = estructura invertida (miedo)
        return r.choice([{"reg": {"var": var, "max": r.choice([0.9, 0.95, 1.0])}}, {"reg": {"var": var, "min": r.choice([0.95, 1.0])}}])
    if var == "gex_cambio":
        return r.choice([{"reg": {"var": var, "max": round(r.choice([-1.0, -0.5, 0.0]), 2)}},
                         {"reg": {"var": var, "min": round(r.choice([0.0, 0.5, 1.0]), 2)}}])
    corte = r.choice([0.25, 1 / 3, 0.5, 2 / 3, 0.75])
    return r.choice([{"reg": {"var": var, "max": round(corte, 3)}}, {"reg": {"var": var, "min": round(corte, 3)}}])


SALIDAS_ESTADISTICAS = [
    lambda r: {"gt": [{"i": "close"}, {"i": "ext_up", "look": r.choice([10, 20, 40])}]},   # llegó al extremo proyectado
    lambda r: {"xa": [{"i": "high"}, {"i": r.choice(["pdh", "pwh", "onh"])}]},               # tocó el nivel previo
    lambda r: {"gt": [{"i": "p_max", "look": r.choice([120, 250])}, {"v": r.choice([0.7, 0.8, 0.9])}]},  # el máximo ya se hizo
]

BLOQUES = [(_cond_precio, 0.45), (_cond_osc, 0.2), (_cond_estructura, 0.2), (_cond_estadistica, 0.15)]
# el régimen de opciones entra solo si el almacén tiene sus datos al día (ver usar_regimen); sin ellos, una
# estrategia con esa condición dejaría de operar en papel
BLOQUE_REGIMEN = (_cond_regimen, 0.12)
BLOQUES_BASE = {f.__name__: w for f, w in BLOQUES}


def usar_pesos(pesos_bloques=None, pesos_niveles=None):
    """Aplica los pesos aprendidos (ver aprendizaje.py). Sin pesos, vuelve a los de fábrica."""
    global BLOQUES, NIVELES_PESOS
    pb = pesos_bloques or BLOQUES_BASE
    BLOQUES = [(f, float(pb.get(f.__name__, BLOQUES_BASE[f.__name__]))) for f, _ in BLOQUES]
    tot = sum(w for _, w in BLOQUES)
    BLOQUES = [(f, w / tot) for f, w in BLOQUES]
    NIVELES_PESOS = list(pesos_niveles) if pesos_niveles and len(pesos_niveles) == len(NIVELES) else [1.0] * len(NIVELES)


def usar_regimen(activo=True, peso=None):
    """Suma (o quita) el bloque del régimen de opciones a los bloques del generador."""
    global BLOQUES
    BLOQUES = [(f, w) for f, w in BLOQUES if f is not _cond_regimen]
    if activo:
        w = BLOQUE_REGIMEN[1] if peso is None else peso
        BLOQUES = [(f, x * (1 - w)) for f, x in BLOQUES] + [(_cond_regimen, w)]


# Gestión de la posición dentro de la búsqueda: con qué probabilidad nace (y muta) una estrategia con ella. 0 = como
# siempre. Las opciones salen de variables.py: declarar una nueva allí la suma también aquí.
GESTION = {"prob": 0.0, "pesos": {}}
GESTION_VARS = ("parcial", "proteger", "seguir", "sumar_contra", "sumar_contra2", "sumar_favor", "pausa", "medio_tamano", "max_velas",
                "objetivo", "acercar")


def usar_gestion(prob=0.0, pesos=None):
    """prob: 0 la apaga. pesos: por grupo de variables, lo aprendido por el ajuste (aprendizaje.gestion)."""
    GESTION["prob"] = float(prob); GESTION["pesos"] = dict(pesos or {})


def poner_gestion(s, r):
    from .variables import VARIABLES
    v = r.choices(GESTION_VARS, weights=[GESTION["pesos"].get(VARIABLES[k].grupo, 1.0) for k in GESTION_VARS])[0]
    if v == "seguir":
        s.pop("trailing", None)
    VARIABLES[v].poner(s, **copy.deepcopy(r.choice(VARIABLES[v].valores())))
    return s


def bloque(r):
    x = r.random(); acc = 0
    for f, w in BLOQUES:
        acc += w
        if x <= acc:
            return f(r)
    return BLOQUES[0][0](r)


HORAS_INICIO = ["09:30", "09:45", "10:00", "10:30", "11:00", "13:00"]
HORAS_FIN = ["10:15", "10:30", "11:00", "11:30", "12:00", "13:00", "14:00", "15:00", "15:30"]
# horarios por clase de activo (hora de Nueva York): forex se mueve más en Londres y en el cruce con Nueva York;
# cripto opera las 24 horas
HORARIOS = {
    "indices": dict(inicio=HORAS_INICIO, fin=HORAS_FIN, cierre=["15:58", "15:58", "12:00", "13:00"], ultimo="15:58"),
    "forex": dict(inicio=["02:00", "03:00", "04:00", "07:00", "08:00", "09:30"],
                  fin=["04:00", "05:00", "06:00", "08:00", "09:00", "10:00", "11:00", "12:00", "14:00"],
                  cierre=["11:58", "13:00", "15:58", "15:58"], ultimo="15:58"),
    "cripto": dict(inicio=["20:00", "02:00", "04:00", "08:00", "09:30", "12:00"],
                   fin=["06:00", "09:00", "10:00", "12:00", "14:00", "15:30"],
                   cierre=["11:58", "15:58", "16:58", "16:58"], ultimo="16:58"),
}


def _rel(t):
    """Minutos desde el inicio de la sesión (18:00 de Nueva York), para comparar horas que cruzan la medianoche."""
    h, m = map(int, t.split(":"))
    return (h * 60 + m - 1080) % 1440


def _horario(sym):
    from .config import clase_de
    return HORARIOS.get(clase_de(sym), HORARIOS["indices"])


def _sesion(r, sym, s=None):
    H = _horario(sym)
    ini = r.choice(H["inicio"])
    fin = r.choice([h for h in H["fin"] if _rel(h) > _rel(ini)] or [H["fin"][-1]])
    cierre = (s or {}).get("cierre") or r.choice(H["cierre"])
    if _rel(cierre) <= _rel(fin):
        cierre = H["ultimo"]
    return {"inicio": ini, "ultima_entrada": fin, "cierre": cierre}


def aleatoria(r, sym="NQ", tfs=("M5", "M15", "M30")):
    n = r.choice([1, 1, 2, 2, 2, 3])
    s = {
        "simbolo": sym, "tf": r.choice(tfs),
        "sesion": _sesion(r, sym),
        "lados": r.choice(["ambos", "ambos", "largo"]),
        "entrada_larga": {"y": [bloque(r) for _ in range(n)]},
        "orden": {"tipo": "mercado"},
        "stop": {"atr": round(r.uniform(0.5, 4.0), 2)},
        "max_ops_dia": r.choice([1, 1, 2, 3]),
    }
    if r.random() < 0.6:
        s["objetivo"] = {"r": round(r.uniform(0.8, 4.0), 2)}
    if r.random() < 0.3:
        s["trailing"] = {"act_atr": round(r.uniform(0.5, 3.0), 2), "dist_atr": round(r.uniform(0.5, 2.5), 2)}
    if r.random() < 0.25:
        s["orden"] = {"tipo": "stop", "nivel": r.choice([{"i": "high"}, {"i": "donch_hi", "n": r.choice([3, 5, 10])},
                                                          {"i": "or_high", "min": r.choice([15, 30])}]),
                      "atr": round(r.uniform(0.0, 0.3), 2), "validez": r.choice([1, 2, 3])}
    if r.random() < 0.3:
        s["salida_larga"] = _salida(r)
    if GESTION["prob"] and r.random() < GESTION["prob"]:
        poner_gestion(s, r)
    return s


def _salida(r):
    if r.random() < 0.4:
        return r.choice(SALIDAS_ESTADISTICAS)(r)
    return r.choice([{"xb": [{"i": "close"}, {"i": "vwap"}]},
                     {"xb": [{"i": "close"}, {"i": "ema", "n": r.choice([9, 20, 50])}]},
                     {"lt": [{"i": "close"}, {"i": "rth_open"}]}])


def normalizar(s):
    """Las estrategias semilla (tuyas o activas) se pasan al formato del genoma: entrada como lista "y"."""
    s = copy.deepcopy(s)
    e = s.get("entrada_larga", {})
    if "y" not in e:
        s["entrada_larga"] = {"y": [e]}
    s.setdefault("orden", {"tipo": "mercado"})
    s.setdefault("sesion", {"inicio": "09:30", "ultima_entrada": "15:30", "cierre": "15:58"})
    s.pop("entrada_corta", None)
    for k in ("nombre", "descripcion"):
        s.pop(k, None)
    return s


def complejidad(s):
    n = len(s["entrada_larga"]["y"])
    n += 1 if "objetivo" in s else 0
    n += 1 if "trailing" in s else 0
    n += 1 if "salida_larga" in s else 0
    n += 1 if s["orden"]["tipo"] != "mercado" else 0
    n += len(s.get("gestion") or {}) + (1 if s.get("max_barras") else 0)
    return n


def huella(s):
    t = {k: v for k, v in s.items() if k not in ("nombre", "puntaje", "is")}
    return hashlib.md5(json.dumps(t, sort_keys=True).encode()).hexdigest()[:10]


# ---------------------------------------------------------------- operadores
def cruce(a, b, r):
    h = copy.deepcopy(a)
    ca, cb = a["entrada_larga"]["y"], b["entrada_larga"]["y"]
    pool = ca + cb
    k = r.choice([1, 2, 2, 3])
    h["entrada_larga"] = {"y": copy.deepcopy(r.sample(pool, min(k, len(pool))))}
    for clave in ("stop", "objetivo", "trailing", "orden", "salida_larga", "sesion", "tf", "max_ops_dia", "lados", *(("gestion",) if GESTION["prob"] else ())):
        if r.random() < 0.5:
            if clave in b:
                h[clave] = copy.deepcopy(b[clave])
            else:
                h.pop(clave, None)
    return h


def _mut_num(x, r):
    if isinstance(x, dict):
        for k in list(x):
            v = x[k]
            if k in ("n", "look", "min", "validez") and isinstance(v, int) and r.random() < 0.3:
                x[k] = max(2 if k == "n" else 1, int(round(v * r.uniform(0.7, 1.3))))
            elif k in ("k", "atr", "r", "act_atr", "dist_atr", "v") and isinstance(v, (int, float)) and r.random() < 0.3:
                x[k] = round(v * r.uniform(0.75, 1.25), 2)
            else:
                _mut_num(v, r)
    elif isinstance(x, list):
        for v in x:
            _mut_num(v, r)


def mutar(s, r, tfs=("M5", "M15", "M30")):
    s = copy.deepcopy(s)
    if GESTION["prob"] and r.random() < 0.5 * GESTION["prob"]:
        if s.get("gestion") and r.random() < 0.3:
            s.pop("gestion")
            return s
        return poner_gestion(s, r)
    t = r.random()
    conds = s["entrada_larga"]["y"]
    if t < 0.35:
        _mut_num(s, r)
    elif t < 0.55:
        conds[r.randrange(len(conds))] = bloque(r)
    elif t < 0.65 and len(conds) < 3:
        conds.append(bloque(r))
    elif t < 0.72 and len(conds) > 1:
        conds.pop(r.randrange(len(conds)))
    elif t < 0.82:
        s["sesion"] = _sesion(r, s.get("simbolo", "NQ"), s["sesion"])
    elif t < 0.87:
        if "objetivo" in s and r.random() < 0.5:
            s.pop("objetivo")
        else:
            s["objetivo"] = {"r": round(r.uniform(0.8, 4.0), 2)}
    elif t < 0.94:
        if "salida_larga" in s and r.random() < 0.4:
            s.pop("salida_larga")
        else:
            s["salida_larga"] = _salida(r)
    else:
        s["tf"] = r.choice(list(tfs))   # las temporalidades de minero.json (antes fijas M5/M15/M30)
    return s


# ---------------------------------------------------------------- evaluación
_PERFIL = {}
_OBJ = {}


def _init(perfil, objetivo):
    _PERFIL.update(perfil); _OBJ.update(objetivo)


def puntaje(s):
    """Puntaje en IS (2017-2021). Devuelve (puntaje, estadísticas)."""
    try:
        sym = s.get("simbolo", "NQ")
        a, b = PERIODOS["IS"]
        o = operaciones(s, perfil=_PERFIL or None, hasta=b)   # solo hasta el fin del IS; motor compacto (mismo resultado)
        st = stats(recorte(pd.DataFrame({"tday": o["tday"], "pnl": o["pnl"]}), a, b), sesiones(sym, a, b))
    except Exception as e:  # una estrategia rota no debe tumbar la búsqueda
        return -1e9, {"error": str(e)[:200]}
    pf = st.get("pf", np.nan)
    pf = float(pf) if pf is not None and np.isfinite(pf) else None
    if st["ops"] < _OBJ.get("ops_min", 150) or pf is None or pf < 1.0:
        # sin operaciones el PF es NaN: castigo máximo (nunca NaN, que el orden pondría primero)
        return -1.0 + min(pf or 0.0, 1.0) * 0.5, st
    rdd = st["ret_dd"] if np.isfinite(st["ret_dd"]) else 5.0
    sc = rdd * np.sqrt(max(st["r2"], 0)) * min(1.0, st["anios_pos"] / 80.0)
    sc *= 1 - 0.06 * max(0, complejidad(s) - 2)
    # a igual calidad, mejor la que opera más seguido: se confirma antes en papel (hasta +15 % con 1 por día)
    sc *= 1 + 0.15 * min(1.0, st["ops"] / (5 * 252.0))
    return float(sc), st


def _eval(s):
    return puntaje(s)


# ---------------------------------------------------------------- evolución
def evolucionar(semilla=1, islas=4, poblacion=40, generaciones=12, migrar_cada=4, sym="NQ",
                perfil=None, objetivo=None, procesos=4, inicial=None, log=print, tfs=("M5", "M15", "M30")):
    r = random.Random(semilla)
    perfil = perfil or {}; objetivo = objetivo or {}
    vistos = {}
    t0 = time.time()

    def evaluar(lista):
        nuevos = [s for s in lista if huella(s) not in vistos]
        if nuevos:
            res = pool.map(_eval, nuevos, chunksize=2)
            for s, (sc, st) in zip(nuevos, res):
                vistos[huella(s)] = (sc, st, s)
        # un NaN se ordenaría primero en argsort: se trata como el peor puntaje
        return np.nan_to_num(np.array([vistos[huella(s)][0] for s in lista], float), nan=-1e9, posinf=-1e9, neginf=-1e9)

    with Pool(procesos, initializer=_init, initargs=(perfil, objetivo), maxtasksperchild=200) as pool:
        pobl = []
        for i in range(islas):
            base = [normalizar(x) for x in (inicial or [])]
            base += [aleatoria(r, sym, tfs) for _ in range(poblacion * 3 - len(base))]   # 3x y nos quedamos con las mejores
            sc = evaluar(base)
            orden = np.argsort(sc)[::-1][:poblacion]
            pobl.append([base[j] for j in orden])
        for g in range(generaciones):
            for i in range(islas):
                P = pobl[i]
                sc = evaluar(P)
                orden = np.argsort(sc)[::-1]
                elite = [P[j] for j in orden[: max(2, poblacion // 10)]]
                def torneo():
                    c = r.sample(range(len(P)), 3)
                    return P[max(c, key=lambda j: sc[j])]
                hijos = list(elite)
                while len(hijos) < poblacion:
                    if r.random() < 0.6:
                        h = cruce(torneo(), torneo(), r)
                    else:
                        h = torneo()
                    if r.random() < 0.5:
                        h = mutar(h, r, tfs)
                    hijos.append(h)
                # sangre nueva: duplicados y el 10 % más débil se reemplazan por aleatorias
                hs = set(); limpio = []
                for h in hijos:
                    k = huella(h)
                    limpio.append(h if k not in hs else aleatoria(r, sym, tfs)); hs.add(k)
                pobl[i] = limpio
                sc = evaluar(pobl[i])
                peor = np.argsort(sc)[: poblacion // 10]
                for j in peor:
                    pobl[i][j] = aleatoria(r, sym, tfs)
            if migrar_cada and (g + 1) % migrar_cada == 0 and islas > 1:
                for i in range(islas):
                    sc = evaluar(pobl[i])
                    mejor = pobl[i][int(np.argmax(sc))]
                    pobl[(i + 1) % islas][r.randrange(poblacion)] = copy.deepcopy(mejor)
            errores = [v[1]["error"] for v in vistos.values() if "error" in v[1]]
            if errores:   # antes se tragaban: una estrategia rota solo recibía -1e9
                log(f"  {len(errores)} estrategias no se pudieron simular (ejemplo: {errores[0]})")
            top = sorted(vistos.values(), key=lambda x: -x[0])[:3]
            log(f"gen {g + 1}/{generaciones}: evaluadas {len(vistos)}, mejor puntaje {top[0][0]:.2f} "
                f"(PF {top[0][1].get('pf')}, ops {top[0][1].get('ops')}), {time.time() - t0:.0f} s")
    return vistos
