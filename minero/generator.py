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


def _cond_calendario(r):
    """Días especiales (calendario.py) o día de la semana. Se conocen antes de abrir."""
    from .calendario import TIPOS
    if r.random() < 0.3:
        d = r.randrange(5)
        return r.choice([{"dia": [d]}, {"no": {"dia": [d]}}])
    return {"cal": {"tipo": r.choice(TIPOS), "si": r.choice([1, 1, 0])}}


def _otro_indice(sym, r):
    return {"NQ": "ES", "ES": "NQ"}.get(sym) or r.choice(["NQ", "ES"])


def _cond_nq_es(r, sym="NQ"):
    """NQ contra ES: fuerza relativa desde la apertura o en n velas, y divergencias de máximos y mínimos (SMT)."""
    otro = _otro_indice(sym, r)
    t = r.choice(["rel_ap", "rel", "div", "div"])
    if t == "rel_ap":
        return {"gt": [{"i": "rel_ap", "otro": otro}, {"v": r.choice([-0.3, -0.15, 0.0, 0.15, 0.3])}]}
    if t == "rel":
        return {"gt": [{"i": "rel", "otro": otro, "n": r.choice([3, 6, 12, 24])}, {"v": r.choice([-0.2, -0.1, 0.0, 0.1, 0.2])}]}
    return {"gt": [{"i": "div", "otro": otro, "look": r.choice([5, 10, 20, 40])}, {"v": 0.5}]}


# reglas libres: series de precio (se comparan entre sí o por su distancia en ATR) y osciladores con lado
SERIES_PRECIO = [
    lambda r: {"i": "close"}, lambda r: {"i": "open"}, lambda r: {"i": "high"}, lambda r: {"i": "low"},
    lambda r: {"i": "ema", "n": r.choice([5, 9, 20, 50, 100, 200])},
    lambda r: {"i": "sma", "n": r.choice([5, 10, 20, 50, 100, 200])},
    lambda r: {"i": "vwap"}, lambda r: {"i": "vwap_eth"}, lambda r: {"i": "pdh"}, lambda r: {"i": "pdl"},
    lambda r: {"i": "pdc"}, lambda r: {"i": "onh"}, lambda r: {"i": "onl"}, lambda r: {"i": "rth_open"},
    lambda r: {"i": "or_high", "min": r.choice([5, 15, 30, 60])}, lambda r: {"i": "or_low", "min": r.choice([5, 15, 30, 60])},
    lambda r: {"i": "donch_hi", "n": r.choice([5, 10, 20, 40])}, lambda r: {"i": "donch_lo", "n": r.choice([5, 10, 20, 40])},
    lambda r: {"i": "bb_up", "n": r.choice([20, 40]), "k": r.choice([1.5, 2.0, 2.5])},
    lambda r: {"i": "bb_dn", "n": r.choice([20, 40]), "k": r.choice([1.5, 2.0, 2.5])},
    lambda r: {"i": "pwh"}, lambda r: {"i": "pwl"},
]
OSC_LADO = ["rsi", "stoch", "roc"]


def _cond_libre(r):
    """Reglas libres: cualquier serie contra cualquier otra (no solo el cierre contra un nivel), su distancia en
    ATR contra un umbral, un oscilador contra sí mismo en otro plazo, o la negación de una comparación. Los
    umbrales salen de rejillas cortas y cuentan como complejidad extra (puntaje), para no sobreajustar."""
    t = r.random()
    if t < 0.35:
        a, b = r.sample(SERIES_PRECIO, 2)
        c = {r.choice(["gt", "lt", "xa", "xb"]): [a(r), b(r)], "libre": 1}     # "libre" solo marca el filón
        if r.random() < 0.4:
            c["atr"] = r.choice([0.25, 0.5, 1.0])
        return c
    if t < 0.75:
        a, b = r.sample(SERIES_PRECIO, 2)
        return {r.choice(["gt", "lt"]): [{"i": "dif", "a": a(r), "b": b(r)}, {"v": r.choice([-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0])}]}
    if t < 0.92:
        o = r.choice(OSC_LADO)
        n1, n2 = sorted(r.sample([2, 5, 9, 14, 21, 50], 2))
        return {r.choice(["gt", "lt"]): [{"i": o, "n": n1}, {"i": o, "n": n2}], "libre": 1}
    a, b = r.sample(SERIES_PRECIO, 2)
    return {"no": {r.choice(["gt", "lt"]): [a(r), b(r)]}}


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


# filones (filones.py): piezas nuevas con peso propio dentro de cualquier isla, y pesos aprendidos de los fracasos
FILONES = {"activo": False, "pesos_piezas": {}, "extra": {}, "sym": "NQ"}
FUNC_FILON = {"precio": _cond_precio, "osc": _cond_osc, "estructura": _cond_estructura, "estadistica": _cond_estadistica,
              "regimen": _cond_regimen, "calendario": _cond_calendario, "nq_es": _cond_nq_es, "libre": _cond_libre}


def usar_filones(activo=True, sym="NQ", pesos_piezas=None, extra=None):
    """Enciende (o apaga) los filones: las piezas nuevas (calendario, NQ contra ES, libres) entran también en la
    mezcla normal con el peso 'extra' y cada pieza se acepta según lo que aprendió la cuenta de fracasos."""
    FILONES["activo"] = bool(activo); FILONES["sym"] = sym
    FILONES["pesos_piezas"] = dict(pesos_piezas or {})
    from .config import clase_de
    base = {"calendario": 0.06, "libre": 0.1} | ({"nq_es": 0.06} if clase_de(sym) == "indices" else {})
    FILONES["extra"] = dict(base if extra is None else extra)


def _crear(f, r):
    fn = FUNC_FILON.get(f, f) if isinstance(f, str) else f
    if fn is _cond_nq_es:
        return fn(r, FILONES["sym"])
    return fn(r)


def _aceptar(c, r):
    """La pieza que casi nunca pasa el examen se genera menos (piso en filones.DEFAULT['piso_pieza'])."""
    pp = FILONES["pesos_piezas"]
    if not pp:
        return True
    from .filones import pieza_cond
    return r.random() < min(1.0, pp.get(pieza_cond(c), 1.0) / 1.5)


def bloque(r, filon=None):
    if filon:
        return _crear(filon, r)
    opciones = list(BLOQUES)
    if FILONES["activo"] and FILONES["extra"]:
        tot_extra = sum(FILONES["extra"].values())
        opciones = [(f, w * (1 - tot_extra)) for f, w in BLOQUES] + [(FUNC_FILON[k], w) for k, w in FILONES["extra"].items()]
    for intento in range(4):
        x = r.random(); acc = 0; elegida = opciones[0][0]
        for f, w in opciones:
            acc += w
            if x <= acc:
                elegida = f; break
        c = _crear(elegida, r)
        if not FILONES["activo"] or intento == 3 or _aceptar(c, r):
            return c
    return c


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


# sesión de la noche (índices): entradas en Asia o Londres, salida antes o poco después de la apertura de Nueva York
NOCHE = dict(inicio=["18:00", "19:00", "20:00", "21:00", "02:00", "03:00", "04:00"],
             fin=["20:00", "22:00", "01:00", "03:00", "05:00", "07:00", "08:30"],
             cierre=["08:30", "09:25", "11:00"])
TFS_DIAS = ["H1", "H4", "D"]
DIAS = [2, 3, 5, 10]


def _sesion_noche(r):
    ini = r.choice(NOCHE["inicio"])
    fin = r.choice([h for h in NOCHE["fin"] if _rel(h) > _rel(ini)] or ["08:30"])
    cierre = r.choice([h for h in NOCHE["cierre"] if _rel(h) > _rel(fin)] or ["09:25"])
    return {"inicio": ini, "ultima_entrada": fin, "cierre": cierre}


def _sesion_dias(r, tf):
    # una vela diaria termina a las 17:00: su señal entra en la apertura de la sesión siguiente (18:00)
    # H4: velas de 9:30 a 13:30 y de 13:30 a 17:00 (la ventana tiene que incluir el final de alguna)
    fin = {"D": ["16:59"], "H4": ["15:00", "16:59"]}.get(tf) or ["12:00", "15:00", "16:59"]
    return {"inicio": "09:30", "ultima_entrada": r.choice(fin), "cierre": r.choice(["15:58", "15:58", "12:00"])}


def _poner_filon(s, filon, r, tfs):
    """Lleva la estrategia al filón de su isla: una condición del filón, o su horario / temporalidad."""
    conds = s["entrada_larga"]["y"]
    if filon == "noche":
        s["sesion"] = _sesion_noche(r)
        _limpiar_noche(s, r)
    elif filon == "varios_dias":
        s["tf"] = r.choice(TFS_DIAS); s["dias"] = r.choice(DIAS); s["sesion"] = _sesion_dias(r, s["tf"])
        s["max_ops_dia"] = 1; s.pop("gestion", None); s.pop("max_barras", None)
    elif filon in FUNC_FILON:
        c = bloque(r, filon)
        if len(conds) < 3 and r.random() < 0.5:
            conds.append(c)
        else:
            conds[r.randrange(len(conds))] = c
    return s


# indicadores que solo existen en la sesión regular (de noche valen NaN y la condición nunca se cumple)
SOLO_RTH = {"vwap", "rth_open", "or_high", "or_low", "noise_up", "noise_dn", "dual", "aper", "previa", "rel_ap",
            "vww", "emv", "orv", "cisd", "vgr"}


def _apto_noche(c):
    from .filones import _inds
    return not (_inds(c, set()) & SOLO_RTH)


def _limpiar_noche(s, r):
    """De noche: cambia las condiciones (y la salida) que usan indicadores de la sesión regular."""
    conds = s["entrada_larga"]["y"]
    for k, c in enumerate(conds):
        for _ in range(6):
            if _apto_noche(c):
                break
            c = bloque(r, r.choice(["precio", "osc", "libre", "estadistica"]))
        conds[k] = c if _apto_noche(c) else {"gt": [{"i": "close"}, {"i": "vwap_eth"}]}
    if "salida_larga" in s and not _apto_noche(s["salida_larga"]):
        s.pop("salida_larga")
    if s.get("orden", {}).get("tipo") != "mercado" and not _apto_noche(s["orden"].get("nivel", {})):
        s["orden"] = {"tipo": "mercado"}
    return s


def aleatoria(r, sym="NQ", tfs=("M5", "M15", "M30"), filon=None):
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
    if filon:
        _poner_filon(s, filon, r, tfs)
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
    if FILONES["activo"]:
        from .filones import filon_cond
        n += sum(1 for c in s["entrada_larga"]["y"] if filon_cond(c) == "libre")   # la regla libre pesa doble
        n += 1 if s.get("dias") else 0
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
    for clave in ("stop", "objetivo", "trailing", "orden", "salida_larga", "sesion", "tf", "max_ops_dia", "lados",
                  *(("gestion",) if GESTION["prob"] else ()), *(("dias",) if FILONES["activo"] else ())):
        if r.random() < 0.5:
            if clave in b:
                h[clave] = copy.deepcopy(b[clave])
            else:
                h.pop(clave, None)
    if FILONES["activo"]:
        _coherente(h)
    return h


def _coherente(s):
    """Varios días van con H1, H4 o diario, sin gestión; lo intradía no usa H4 ni diario."""
    if s.get("dias"):
        if s.get("tf") not in TFS_DIAS:
            s["tf"] = "H1"
        s.pop("gestion", None)
    elif s.get("tf") in ("H4", "D"):
        s["tf"] = "H1"
    return s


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
        if FILONES["activo"] and s.get("dias"):
            s["dias"] = r.choice(DIAS) if r.random() < 0.5 else s["dias"]
            s["sesion"] = _sesion_dias(r, s.get("tf", "H1"))
        elif FILONES["activo"] and _es_noche(s):
            s["sesion"] = _sesion_noche(r)
        else:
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
        s["tf"] = r.choice(TFS_DIAS if (FILONES["activo"] and s.get("dias")) else list(tfs))   # las de minero.json
    return s


def _es_noche(s):
    from .filones import es_noche
    return es_noche(s)


# ---------------------------------------------------------------- evaluación
_PERFIL = {}
_OBJ = {}
_REF = {}       # premio a lo distinto: resultado diario IS del equipo y de las que están en papel (filones.referencias)


def _init(perfil, objetivo, ref=None, filones=None):
    _PERFIL.update(perfil); _OBJ.update(objetivo)
    _REF.clear()
    if ref:
        _REF.update(ref)
    if filones:        # cada proceso de la búsqueda necesita los mismos filones que el principal
        usar_filones(**filones)


def _diario_is(o, a, b):
    dias = _REF["dias"]
    x = np.zeros(len(dias))
    t = np.asarray(o["tday"], np.int64); p = np.asarray(o["pnl"], float)
    m = (t >= a) & (t <= b)
    j = np.searchsorted(dias, t[m])
    ok = (j < len(dias))
    ok[ok] = dias[j[ok]] == t[m][ok]
    np.add.at(x, j[ok], p[m][ok])
    return x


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
    if _REF.get("dias") is not None:      # premio a lo distinto (filones.py): solo con 2017-2021
        from .filones import multiplicador_distinto
        m, det = multiplicador_distinto(_diario_is(o, a, b), _REF, _REF.get("peso", 1.0))
        sc *= m
        st = dict(st, distinto=det)
    return float(sc), st


def _eval(s):
    return puntaje(s)


# ---------------------------------------------------------------- evolución
def evolucionar(semilla=1, islas=4, poblacion=40, generaciones=12, migrar_cada=4, sym="NQ",
                perfil=None, objetivo=None, procesos=4, inicial=None, log=print, tfs=("M5", "M15", "M30"),
                filones_islas=None, ref=None):
    """filones_islas: un filón por isla (filones.elegir_islas) o None para la búsqueda de siempre. Cada isla
    nace con estrategias de su filón y, si un cruce o una mutación se lo quita, lo recupera la mayoría de las veces.
    ref: resultado diario IS del equipo y de las que están en papel, para premiar lo distinto."""
    r = random.Random(semilla)
    perfil = perfil or {}; objetivo = objetivo or {}
    vistos = {}
    t0 = time.time()
    fil = list(filones_islas or [None] * islas)
    fil = (fil + [None] * islas)[:islas]
    estado_filones = dict(activo=FILONES["activo"], sym=FILONES["sym"], pesos_piezas=FILONES["pesos_piezas"],
                          extra=FILONES["extra"]) if FILONES["activo"] else None

    def al_filon(h, i):
        f = fil[i]
        if f is None:
            return h
        from .filones import filones_de
        if f not in filones_de(h) and r.random() < 0.7:
            _poner_filon(h, f, r, tfs)
        elif f == "noche" and _es_noche(h):
            _limpiar_noche(h, r)
        return _coherente(h)

    def evaluar(lista):
        nuevos = [s for s in lista if huella(s) not in vistos]
        if nuevos:
            res = pool.map(_eval, nuevos, chunksize=2)
            for s, (sc, st) in zip(nuevos, res):
                vistos[huella(s)] = (sc, st, s)
        # un NaN se ordenaría primero en argsort: se trata como el peor puntaje
        return np.nan_to_num(np.array([vistos[huella(s)][0] for s in lista], float), nan=-1e9, posinf=-1e9, neginf=-1e9)

    with Pool(procesos, initializer=_init, initargs=(perfil, objetivo, ref, estado_filones), maxtasksperchild=200) as pool:
        pobl = []
        for i in range(islas):
            base = [normalizar(x) for x in (inicial or [])]
            if fil[i] is not None:      # una isla de un filón: las semillas (activas) quedan como máximo en un tercio
                base = base[:poblacion]
            base += [aleatoria(r, sym, tfs, fil[i]) for _ in range(poblacion * 3 - len(base))]   # 3x y nos quedamos con las mejores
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
                    hijos.append(al_filon(h, i) if fil[i] is not None else h)
                # sangre nueva: duplicados y el 10 % más débil se reemplazan por aleatorias
                hs = set(); limpio = []
                for h in hijos:
                    k = huella(h)
                    limpio.append(h if k not in hs else aleatoria(r, sym, tfs, fil[i])); hs.add(k)
                pobl[i] = limpio
                sc = evaluar(pobl[i])
                peor = np.argsort(sc)[: poblacion // 10]
                for j in peor:
                    pobl[i][j] = aleatoria(r, sym, tfs, fil[i])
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
