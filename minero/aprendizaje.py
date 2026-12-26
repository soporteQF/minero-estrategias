"""Aprendizaje del generador: qué bloques y niveles aguantan el papel.

Cada estrategia en papel aporta una nota entre -1 y +1: retirada = -1, lista para escalar = +1, consistente = +0,6;
mientras corre, cuánto se aparta de su historial, pesado por cuántas operaciones lleva sobre 30. La nota de
un tipo de bloque (o de un nivel de precio) es el promedio de las estrategias que lo usan. El peso de fábrica
se multiplica por (1 + 0,5 x nota) y se mezcla con un 25 % de exploración pareja, para no encerrarse en lo
que ya se conoce. Con poco papel, los pesos casi no se mueven.
"""
import json

import numpy as np

from . import registro as reg
from .config import ESTADO_DIR

ARCHIVO = ESTADO_DIR / "aprendizaje.json"
EXPLORACION = 0.25

OSC = {"rsi", "stoch", "roc", "body", "range_atr"}
ESTADISTICA = {"rango_pct", "p_max", "p_min", "ext_up", "ext_dn", "rev_up", "rev_dn"}
NOMBRE_BLOQUE = {"_cond_precio": "precio contra un nivel", "_cond_osc": "osciladores",
                 "_cond_estructura": "estructura del día", "_cond_estadistica": "rango del día y niveles previos"}


def _tipo(c):
    """A qué familia de bloques pertenece una condición de entrada."""
    inds = set()
    def ver(x):
        if isinstance(x, dict):
            if "i" in x:
                inds.add(x["i"])
            for v in x.values():
                ver(v)
        elif isinstance(x, list):
            for v in x:
                ver(v)
    ver(c)
    if inds & ESTADISTICA:
        return "_cond_estadistica", inds
    if inds & OSC:
        return "_cond_osc", inds
    par = next((c[k] for k in ("gt", "lt", "xa", "xb") if k in c), None)
    if par and all(isinstance(x, dict) and x.get("i") not in (None, "close") for x in par):
        return "_cond_estructura", inds   # dos niveles entre sí: medias, VWAPs, gap
    return "_cond_precio", inds


def nota(e):
    """-1 retirada, +1 lista para escalar. Mientras corre, cuánto se aparta de su historial (z de la prueba de
    consistencia, a favor o en contra), pesado por cuántas operaciones lleva sobre 30."""
    if e["estado"] == "retirada":
        return -1.0, 1.0
    try:
        ev = json.loads(e["evidencia"]) if e["evidencia"] else None
    except Exception:
        ev = None
    if not ev:
        return 0.0, 0.0
    # la que llegó por la demo (camino corto) todavía no demostró nada en papel: cuenta por lo que lleva
    if e["estado"] == "confirmada" and ev.get("ruta") != "corta":
        return (1.0 if ev.get("etapa", 3) >= 4 else 0.6), 1.0
    if ev.get("z") is None or not ev.get("ops"):
        return 0.0, 0.0
    return float(np.clip(ev["z"] / 2.0, -1, 1)), min(1.0, ev.get("ops", 0) / 30.0)


def calcular(c=None):
    from .generator import NIVELES, BLOQUES_BASE
    import random
    c = c or reg.conectar()
    # nombre del indicador de cada nivel del generador (para casar con lo que usan las estrategias)
    r = random.Random(0)
    nombres_niveles = [f(r)["i"] for f in NIVELES]
    acum_b = {k: [] for k in BLOQUES_BASE}; acum_n = {k: [] for k in nombres_niveles}
    detalle = []
    for e in reg.todas(c):
        n, peso = nota(e)
        if peso <= 0:
            continue
        spec = json.loads(e["spec"])
        ent = spec.get("entrada_larga", {})
        conds = ent.get("y", [ent])
        tipos = set(); inds = set()
        for cnd in conds:
            t, i = _tipo(cnd)
            tipos.add(t); inds |= i
        for t in tipos:
            acum_b[t].append((n, peso))
        for nv in nombres_niveles:
            if nv in inds:
                acum_n[nv].append((n, peso))
        detalle.append(dict(nombre=e["nombre"], estado=e["estado"], nota=round(n, 2), peso=round(peso, 2),
                            bloques=sorted(NOMBRE_BLOQUE[t] for t in tipos)))

    def media(v):
        w = sum(p for _, p in v)
        return float(sum(n * p for n, p in v) / w) if w > 0 else 0.0, round(w, 2)

    pb = {}; info_b = []
    for k, base in BLOQUES_BASE.items():
        m, w = media(acum_b[k])
        pb[k] = base * (1 + 0.5 * m)
    tot = sum(pb.values())
    pb = {k: (1 - EXPLORACION) * v / tot + EXPLORACION / len(pb) for k, v in pb.items()}
    for k in BLOQUES_BASE:
        m, w = media(acum_b[k])
        info_b.append(dict(bloque=NOMBRE_BLOQUE[k], clave=k, peso=round(pb[k], 3), base=round(BLOQUES_BASE[k], 3),
                           nota=round(m, 2), evidencia=w, estrategias=len(acum_b[k])))
    pn = []; info_n = []
    for k in nombres_niveles:
        m, w = media(acum_n[k])
        pn.append((1 - EXPLORACION) * (1 + 0.5 * m) + EXPLORACION)
        info_n.append(dict(nivel=k, peso=round(pn[-1], 3), nota=round(m, 2), evidencia=w, estrategias=len(acum_n[k])))
    out = dict(bloques=pb, niveles=pn, info_bloques=info_b, info_niveles=info_n, estrategias=detalle,
               exploracion=EXPLORACION, calculado=reg.ahora())
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def aplicar(log=print, c=None):
    """Calcula los pesos y los deja puestos en el generador para la búsqueda que sigue."""
    from .generator import usar_pesos
    a = calcular(c)
    usar_pesos(a["bloques"], a["niveles"])
    txt = ", ".join(f"{x['bloque']} {100 * x['peso']:.0f} %" for x in a["info_bloques"])
    log(f"  aprendizaje: {txt} (exploración {100 * EXPLORACION:.0f} %)")
    return a


def cargar():
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return None
