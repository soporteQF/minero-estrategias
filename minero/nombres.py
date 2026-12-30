"""Nombres en español para las estrategias que genera el minero.

El id interno (gen_xxxxxxxxxx) sigue siendo la clave; el nombre es lo que se muestra. Se arma con la idea de
la entrada, la temporalidad, la dirección y el horario, por ejemplo "Zona de ruido M5 · compras de mediodía".
Una vez dado, el nombre se guarda y no cambia; si dos coinciden, la segunda lleva "II", la tercera "III"...
"""
import json

from . import registro as reg

IDEA = [   # (indicador de la entrada, nombre de la idea), en orden de prioridad
    ("dual", "VWAP Dual"), ("vww", "VWAP Wave"), ("emv", "Cruce EMA y VWAP"), ("cisd", "Barrido y CISD"),
    ("orv", "Rango de apertura y VWAP"), ("previa", "Caja previa a la apertura"), ("aper", "Continuación de apertura"), ("vgr", "Vela grande"),
    ("noise_up", "Zona de ruido"), ("noise_dn", "Zona de ruido"),
    ("or_high", "Rango de apertura"), ("or_low", "Rango de apertura"),
    ("donch_hi", "Ruptura de canal"), ("donch_lo", "Ruptura de canal"),
    ("bb_up", "Bandas de Bollinger"), ("bb_dn", "Bandas de Bollinger"),
    ("pwh", "Máximo de la semana"), ("pdh", "Máximo de ayer"), ("onh", "Rango nocturno"),
    ("ext_up", "Rango del día"), ("rango_pct", "Rango del día"), ("p_max", "Extremos del día"), ("p_min", "Extremos del día"),
    ("rev_up", "Niveles previos"), ("rev_dn", "Niveles previos"),
    ("vwap_eth", "VWAP"), ("vwap", "VWAP"),
    ("rth_open", "Apertura"), ("pdc", "Gap"),
    ("rsi", "RSI"), ("stoch", "Estocástico"), ("roc", "Momentum"),
    ("ema", "Medias móviles"), ("sma", "Medias móviles"),
    ("body", "Vela fuerte"), ("range_atr", "Vela amplia"),
]
ROMANOS = ["", " II", " III", " IV", " V", " VI", " VII", " VIII", " IX", " X"]


def _indicadores(c, out):
    if isinstance(c, dict):
        if "i" in c:
            out.append(c["i"])
        for v in c.values():
            _indicadores(v, out)
    elif isinstance(c, list):
        for v in c:
            _indicadores(v, out)
    return out


def _horario(t):
    h, m = map(int, t.split(":"))
    x = h * 60 + m
    if x >= 18 * 60 or x < 3 * 60:
        return "de la noche"
    if x < 9 * 60 + 30:
        return "de Londres" if x >= 3 * 60 else "de madrugada"
    if x < 10 * 60 + 30:
        return "de apertura"
    if x < 12 * 60:
        return "de media mañana"
    if x < 14 * 60:
        return "de mediodía"
    return "de la tarde"


def base(spec):
    ent = spec.get("entrada_larga", {})
    conds = ent.get("y", [ent])
    inds = []
    for c in conds:
        _indicadores(c, inds)
    idea = "Estrategia"
    for k, nom in IDEA:
        if k in inds:
            idea = nom
            break
    if idea == "Zona de ruido" and "pdc" in inds and "rth_open" in inds:
        idea = "Gap y zona de ruido"
    lados = {"largo": "compras", "corto": "ventas"}.get(spec.get("lados", "ambos"), "compras y ventas")
    ses = spec.get("sesion", {})
    a, b = ses.get("inicio", "09:30"), ses.get("ultima_entrada", ses.get("inicio", "09:30"))
    ma = (int(a[:2]) * 60 + int(a[3:5]) + int(b[:2]) * 60 + int(b[3:5])) // 2
    if int(b[:2]) * 60 + int(b[3:5]) < int(a[:2]) * 60 + int(a[3:5]):   # ventana que cruza medianoche
        ma = (ma + 720) % 1440
    hor = _horario(f"{ma // 60:02d}:{ma % 60:02d}")
    sym = spec.get("simbolo", "NQ")
    mercado = "" if sym == "NQ" else f" {sym}"
    return f"{idea}{mercado} {spec.get('tf', 'M5')} · {lados} {hor}", _salida(spec)


def _salida(spec):
    """Cómo cierra: lo que suele distinguir a las variantes de una misma idea."""
    p = []
    if spec.get("objetivo", {}).get("r"):
        p.append(f"objetivo " + f"{spec['objetivo']['r']:.1f}R".replace(".0R", "R").replace(".", ","))
    if spec.get("trailing"):
        p.append("stop móvil")
    sl = json.dumps(spec.get("salida_larga", ""))
    if '"vwap' in sl:
        p.append("salida en VWAP")
    elif '"p_max"' in sl or '"ext_up"' in sl:
        p.append("salida en el extremo")
    elif '"pdh"' in sl or '"pwh"' in sl or '"onh"' in sl:
        p.append("salida en nivel previo")
    elif sl not in ('""', "null"):
        p.append("salida por señal")
    if not p:
        p.append("al cierre")
    return " y ".join([", ".join(p[:-1]), p[-1]] if len(p) > 1 else p)


def _tabla(c):
    c.execute("CREATE TABLE IF NOT EXISTS titulos (nombre TEXT PRIMARY KEY, titulo TEXT UNIQUE)")


def titulo(c, nombre, spec):
    """Nombre para mostrar. Las estrategias con nombre puesto a mano lo conservan (con espacios y mayúscula)."""
    if not nombre.startswith("gen_") and not nombre.endswith("_afinada"):
        return nombre.replace("_", " ")[:1].upper() + nombre.replace("_", " ")[1:]
    _tabla(c)
    r = c.execute("SELECT titulo FROM titulos WHERE nombre=?", (nombre,)).fetchone()
    if r:
        return r[0]
    b0, sal = base(spec)
    usados = {x[0] for x in c.execute("SELECT titulo FROM titulos")}
    t = b0 if b0 not in usados else f"{b0}, {sal}"
    if t in usados:
        b = t
        for suf in ROMANOS[1:] + [f" {i}" for i in range(11, 1000)]:
            if b + suf not in usados:
                t = b + suf
                break
    c.execute("INSERT INTO titulos (nombre, titulo) VALUES (?, ?)", (nombre, t))
    c.commit()
    return t


def todos(c):
    """Asegura un nombre para cada estrategia del registro y de la biblioteca. Devuelve {id: nombre}."""
    out = {}
    filas = [(e["nombre"], e["spec"]) for e in reg.todas(c)]
    try:
        filas += [(r[0], r[1]) for r in c.execute("SELECT nombre, spec FROM biblioteca ORDER BY fecha")]
    except Exception:
        pass
    for n, sp in filas:
        if n not in out:
            out[n] = titulo(c, n, json.loads(sp))
    return out
