"""Gestión de la posición: la clave opcional "gestion" de una estrategia.

{"gestion": {
   "parcial":  [{"r": 1.0, "frac": 0.5}],            # cierra esa parte de lo abierto al ir a favor r veces el riesgo
   "proteger": {"r": 1.0, "a": 0.0},                  # al ir r a favor, el stop pasa a entrada + a veces el riesgo
   "acercar":  {"barras": 6, "r": 0.5},               # tras tantas velas, el objetivo se acerca a r veces el riesgo
   "sumar":    {"modo": "contra", "en": [0.4, 0.6], "pesos": [1, 1]},          # límites a esa parte del camino al stop
            #  {"modo": "favor", "en": [1.0], "pesos": [1], "stop": "promedio"}  # suma al ir a favor; el stop sube
            #  {"modo": "favor_cierre", ...}                                     # lo mismo, pero al cierre de la vela
   "pausa":    {"n": 3, "ses": 1}                     # tras n pérdidas seguidas, salta sesiones (0 = lo que queda del día)
            #  {"n": 3, "tam": 0.5}                   # o baja el tamaño hasta volver a ganar
}}

Unidades: el motor da el resultado de UNA unidad = el riesgo de 1 micro con entrada única. Un parcial o una suma no se
pueden hacer con 1 micro; lote() dice cuántos micros reales hacen falta y a cuántas unidades equivalen.
Sumar en contra NUNCA va sin stop: el stop es común y no se mueve, y el tamaño baja para que la pérdida total,
con todo lleno, sea la misma que la de una entrada única.
"""
import json

import numpy as np

MODOS = {"contra": 1, "favor": 2, "favor_cierre": 3}
STOPS = {"fijo": 0, "riesgo": 1, "promedio": 2, "sigue": 3}


def de(s):
    """La gestión de la estrategia, o None si no trae nada."""
    g = s.get("gestion") or {}
    return {k: v for k, v in g.items() if v} or None


def parciales(g):
    p = (g or {}).get("parcial") or []
    return sorted([p] if isinstance(p, dict) else p, key=lambda x: x["r"])


def revisar(s):
    """Lanza ValueError si la gestión pide algo que no se permite o no tiene sentido."""
    g = de(s)
    if not g:
        return
    malas = set(g) - {"parcial", "proteger", "acercar", "sumar", "pausa"}
    if malas:
        raise ValueError(f"gestión desconocida: {sorted(malas)}")
    for p in parciales(g):
        if not 0 < p["frac"] < 1 or p["r"] <= 0:
            raise ValueError(f"parcial inválido: {p}")
    q = g.get("sumar")
    if q:
        if not s.get("stop"):
            raise ValueError("sumar sin stop no está permitido")
        if q["modo"] not in MODOS or len(q["en"]) != len(q["pesos"]) or not q["en"]:
            raise ValueError(f"sumar inválido: {q}")
        if q["modo"] == "contra" and (not all(0 < f < 1 for f in q["en"]) or q.get("stop", "fijo") != "fijo"):
            raise ValueError("sumar en contra: solo entre la entrada y el stop, y el stop no se mueve")
        if q["modo"] != "contra" and q.get("stop", "riesgo") == "fijo":
            raise ValueError("sumar a favor: el stop tiene que subir para no pasar de la pérdida inicial")
        if any(w <= 0 or w > 1 for w in q["pesos"]):
            raise ValueError("sumar: cada suma es como mucho del tamaño de la primera entrada")


def peso_inicial(g):
    """Tamaño de la primera entrada para que la pérdida total con todo lleno sea la de una entrada única."""
    q = (g or {}).get("sumar")
    if not q or q["modo"] != "contra":
        return 1.0
    return 1.0 / (1.0 + sum(w * (1 - f) for f, w in zip(q["en"], q["pesos"])))


def argumentos(s, tfmin):
    """La gestión en los argumentos de engine.correr_gestion."""
    revisar(s)
    g = de(s) or {}
    P = parciales(g); q = g.get("sumar") or {}
    orden = np.argsort(q.get("en", []), kind="stable") if q else []
    pr = g.get("proteger") or {}; ac = g.get("acercar") or {}; pa = g.get("pausa") or {}
    modo = MODOS[q["modo"]] if q else 0
    return dict(par_r=np.array([p["r"] for p in P], float), par_f=np.array([p["frac"] for p in P], float),
                pro_r=float(pr.get("r", 0.0)), pro_a=float(pr.get("a", 0.0)),
                ac_min=int(ac.get("barras", 0) * tfmin), ac_r=float(ac.get("r", 0.0)),
                s_modo=modo, s_f=np.array([q["en"][i] for i in orden], float), s_q=np.array([q["pesos"][i] for i in orden], float),
                s_q0=peso_inicial(g), s_stop=STOPS[q.get("stop", "fijo" if modo == 1 else "riesgo")] if q else 0,
                pau_n=int(pa.get("n", 0)), pau_ses=int(pa.get("ses", 0)), pau_tam=float(pa.get("tam", 1.0)))


def lote(s):
    """El lote real más chico: micros de la primera entrada, máximo de micros abiertos y a cuántas unidades del
    motor equivale. Sin gestión: 1 micro = 1 unidad."""
    g = de(s)
    q = (g or {}).get("sumar"); P = parciales(g); pa = (g or {}).get("pausa") or {}
    pesos = list(q["pesos"]) if q else []
    entero = lambda x: abs(x - round(x)) < 0.02 and round(x) >= 1
    for n in range(1, 25):
        ok = all(entero(n * w) for w in pesos)
        for tam in {1.0, float(pa.get("tam", 1.0))}:
            ok = ok and entero(n * tam)
            abiertos = {n * tam} | {n * tam * (1 + sum(pesos[:i + 1])) for i in range(len(pesos))} if P else set()
            for x in abiertos:
                for p in P:
                    ok = ok and entero(x * p["frac"]); x -= x * p["frac"]
        if ok:
            break
    return dict(micros=n, micros_max=int(round(n * (1 + sum(pesos)))), unidades=round(n / peso_inicial(g), 4))


def _n(x):
    return f"{x:g}".replace(".", ",")


def _veces(r):
    return f"{_n(r)} {'vez' if r == 1 else 'veces'} el riesgo"


def describir(s):
    """En palabras sencillas, una línea por regla."""
    g = de(s)
    if not g:
        return []
    L = []
    for p in parciales(g):
        L.append(f"Cierra {_n(100 * p['frac'])} % al ir a favor {_veces(p['r'])}")
    if "proteger" in g:
        p = g["proteger"]
        donde = "a la entrada" if p.get("a", 0) == 0 else f"a {_veces(abs(p['a']))} {'por delante' if p['a'] > 0 else 'por detrás'} de la entrada"
        L.append(f"Protege: al ir a favor {_veces(p['r'])}, el stop pasa {donde}")
    if "acercar" in g:
        L.append(f"Tras {g['acercar']['barras']} velas, el objetivo se acerca a {_veces(g['acercar']['r'])}")
    if "sumar" in g:
        q = g["sumar"]
        partes = "; ".join(f"{_n(w)} de la primera al {_n(100 * f)} % del camino al stop" if q["modo"] == "contra"
                           else f"{_n(w)} de la primera al ir a favor {_veces(f)}" for f, w in zip(q["en"], q["pesos"]))
        if q["modo"] == "contra":
            L.append(f"Suma en contra: {partes}. Un solo stop, que no se mueve; la pérdida total es la misma que con una entrada")
        else:
            st = {"riesgo": "el stop sube para no perder más que al principio", "promedio": "el stop pasa al precio promedio",
                  "sigue": "el stop sigue a la última suma"}[q.get("stop", "riesgo")]
            L.append(f"Suma a favor{' al cierre de la vela' if q['modo'] == 'favor_cierre' else ''}: {partes}; {st}")
    if "pausa" in g:
        p = g["pausa"]
        que = f"opera al {_n(100 * p['tam'])} % del tamaño hasta volver a ganar" if p.get("tam", 1) < 1 else (
            f"descansa {p['ses']} {'sesión' if p['ses'] == 1 else 'sesiones'}" if p.get("ses") else "no opera más ese día")
        L.append(f"Tras {p['n']} pérdidas seguidas, {que}")
    lt = lote(s)
    if lt["micros_max"] > 1:
        L.append(f"Necesita al menos {lt['micros']} {'micro' if lt['micros'] == 1 else 'micros'} al entrar"
                 + (f" y hasta {lt['micros_max']} abiertos" if lt["micros_max"] > lt["micros"] else ""))
    return L


def _pelada(s):
    return json.dumps({k: v for k, v in s.items() if k not in ("nombre", "descripcion", "gestion")}, sort_keys=True)


def paralelas(specs):
    """{nombre de la versión: nombre de la original} para las que son otra ya activa con distinta gestión. Corren en papel
    al lado para compararlas, pero son la misma apuesta: no suman en la cartera ni suben el listón de las demás."""
    orig = {_pelada(s): s.get("nombre") for s in specs if not de(s)}
    return {s["nombre"]: orig[_pelada(s)] for s in specs if de(s) and _pelada(s) in orig}
