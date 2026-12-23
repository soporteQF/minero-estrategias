"""Modo afinar: probar miles de variantes alrededor de UNA estrategia que ya funciona y quedarse con
UNA versión final robusta. Cuando termina, pasa a la siguiente estrategia de la cola (minero.json).

Cómo evita engañarse a sí mismo (optimizar mucho una idea es la forma más fácil de sobreajustar):
  1. La evolución solo ve 2017-2021 (IS). 2022-2023 (OOS) se usa para elegir; 2024 en adelante
     (CIEGO) y el periodo de papel NO se usan para elegir: se miran una sola vez, al final.
  2. Se prefiere una meseta y no un pico: cada candidata se juzga por cómo les va a sus vecinas
     (los mismos genes movidos un poco) en 2022-2023, no por su mejor número. La original compite igual.
  3. Castigo por complejidad: un filtro extra tiene que ganarse su lugar.
  4. Se cuentan TODOS los ensayos: el Sharpe deflactado y el PBO usan el total probado.
  5. La versión final tiene que pasar las 16 pruebas del examen (walk-forward incluido).

Genes que se mueven alrededor de la base:
  temporalidad, k y días de la zona de ruido, margen en ATR, lados, ventana de entradas y cierre,
  0 a 3 filtros extra (gap, VWAP, VWAP de 24 h, cruce de medias, máximo nocturno, máximo de ayer,
  momentum, RSI, tamaño de la vela, día de la semana), salida, stop, objetivo, trailing,
  máximo de operaciones por día y máximo de velas en la operación.

Uso:
  python -m minero.afinar                    # sigue afinando la estrategia que toca en la cola
  python -m minero.afinar --ensayos 20000    # una tanda más grande (en tu PC)
  python -m minero.afinar --estado           # cómo va
"""
import argparse
import copy
import gzip
import json
import random
import time
import warnings
import numpy as np
import pandas as pd
from multiprocessing import Pool
from pathlib import Path
from .config import ESTADO_DIR
from .generator import huella, puntaje, _init
from .strategy import backtest, espejo
from .metrics import stats, diario, diario_en, pbo, sharpe_deflactado, sesiones_anio
from .validate import validar, sesiones, recorte, PERIODOS
from . import profiles

warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parent.parent
CARPETA = ESTADO_DIR / "afinar"

# ---------------------------------------------------------------- espacio de búsqueda
def rango(a, b, paso):
    n = int(round((b - a) / paso))
    return [round(a + i * paso, 4) for i in range(n + 1)]


GRILLA = {
    "tf": ["M5", "M15", "M30", "H1"],
    "k": rango(0.6, 2.0, 0.05),
    "look": list(range(7, 41)),
    "off": [0.0] + rango(0.05, 1.0, 0.05),
    "lados": ["ambos", "largo", "corto"],
    "inicio": ["09:30", "09:45", "10:00", "10:30", "11:00"],
    "ultima": ["11:00", "12:00", "13:00", "14:00", "15:00", "15:29"],
    "cierre": ["14:00", "15:00", "15:30", "15:45", "15:59"],
    "salida": ["banda_o_vwap", "banda", "vwap", "ema", "ninguna", "extremo", "nivel_previo"],
    "salida_ema": [9, 20, 50],
    "stop_tipo": ["pts", "atr"],
    "stop_pts": list(range(30, 205, 5)),
    "stop_atr": rango(0.5, 5.0, 0.1),
    "obj": [0.0] + rango(1.0, 6.0, 0.25),          # 0 = sin objetivo
    "tr_act": [0.0] + rango(0.5, 4.0, 0.1),        # 0 = sin trailing
    "tr_dist": rango(0.3, 3.0, 0.1),
    "max_ops": [1, 2, 3, 5, 10, 20],
    "max_barras": [0, 4, 8, 12, 20, 30],
}
NUMERICOS = ["k", "look", "off", "stop_pts", "stop_atr", "obj", "tr_act", "tr_dist", "max_barras"]

FILTROS = {   # tipo -> (parámetros con su grilla, es direccional)
    "gap": ({}, True),
    "vwap": ({}, True),
    "vwaps": ({}, True),
    "ema": ({"a": [9, 20, 50], "b": [50, 100, 200]}, True),
    "onh": ({}, True),
    "pdh": ({}, True),
    "roc": ({"n": [3, 6, 12, 24], "v": [0.0, 0.1, 0.2, 0.3, 0.5]}, True),
    "rsi": ({"n": [5, 9, 14, 21], "v": [50, 55, 60, 65]}, True),
    "rango": ({"v": rango(1.0, 3.0, 0.25)}, False),
    "dia": ({"d": [0, 1, 2, 3, 4]}, False),
    # rango estadístico del día y niveles de revisita
    "no_tarde": ({"v": [50, 60, 70, 80, 90], "look": [10, 20, 40]}, False),
    "min_hecho": ({"v": [0.5, 0.6, 0.7, 0.8], "look": [120, 250]}, True),
    "max_abierto": ({"v": [0.3, 0.4, 0.5], "look": [120, 250]}, True),
    "espacio": ({"m": [0.2, 0.5, 1.0], "look": [10, 20, 40]}, True),
    "revisita": ({"nivel": ["pdh", "pwh", "onh"], "v": [0.4, 0.5, 0.6, 0.7], "look": [120, 250]}, True),
}
NOMBRE_FILTRO = {"gap": "gap a favor", "vwap": "cierre del lado bueno del VWAP", "vwaps": "VWAP de la sesión sobre el de 24 h",
                 "ema": "cruce de medias a favor", "onh": "cierre fuera del rango nocturno", "pdh": "cierre fuera del rango de ayer",
                 "roc": "momentum a favor", "rsi": "RSI a favor", "rango": "vela no demasiado grande", "dia": "sin operar un día de la semana",
                 "no_tarde": "no entrar si el día ya recorrió mucho de su rango típico",
                 "min_hecho": "el mínimo del día probablemente ya se hizo", "max_abierto": "el máximo del día probablemente no se hizo",
                 "espacio": "queda recorrido hasta el extremo proyectado", "revisita": "nivel previo que suele volver a tocarse"}


def cond_filtro(f):
    t = f["tipo"]
    if t == "gap":
        return {"gt": [{"i": "rth_open"}, {"i": "pdc"}]}
    if t == "vwap":
        return {"gt": [{"i": "close"}, {"i": "vwap"}]}
    if t == "vwaps":
        return {"gt": [{"i": "vwap"}, {"i": "vwap_eth"}]}
    if t == "ema":
        return {"gt": [{"i": "ema", "n": f["a"]}, {"i": "ema", "n": f["b"]}]}
    if t == "onh":
        return {"gt": [{"i": "close"}, {"i": "onh"}]}
    if t == "pdh":
        return {"gt": [{"i": "close"}, {"i": "pdh"}]}
    if t == "roc":
        return {"gt": [{"i": "roc", "n": f["n"]}, {"v": f["v"]}]}
    if t == "rsi":
        return {"gt": [{"i": "rsi", "n": f["n"]}, {"v": f["v"]}]}
    if t == "rango":
        return {"lt": [{"i": "range_atr"}, {"v": f["v"]}]}
    if t == "dia":
        return {"no": {"dia": [f["d"]]}}
    if t == "no_tarde":
        return {"lt": [{"i": "rango_pct", "look": f["look"]}, {"v": f["v"]}]}
    if t == "min_hecho":
        return {"gt": [{"i": "p_min", "look": f["look"]}, {"v": f["v"]}]}
    if t == "max_abierto":
        return {"lt": [{"i": "p_max", "look": f["look"]}, {"v": f["v"]}]}
    if t == "espacio":
        return {"lt": [{"i": "close"}, {"i": "ext_up", "look": f["look"]}], "atr": f["m"]}
    if t == "revisita":
        return {"gt": [{"i": "rev_up", "nivel": f["nivel"], "look": f["look"]}, {"v": f["v"]}]}
    raise ValueError(t)


def a_estrategia(g, base):
    """Genes -> estrategia (JSON del motor)."""
    banda = {"i": "noise_up", "k": g["k"], "look": int(g["look"])}
    entrada = {"gt": [{"i": "close"}, banda]}
    if g["off"] > 0:
        entrada["atr"] = g["off"]
    larga = [entrada]; corta = [espejo(entrada)]
    for f in g["filtros"]:
        c = cond_filtro(f)
        larga.append(c)
        corta.append(espejo(c) if FILTROS[f["tipo"]][1] else copy.deepcopy(c))
    cierre = g["cierre"] if g["cierre"] > g["ultima"] else "15:59"
    s = {
        "simbolo": base.get("simbolo", "NQ"), "tf": g["tf"],
        "sesion": {"inicio": g["inicio"], "ultima_entrada": g["ultima"], "cierre": cierre},
        "lados": g["lados"],
        "entrada_larga": {"y": larga}, "entrada_corta": {"y": corta},
        "orden": {"tipo": "mercado"},
        "stop": {"pts": g["stop_pts"]} if g["stop_tipo"] == "pts" else {"atr": g["stop_atr"]},
        "max_ops_dia": int(g["max_ops"]),
    }
    if g["salida"] == "banda_o_vwap":
        s["salida_larga"] = {"o": [{"lt": [{"i": "close"}, banda]}, {"lt": [{"i": "close"}, {"i": "vwap"}]}]}
    elif g["salida"] == "banda":
        s["salida_larga"] = {"lt": [{"i": "close"}, banda]}
    elif g["salida"] == "vwap":
        s["salida_larga"] = {"lt": [{"i": "close"}, {"i": "vwap"}]}
    elif g["salida"] == "ema":
        s["salida_larga"] = {"xb": [{"i": "close"}, {"i": "ema", "n": int(g["salida_ema"])}]}
    elif g["salida"] == "extremo":       # sale al llegar al extremo proyectado del día
        s["salida_larga"] = {"gt": [{"i": "close"}, {"i": "ext_up", "look": 20}]}
    elif g["salida"] == "nivel_previo":  # sale al tocar el máximo de ayer
        s["salida_larga"] = {"xa": [{"i": "high"}, {"i": "pdh"}]}
    if g["obj"] > 0:
        s["objetivo"] = {"r": g["obj"]}
    if g["tr_act"] > 0:
        s["trailing"] = {"act_atr": g["tr_act"], "dist_atr": g["tr_dist"]}
    if g["max_barras"]:
        s["max_barras"] = int(g["max_barras"])
    return s


def genes_base(base):
    """Lee la estrategia base (zona de ruido) como genes. Lo que no reconoce queda en su valor neutro."""
    e = base["entrada_larga"]
    conds = e["y"] if "y" in e else [e]
    banda = next(c for c in conds if "gt" in c and c["gt"][1].get("i") == "noise_up")
    st = base.get("stop", {"pts": 75})
    g = dict(tf=base.get("tf", "M30"), k=banda["gt"][1]["k"], look=banda["gt"][1]["look"], off=banda.get("atr", 0.0),
             lados=base.get("lados", "ambos"), inicio=base["sesion"]["inicio"], ultima=base["sesion"]["ultima_entrada"],
             cierre=base["sesion"]["cierre"], filtros=[], salida="ninguna", salida_ema=20,
             stop_tipo="pts" if "pts" in st else "atr", stop_pts=st.get("pts", 75), stop_atr=st.get("atr", 2.0),
             obj=base.get("objetivo", {}).get("r", 0.0), tr_act=(base.get("trailing") or {}).get("act_atr", 0.0),
             tr_dist=(base.get("trailing") or {}).get("dist_atr", 1.0), max_ops=base.get("max_ops_dia", 1),
             max_barras=base.get("max_barras", 0))
    sl = json.dumps(base.get("salida_larga", {}))
    if "noise_up" in sl and "vwap" in sl:
        g["salida"] = "banda_o_vwap"
    elif "noise_up" in sl:
        g["salida"] = "banda"
    elif "vwap" in sl:
        g["salida"] = "vwap"
    for c in conds:
        if c is banda:
            continue
        if c == {"gt": [{"i": "rth_open"}, {"i": "pdc"}]}:
            g["filtros"].append({"tipo": "gap"})
    for k in ("ultima", "cierre", "inicio"):   # valores que no están en la grilla se agregan, para poder volver a la base
        if g[k] not in GRILLA[k]:
            GRILLA[k] = sorted(GRILLA[k] + [g[k]])
    return g


def complejidad(g, g0):
    n = len(g["filtros"]) + (g["obj"] > 0) + (g["tr_act"] > 0) + (g["max_barras"] > 0) + (g["off"] > 0)
    n0 = len(g0["filtros"]) + (g0["obj"] > 0) + (g0["tr_act"] > 0) + (g0["max_barras"] > 0) + (g0["off"] > 0)
    return max(0, n - n0)


# ---------------------------------------------------------------- operadores
def _cerca(lista, v, r, salto=2):
    i = min(range(len(lista)), key=lambda j: abs(lista[j] - v) if isinstance(v, (int, float)) else (lista[j] != v))
    j = min(len(lista) - 1, max(0, i + r.randint(-salto, salto)))
    return lista[j]


def filtro_al_azar(r, excluir=()):
    t = r.choice([x for x in FILTROS if x not in excluir])
    f = {"tipo": t}
    for p, vals in FILTROS[t][0].items():
        f[p] = r.choice(vals)
    if t == "ema" and f["a"] >= f["b"]:
        f["a"], f["b"] = 9, 50
    return f


def mutar(g, r, fuerza=1):
    g = copy.deepcopy(g)
    for _ in range(fuerza):
        x = r.random()
        if x < 0.45:
            k = r.choice(NUMERICOS)
            g[k] = _cerca(GRILLA[k], g[k], r, 3) if r.random() < 0.75 else r.choice(GRILLA[k])
        elif x < 0.65:
            tipos = [f["tipo"] for f in g["filtros"]]
            y = r.random()
            if (y < 0.4 or not g["filtros"]) and len(g["filtros"]) < 3:
                g["filtros"].append(filtro_al_azar(r, tipos))
            elif y < 0.7 and g["filtros"]:
                g["filtros"].pop(r.randrange(len(g["filtros"])))
            elif g["filtros"]:
                i = r.randrange(len(g["filtros"])); f = g["filtros"][i]
                if FILTROS[f["tipo"]][0]:
                    p = r.choice(list(FILTROS[f["tipo"]][0]))
                    f[p] = r.choice(FILTROS[f["tipo"]][0][p])
        else:
            k = r.choice(["tf", "lados", "inicio", "ultima", "cierre", "salida", "salida_ema", "stop_tipo", "max_ops"])
            g[k] = r.choice(GRILLA[k])
    if g["ultima"] <= g["inicio"]:
        g["ultima"] = r.choice([h for h in GRILLA["ultima"] if h > g["inicio"]])
    return g


def cruzar(a, b, r):
    return {k: copy.deepcopy(a[k] if r.random() < 0.5 else b[k]) for k in a}


def vecinas(g, n, r):
    """Las mismas reglas con los números movidos 1-2 pasos de la grilla (para medir la meseta)."""
    out = []
    for _ in range(n):
        v = copy.deepcopy(g)
        for k in NUMERICOS:
            if k == "obj" and v[k] == 0 or k == "tr_act" and v[k] == 0 or k == "max_barras" and v[k] == 0 or k == "off" and v[k] == 0:
                continue
            if r.random() < 0.6:
                v[k] = _cerca(GRILLA[k], v[k], r, 2)
                if k in ("obj", "tr_act", "off") and v[k] == 0:
                    v[k] = g[k]
        out.append(v)
    return out


# ---------------------------------------------------------------- evaluación en paralelo
_BASE = {}


def _ini(perfil, objetivo, base):
    _init(perfil, objetivo); _BASE.update(base)


def _eval(g):
    s = a_estrategia(g, _BASE)
    sc, st = puntaje(s)
    return sc, {k: st.get(k) for k in ("pf", "ops", "neto", "dd", "sharpe", "ret_dd", "r2", "anios_pos")}


# ---------------------------------------------------------------- estado
def ruta(nombre):
    return CARPETA / nombre


def cargar_estado(nombre):
    p = ruta(nombre) / "estado.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        # un estado.json roto ya no tumba el afinado en cada corrida: se avisa y se sigue con la copia de git
        raise RuntimeError(f"afinar: {p} está roto ({e}); restaurarlo con git checkout") from e


def cargar_ensayos(nombre):
    p = ruta(nombre) / "ensayos.csv.gz"
    if not p.exists():
        return {}
    df = pd.read_csv(p)
    return {r.huella: (r.puntaje, json.loads(r.genes), json.loads(r.st)) for r in df.itertuples()}


def guardar(nombre, estado, ensayos, guardar_max=6000):
    d = ruta(nombre); d.mkdir(parents=True, exist_ok=True)
    from . import archivos
    filas = sorted(ensayos.items(), key=lambda kv: -kv[1][0])[:guardar_max]
    df = pd.DataFrame([dict(huella=h, puntaje=round(v[0], 4), genes=json.dumps(v[1]), st=json.dumps(v[2], default=float)) for h, v in filas])
    # los ensayos primero y el estado al final, cada uno de una vez (UTF-8): un corte a mitad no deja archivos rotos
    archivos.binario(d / "ensayos.csv.gz", gzip.compress(df.to_csv(index=False).encode("utf-8"), mtime=0))
    archivos.texto(d / "estado.json", json.dumps(estado, indent=1, ensure_ascii=False, default=float))


def describir_genes(g, g0):
    """Qué cambió respecto de la base, en palabras."""
    nombres_tf = {"M5": "5 min", "M15": "15 min", "M30": "30 min", "H1": "1 hora"}
    c = []
    if g["tf"] != g0["tf"]:
        c.append(f"velas de {nombres_tf[g['tf']]} (antes {nombres_tf[g0['tf']]})")
    if g["k"] != g0["k"] or g["look"] != g0["look"]:
        c.append(f"zona de ruido {str(g['k']).replace('.', ',')}× con {g['look']} días (antes {str(g0['k']).replace('.', ',')}× y {g0['look']})")
    if g["off"] != g0["off"]:
        c.append(f"entra {str(g['off']).replace('.', ',')} ATR más allá del borde" if g["off"] else "entra justo en el borde")
    if g["lados"] != g0["lados"]:
        c.append({"ambos": "compras y ventas", "largo": "solo compras", "corto": "solo ventas"}[g["lados"]])
    if (g["inicio"], g["ultima"]) != (g0["inicio"], g0["ultima"]):
        c.append(f"entradas de {g['inicio']} a {g['ultima']}")
    if g["cierre"] != g0["cierre"]:
        c.append(f"cierre a las {g['cierre']}")
    for f in g["filtros"]:
        if f not in g0["filtros"]:
            c.append(f"filtro nuevo: {NOMBRE_FILTRO[f['tipo']]}")
    for f in g0["filtros"]:
        if f not in g["filtros"]:
            c.append(f"sin el filtro {NOMBRE_FILTRO[f['tipo']]}")
    if g["salida"] != g0["salida"]:
        c.append({"banda_o_vwap": "sale al volver a la zona o cruzar el VWAP", "banda": "sale al volver a la zona de ruido",
                  "vwap": "sale al cruzar el VWAP", "ema": f"sale al cruzar la media de {g['salida_ema']}", "ninguna": "sin salida por regla",
                  "extremo": "sale al llegar al extremo proyectado del día", "nivel_previo": "sale al tocar el máximo de ayer"}[g["salida"]])
    sg = (g["stop_tipo"], g["stop_pts"] if g["stop_tipo"] == "pts" else g["stop_atr"])
    s0 = (g0["stop_tipo"], g0["stop_pts"] if g0["stop_tipo"] == "pts" else g0["stop_atr"])
    if sg != s0:
        c.append(f"stop a {sg[1]} {'puntos' if sg[0] == 'pts' else 'ATR'}".replace(".", ","))
    if g["obj"] != g0["obj"]:
        c.append(f"objetivo a {str(g['obj']).replace('.', ',')} veces el riesgo" if g["obj"] else "sin objetivo fijo")
    if g["tr_act"] != g0["tr_act"] or (g["tr_act"] and g["tr_dist"] != g0["tr_dist"]):
        c.append(f"trailing desde {g['tr_act']} ATR a {g['tr_dist']} ATR".replace(".", ",") if g["tr_act"] else "sin trailing")
    if g["max_ops"] != g0["max_ops"]:
        c.append(f"máximo {g['max_ops']} {'operaciones' if g['max_ops'] > 1 else 'operación'} por día")
    if g["max_barras"] != g0["max_barras"]:
        c.append(f"sale tras {g['max_barras']} velas" if g["max_barras"] else "sin límite de velas")
    return c


# ---------------------------------------------------------------- la tanda
def tanda(nombre_base, ensayos_nuevos=3000, procesos=4, perfil_nombre="dinero_real", semilla=None, log=print,
          total_objetivo=30000, estable_corridas=3):
    t0 = time.time()
    base = json.loads((RAIZ / "strategies" / f"{nombre_base}.json").read_text(encoding="utf-8"))
    perfil = profiles.cargar(perfil_nombre)
    g0 = genes_base(base)
    estado = cargar_estado(nombre_base) or dict(base=nombre_base, perfil=perfil_nombre, inicio=time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
                                               ensayos_total=0, corridas=[], curva=[], estado="afinando", final=None)
    ensayos = cargar_ensayos(nombre_base)
    r = random.Random(semilla if semilla is not None else int(time.time()))
    poblacion, islas = 60, 4
    log(f"Afinando {nombre_base}: {estado['ensayos_total']} ensayos previos; esta tanda: {ensayos_nuevos}")

    nuevos = 0
    with Pool(procesos, initializer=_ini, initargs=(perfil, perfil["filtros"]["is"], base), maxtasksperchild=200) as pool:
        def evaluar(lista):
            nonlocal nuevos
            pend = {}
            for g in lista:
                h = huella(a_estrategia(g, base))
                if h not in ensayos and h not in pend:
                    pend[h] = g
            if pend:
                res = pool.map(_eval, list(pend.values()), chunksize=4)
                for (h, g), (sc, st) in zip(pend.items(), res):
                    sc = sc * (1 - 0.05 * complejidad(g, g0)) if sc > 0 else sc
                    ensayos[h] = (sc, g, st)
                nuevos += len(pend)
            return np.nan_to_num(np.array([ensayos[huella(a_estrategia(g, base))][0] for g in lista], float),
                                 nan=-1e9, posinf=-1e9, neginf=-1e9)

        # población inicial: la base, sus vecinas y lo mejor de tandas anteriores
        previas = [v[1] for v in sorted(ensayos.values(), key=lambda v: -v[0])[: poblacion * islas // 2]]
        pobl = []
        for i in range(islas):
            P = [g0] + previas[i::islas] + [mutar(g0, r, r.choice([1, 1, 2, 3])) for _ in range(poblacion * 2)]
            sc = evaluar(P)
            orden = np.argsort(sc)[::-1][:poblacion]
            pobl.append([P[j] for j in orden])
        gen = 0
        while nuevos < ensayos_nuevos:
            gen += 1
            for i in range(islas):
                P = pobl[i]; sc = evaluar(P)
                orden = np.argsort(sc)[::-1]
                hijos = [P[j] for j in orden[:max(3, poblacion // 10)]]
                def torneo():
                    c = r.sample(range(len(P)), 3)
                    return P[max(c, key=lambda j: sc[j])]
                while len(hijos) < poblacion:
                    h = cruzar(torneo(), torneo(), r) if r.random() < 0.5 else torneo()
                    if r.random() < 0.7:
                        h = mutar(h, r, r.choice([1, 1, 2]))
                    hijos.append(h)
                # exploración: 15 % de cada generación son saltos grandes desde la base
                for j in range(poblacion - poblacion * 15 // 100, poblacion):
                    hijos[j] = mutar(g0, r, r.choice([2, 3, 4, 5]))
                pobl[i] = hijos
            if gen % 4 == 0:   # migración en anillo
                for i in range(islas):
                    sc = evaluar(pobl[i])
                    pobl[(i + 1) % islas][r.randrange(poblacion)] = copy.deepcopy(pobl[i][int(np.argmax(sc))])
            mejor = max(ensayos.values(), key=lambda v: v[0])
            estado["curva"].append([estado["ensayos_total"] + nuevos, round(mejor[0], 4)])
            if gen % 5 == 0:
                log(f"  gen {gen}: {nuevos} ensayos nuevos, mejor puntaje en 2017-2021 {mejor[0]:.3f} (PF {mejor[2].get('pf')}), {time.time() - t0:.0f} s")
    estado["ensayos_total"] += nuevos
    # la curva se guarda con a lo sumo 400 puntos
    cv = estado["curva"]
    if len(cv) > 400:
        idx = np.unique(np.linspace(0, len(cv) - 1, 400).astype(int))
        estado["curva"] = [cv[i] for i in idx]

    final = elegir_final(nombre_base, base, g0, ensayos, estado, perfil, perfil_nombre, procesos, log, r)
    anterior = (estado.get("final") or {}).get("huella")
    estado["final"] = final
    estable = contar_estable(estado["corridas"], final, anterior)
    estado["corridas"].append(dict(fecha=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), nuevos=nuevos, segundos=round(time.time() - t0),
                                   mejor_is=round(max(v[0] for v in ensayos.values()), 4),
                                   final=final.get("huella") if final else None, estable=estable))
    if estado["ensayos_total"] >= total_objetivo or (estable >= estable_corridas and estado["ensayos_total"] >= total_objetivo // 3):
        estado["estado"] = "terminado"
        if not (final and final.get("huella")):
            estado["sin_final"] = True
            log(f"Afinado TERMINADO sin versión final: {estado['ensayos_total']} ensayos y ninguna variante pasó las 16 pruebas; queda la original")
        else:
            log(f"Afinado TERMINADO: {estado['ensayos_total']} ensayos; la versión final no cambió en {estable} tandas")
    guardar(nombre_base, estado, ensayos)
    log(f"Tanda lista: {nuevos} ensayos nuevos ({estado['ensayos_total']} en total) en {time.time() - t0:.0f} s")
    return estado


def contar_estable(corridas, final, anterior):
    """Tandas seguidas con la misma versión final. Solo cuenta si hay una final de verdad: antes 'ninguna
    pasa' (None == None) también contaba como estable y el afinado podía terminar sin final."""
    if corridas and final and final.get("huella") and final.get("huella") == anterior:
        return corridas[-1].get("estable", 0) + 1
    return 0


def semilla_vecinas(g, base):
    """Semilla fija por candidata para elegir sus vecinas: la misma candidata se mide siempre contra las
    mismas vecinas, y la final ya no cambia de una tanda a otra por azar."""
    return int(huella(a_estrategia(g, base)), 16)


def _st_rango(s, perfil, a, b, sym="NQ"):
    tr = recorte(backtest(s, perfil=perfil, hasta=b), a, b)
    return stats(tr, sesiones(sym, a, b)), tr


def elegir_final(nombre_base, base, g0, ensayos, estado, perfil, perfil_nombre, procesos, log, r):
    """Elige UNA versión final sin mirar 2024+ ni el papel. Después la compara con la original en todo."""
    a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    oa, ob = PERIODOS["OOS"]
    sym = base.get("simbolo", "NQ")
    orden = sorted(ensayos.values(), key=lambda v: -v[0])
    top = [v for v in orden if v[0] > 0][:300]
    if not top:
        return None
    # 1) filtro rápido: tiene que ganar también en 2022-2023 (OOS)
    F = perfil["filtros"]
    pasan = []
    # la original compite con las mismas reglas: si ninguna variante tiene mejor meseta, la final es la original
    sc0 = next((v[0] for v in ensayos.values() if v[1] == g0), 0.0)
    for sc, g, st in [(sc0, g0, {})] + [t for t in top if t[1] != g0]:
        s = a_estrategia(g, base)
        so, _ = _st_rango(s, perfil, oa, ob, sym)
        if so["ops"] >= 30 and (so["pf"] or 0) >= F["oos"]["pf_min"] and so["neto"] > F["oos"]["neto_min"]:
            pasan.append((sc, g, st, so))
        if len(pasan) >= 30:
            break
    log(f"  {len(pasan)} de las mejores en 2017-2021 también ganan en 2022-2023")
    # 2) meseta: cómo les va a 12 vecinas en 2022-2023. Solo fuera de muestra: 2017-2021 ya lo usó la
    #    evolución para subir el puntaje, así que medir ahí premiaría el sobreajuste.
    filas = []
    for sc, g, st, so in pasan:
        # vecinas fijas por candidata: con vecinas al azar en cada tanda la meseta (y la final) cambiaba sola
        vs = vecinas(g, 12, random.Random(semilla_vecinas(g, base)))
        res = []
        for v in vs:
            sv, _ = _st_rango(a_estrategia(v, base), perfil, oa, ob, sym)
            res.append(sv)
        rdd = [x["ret_dd"] if np.isfinite(x.get("ret_dd", np.nan)) else 0 for x in res]
        pos = 100 * np.mean([x["neto"] > 0 for x in res])
        filas.append(dict(g=g, is_sc=sc, oos_pf=so["pf"], meseta=float(np.median(rdd)), meseta_min=float(np.percentile(rdd, 10)), vecinas_pos=pos))
        if g == g0:
            log(f"  la original: meseta {filas[-1]['meseta']:.2f} en 2022-2023, vecinas rentables {pos:.0f} %")
    estado["ensayos_total_meseta"] = estado.get("ensayos_total_meseta", 0) + 12 * len(filas)
    filas.sort(key=lambda f: -(f["meseta"] * (f["vecinas_pos"] / 100)))
    # 3) Sharpe deflactado con todos los ensayos y la varianza real de sus Sharpes
    srs = np.array([v[2].get("sharpe") or 0 for v in ensayos.values() if v[2].get("sharpe") == v[2].get("sharpe")]) / np.sqrt(sesiones_anio(sesiones(sym, a, b)))
    var_sr = float(np.var(srs)) if len(srs) > 10 else None
    n_total = estado["ensayos_total"] + estado.get("ensayos_total_meseta", 0)
    # 4) examen completo de las 6 mejores mesetas, en orden; la primera que pasa las 16 pruebas es la final
    elegido = None
    examinadas = []
    for f in filas[:6]:
        s = a_estrategia(f["g"], base); s["nombre"] = f"{nombre_base}_afinada"
        R, tr = validar(s, perfil_nombre, n_pruebas=n_total)
        pasa = sum(x["pasa"] for x in R["pruebas"])
        examinadas.append(dict(huella=huella(s), meseta=round(f["meseta"], 2), pruebas=f"{pasa}/{len(R['pruebas'])}", robusta=R["robusta"]))
        log(f"  candidata {huella(s)}: meseta {f['meseta']:.2f}, vecinas rentables {f['vecinas_pos']:.0f} %, examen {pasa}/{len(R['pruebas'])}")
        if R["robusta"]:
            elegido = (f, s, R, tr); break
    if not elegido:
        log("  ninguna candidata pasó las 16 pruebas en esta tanda")
        return dict(huella=None, examinadas=examinadas)
    f, s, R, tr = elegido
    # 5) recién ahora se mira el ciego y el papel, de la final y de la original
    dsr = sharpe_deflactado(stats(recorte(tr, a, b), sesiones(sym, a, b))["sharpe"], len(sesiones(sym, a, b)), n_total, var_sr_pruebas=var_sr,
                             periodos=sesiones_anio(sesiones(sym, a, b)))
    comp = comparar(base, s, perfil)
    M = []
    dias = sesiones(sym, a, b)
    for sc, g, st in top[:60]:
        M.append(diario_en(recorte(backtest(a_estrategia(g, base), perfil=perfil), a, b), dias).values)   # mismo calendario para todas
    prob = pbo(np.column_stack(M), 8) if len(M) >= 4 else None
    # veredicto: recién aquí se miran el ciego y el papel, y no cambian la elección; solo dicen si mejoró
    cg = {r["k"]: r for r in comp}
    def mejor_en(k):
        o, n = cg[k]["original"], cg[k]["final"]
        return (n.get("pf") or 0) >= (o.get("pf") or 0) and (n.get("neto") or 0) >= (o.get("neto") or 0)
    es_original = f["g"] == g0
    if es_original:
        veredicto = dict(clase="igual", texto="Ninguna variante superó a la original en las reglas de elección: la original se queda como está.")
    elif mejor_en("CIEGO") and mejor_en("PAPEL"):
        veredicto = dict(clase="mejora", texto="La versión final también rinde mejor en los datos que no vio (2024 en adelante y papel).")
    elif mejor_en("CIEGO") or mejor_en("PAPEL"):
        veredicto = dict(clase="mixto", texto="La versión final mejora en una parte de los datos que no vio y empeora en otra: no hay prueba clara de que sea mejor.")
    else:
        veredicto = dict(clase="peor", texto="La versión final gana más de 2017 a 2023, pero en los datos que no vio rinde menos que la original: es sobreajuste y la original se queda.")
    final = dict(huella=huella(s), genes=f["g"], spec=s, cambios=describir_genes(f["g"], g0), es_original=es_original, veredicto=veredicto,
                 meseta=round(f["meseta"], 2), meseta_p10=round(f["meseta_min"], 2), vecinas_pos=round(f["vecinas_pos"]),
                 pruebas=[dict(prueba=x["prueba"], valor=x["valor"], umbral=x["umbral"], pasa=x["pasa"]) for x in R["pruebas"]],
                 temporalidades=R.get("temporalidades"), ciego_ok=R["ciego_ok"], aprobada=R["aprobada"],
                 sharpe_deflactado=round(dsr, 3), pbo=round(prob, 3) if prob is not None else None,
                 ensayos_contados=n_total, comparacion=comp, examinadas=examinadas)
    log(f"  FINAL {final['huella']}: {'; '.join(final['cambios']) or 'igual a la base'}")
    log(f"  Sharpe deflactado con {n_total} ensayos: {dsr:.3f} | PBO del lote: {prob}")
    return final


def comparar(base, s, perfil):
    """Original contra final en cada periodo, con las mismas reglas de costos."""
    sym = base.get("simbolo", "NQ")
    reg = None
    try:
        from . import registro
        c = registro.conectar()
        for e in registro.todas(c):
            if e["nombre"] == base.get("nombre"):
                reg = e
    except Exception:
        pass
    desde = int(reg["alta_tday"]) if reg else 20261009
    hasta = int(sesiones(sym)[-1])
    periodos = [("IS", "Entrenamiento", *PERIODOS["IS"]), ("OOS", "Fuera de muestra", *PERIODOS["OOS"]),
                ("CIEGO", "Ciego", PERIODOS["CIEGO"][0], desde - 1), ("PAPEL", "Papel", desde, hasta)]
    out = []
    for k, t, a, b in periodos:
        fila = dict(k=k, t=t, desde=int(a), hasta=int(min(b, hasta)))
        for nom, sp in (("original", base), ("final", s)):
            st, _ = _st_rango(sp, perfil, a, min(b, hasta), sym)
            fila[nom] = {x: st.get(x) for x in ("ops", "neto", "pf", "dd", "sharpe", "ret_dd")}
        out.append(fila)
    return out


# ---------------------------------------------------------------- cola (minero.json)
def que_toca(conf):
    a = conf.get("afinar", {})
    if not a.get("activo"):
        return None
    for n in a.get("cola", []):
        e = cargar_estado(n)
        if not e or e.get("estado") != "terminado":
            return n
    return None


def paso_afinar(conf, log, procesos=None, ensayos=None):
    n = que_toca(conf)
    if not n:
        log("  afinar: nada en la cola")
        return None
    a = conf["afinar"]
    # semilla por fecha y número de tanda: dos tandas del mismo día no repiten la misma exploración (C6)
    previas = len((cargar_estado(n) or {}).get("corridas", []))
    return tanda(n, ensayos or a.get("por_noche", 3000), procesos or conf["busqueda"]["procesos"], conf["perfil"],
                 int(time.strftime("%Y%m%d", time.gmtime())) * 1000 + previas, log, a.get("total", 30000), a.get("estable_corridas", 3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--estrategia")
    ap.add_argument("--ensayos", type=int)
    ap.add_argument("--procesos", type=int)
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--solo-elegir", action="store_true", help="vuelve a elegir la final con los ensayos guardados, sin probar nuevos")
    x = ap.parse_args()
    conf = json.loads((RAIZ / "minero.json").read_text(encoding="utf-8"))
    if x.estado:
        for n in conf.get("afinar", {}).get("cola", []):
            e = cargar_estado(n)
            print(n, "->", "sin empezar" if not e else f"{e['estado']}, {e['ensayos_total']} ensayos, final {(e.get('final') or {}).get('huella')}")
    elif x.solo_elegir:
        n = x.estrategia or que_toca(conf)
        base = json.loads((RAIZ / "strategies" / f"{n}.json").read_text(encoding="utf-8"))
        e = cargar_estado(n); ens = cargar_ensayos(n)
        p = profiles.cargar(conf["perfil"])
        e["final"] = elegir_final(n, base, genes_base(base), ens, e, p, conf["perfil"], x.procesos or 4, print, random.Random(1))
        guardar(n, e, ens)
    elif x.estrategia:
        a = conf.get("afinar", {})
        tanda(x.estrategia, x.ensayos or a.get("por_noche", 3000), x.procesos or conf["busqueda"]["procesos"], conf["perfil"],
              None, print, a.get("total", 30000), a.get("estable_corridas", 3))
    else:
        paso_afinar(conf, print, x.procesos, x.ensayos)
