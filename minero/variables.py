"""Las variables que el ajuste general puede mover en CUALQUIER estrategia.

Agregar una variable nueva es declararla aquí con sus rangos y cómo se escribe en la estrategia; el buscador, las
vecinas (meseta), el castigo por complejidad, lo aprendido y los textos la toman solos:

    variable("mi_variable", "gestion", ejes={"r": [1, 2, 3]}, poner=lambda s, r: s.update(...), texto=lambda r: "...")

  * ejes: cada número que se mueve, con su lista ORDENADA de valores. Una vecina es mover un eje un paso.
  * poner(s, **valor): cambia la estrategia (una copia).
  * etapa: "gestion" (la entrada queda fija), "filtro" (cuándo no operar) o "propio" (los números de la entrada).
  * costo: cuánta complejidad agrega (0 si solo mueve un número que ya existía).
Los valores se guardan como {"variable": {"eje": valor}}: solo lo que cambia frente a la original.
"""
import copy
import itertools
from dataclasses import dataclass, field
from typing import Callable

from .afinar import FILTROS, NOMBRE_FILTRO, cond_filtro
from .strategy import espejo

ETAPAS = ("gestion", "filtro", "propio")


@dataclass
class Variable:
    nombre: str
    etapa: str
    ejes: dict
    poner: Callable
    texto: Callable
    aplica: Callable = lambda s: True
    costo: int = 1
    vale: Callable = lambda **v: True          # combinaciones de ejes que no tienen sentido
    grupo: str = ""                            # para lo aprendido: variables del mismo tipo
    _val: list = field(default=None, repr=False)

    def valores(self):
        if self._val is None:
            k = list(self.ejes)
            self._val = [dict(zip(k, x)) for x in itertools.product(*self.ejes.values()) if self.vale(**dict(zip(k, x)))]
        return self._val

    def vecinas(self, v, salto=1):
        """Los valores a 'salto' pasos en un solo eje (números; las opciones por nombre no tienen vecinas)."""
        out = []
        for e, lista in self.ejes.items():
            if v[e] not in lista or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in lista):
                continue
            i = lista.index(v[e])
            for j in (i - salto, i + salto):
                if 0 <= j < len(lista):
                    w = dict(v, **{e: lista[j]})
                    if self.vale(**w):
                        out.append(w)
        return out


VARIABLES: dict[str, Variable] = {}


def variable(nombre, etapa, ejes, poner, texto, **k):
    v = Variable(nombre, etapa, ejes, poner, texto, grupo=k.pop("grupo", nombre), **k)
    VARIABLES[nombre] = v
    return v


def _r(a, b, paso):
    return [round(a + i * paso, 4) for i in range(int(round((b - a) / paso)) + 1)]


def _g(s, clave, valor):
    s.setdefault("gestion", {})[clave] = valor


def n(x):
    return f"{x:g}".replace(".", ",")


# ================================================================ gestión: la entrada queda fija
def _stop_x(s, x):
    st = s["stop"]
    if "nivel" in st:
        st["x"] = x
    else:
        for k in ("atr", "pts", "pct"):
            if k in st:
                st[k] = round(st[k] * x, 4)


variable("stop", "gestion", {"x": _r(0.4, 1.0, 0.1) + _r(1.2, 3.0, 0.2)}, _stop_x,
         lambda x: f"stop a {n(x)} veces la distancia de antes", aplica=lambda s: bool(s.get("stop")), costo=0,
         vale=lambda x: x != 1.0)


def _objetivo(s, r):
    if r == 0:
        s.pop("objetivo", None)
    else:
        s["objetivo"] = {"r": r}


variable("objetivo", "gestion", {"r": [0.3, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0]}, _objetivo,
         lambda r: f"objetivo a {n(r)} {'vez' if r <= 1 else 'veces'} el riesgo" + (" (más chico que el stop)" if r < 1 else ""), costo=0)
variable("sin_objetivo", "gestion", {}, lambda s: _objetivo(s, 0), lambda: "sin objetivo fijo",
         aplica=lambda s: bool(s.get("objetivo")), costo=0, grupo="objetivo")
variable("seguir", "gestion", {"act": [0.5, 0.75, 1.0, 1.5, 2.0, 3.0], "dist": [0.5, 0.75, 1.0, 1.5, 2.0]},
         lambda s, act, dist: s.update(trailing={"act_r": act, "dist_r": dist}),
         lambda act, dist: f"desde {n(act)} veces el riesgo a favor, el stop sigue al precio a {n(dist)}")
variable("sin_seguir", "gestion", {}, lambda s: s.pop("trailing", None), lambda: "sin stop que sigue al precio",
         aplica=lambda s: bool(s.get("trailing")), costo=0, grupo="seguir")
variable("parcial", "gestion", {"r": [0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0], "frac": [0.3333, 0.5, 0.6667]},
         lambda s, r, frac: _g(s, "parcial", [{"r": r, "frac": frac}]),
         lambda r, frac: f"cierra {n(round(100 * frac))} % al ir {n(r)} veces el riesgo a favor")
variable("proteger", "gestion", {"r": [0.5, 0.75, 1.0, 1.5, 2.0, 3.0], "a": [-0.5, -0.25, 0.0, 0.1, 0.5]},
         lambda s, r, a: _g(s, "proteger", {"r": r, "a": a}),
         lambda r, a: f"al ir {n(r)} veces el riesgo a favor, el stop pasa a " + ("la entrada" if a == 0 else f"{n(a)} veces el riesgo de la entrada"),
         vale=lambda r, a: a < r)
variable("acercar", "gestion", {"barras": [2, 4, 8, 12], "r": [0.0, 0.25, 0.5, 1.0]},
         lambda s, barras, r: _g(s, "acercar", {"barras": barras, "r": r}),
         lambda barras, r: f"tras {barras} velas, el objetivo se acerca a {n(r)} veces el riesgo")
variable("sumar_contra", "gestion", {"en": [0.3, 0.4, 0.5, 0.6, 0.7], "peso": [0.5, 1.0]},
         lambda s, en, peso: _g(s, "sumar", {"modo": "contra", "en": [en], "pesos": [peso]}),
         lambda en, peso: f"suma {n(peso)} en contra al {n(100 * en)} % del camino al stop, con la misma pérdida total",
         aplica=lambda s: bool(s.get("stop")), grupo="sumar")
variable("sumar_contra2", "gestion", {"a": [0.2, 0.3, 0.4], "b": [0.5, 0.6, 0.75]},
         lambda s, a, b: _g(s, "sumar", {"modo": "contra", "en": [a, b], "pesos": [1.0, 1.0]}),
         lambda a, b: f"tres entradas iguales en contra (0, {n(100 * a)} y {n(100 * b)} % del camino al stop), con la misma pérdida total",
         aplica=lambda s: bool(s.get("stop")), grupo="sumar")
variable("sumar_favor", "gestion", {"en": [0.5, 0.75, 1.0, 1.5, 2.0], "peso": [0.5, 1.0], "stop": ["riesgo", "promedio", "sigue"]},
         lambda s, en, peso, stop: _g(s, "sumar", {"modo": "favor", "en": [en], "pesos": [peso], "stop": stop}),
         lambda en, peso, stop: f"suma {n(peso)} al ir {n(en)} veces el riesgo a favor; " + {
             "riesgo": "el stop sube para no perder más que al principio", "promedio": "el stop pasa al promedio",
             "sigue": "el stop sigue a la suma"}[stop],
         aplica=lambda s: bool(s.get("stop")), grupo="sumar")
variable("pausa", "gestion", {"n": [2, 3, 4, 5, 6], "ses": [0, 1, 2, 5]}, lambda s, n, ses: _g(s, "pausa", {"n": n, "ses": ses}),
         lambda n, ses: f"tras {n} pérdidas seguidas, " + ("no opera más ese día" if ses == 0 else f"descansa {ses} {'sesión' if ses == 1 else 'sesiones'}"))
variable("medio_tamano", "gestion", {"n": [2, 3, 4, 5, 6]}, lambda s, n: _g(s, "pausa", {"n": n, "tam": 0.5}),
         lambda n: f"tras {n} pérdidas seguidas, mitad de tamaño hasta volver a ganar", grupo="pausa")
variable("max_velas", "gestion", {"n": [2, 4, 6, 8, 12, 20, 30]}, lambda s, n: s.update(max_barras=n), lambda n: f"sale tras {n} velas")

_SALIDAS = {
    "vwap": ({"lt": [{"i": "close"}, {"i": "vwap"}]}, "sale al cerrar del otro lado del VWAP"),
    "ema9": ({"lt": [{"i": "close"}, {"i": "ema", "n": 9}]}, "sale al cerrar del otro lado de la media de 9"),
    "ema20": ({"lt": [{"i": "close"}, {"i": "ema", "n": 20}]}, "sale al cerrar del otro lado de la media de 20"),
    "ema50": ({"lt": [{"i": "close"}, {"i": "ema", "n": 50}]}, "sale al cerrar del otro lado de la media de 50"),
    "extremo": ({"gt": [{"i": "close"}, {"i": "ext_up", "look": 20}]}, "sale al llegar al extremo proyectado del día"),
}


def _salida(s, tipo):
    s.pop("salida_corta", None)
    if tipo == "ninguna":
        s.pop("salida_larga", None)
    else:
        s["salida_larga"] = copy.deepcopy(_SALIDAS[tipo][0])


variable("salida", "gestion", {"tipo": ["ninguna", *_SALIDAS]}, _salida,
         lambda tipo: "sin salida por regla" if tipo == "ninguna" else _SALIDAS[tipo][1])


# ================================================================ filtros y horario
def sumar_condicion(s, c, direccional=True):
    for lado, cond in (("entrada_larga", c), ("entrada_corta", espejo(c) if direccional else copy.deepcopy(c))):
        if lado == "entrada_corta" and lado not in s:
            if direccional:
                continue                                  # el corto sale solo como espejo del largo
            s["entrada_corta"] = espejo(s["_larga_original"]) if "_larga_original" in s else espejo(s["entrada_larga"])
        e = s[lado]
        s[lado] = {"y": [*(e["y"] if "y" in e else [e]), cond]}


def _filtro(tipo, direccional):
    def poner(s, **p):
        if "entrada_corta" not in s and not direccional:
            s["_larga_original"] = copy.deepcopy(s["entrada_larga"])
        sumar_condicion(s, cond_filtro(dict(tipo=tipo, **p)), direccional)
        s.pop("_larga_original", None)
    return poner


for _t, (_ejes, _dir) in FILTROS.items():
    if _t == "dia":
        continue
    variable(f"f_{_t}", "filtro", {k: list(v) for k, v in _ejes.items()}, _filtro(_t, _dir),
             (lambda t: lambda **p: f"filtro: {NOMBRE_FILTRO[t]}" + (f" ({', '.join(f'{k} {n(v) if isinstance(v, (int, float)) else v}' for k, v in p.items())})" if p else ""))(_t),
             vale=(lambda **p: p["a"] < p["b"]) if _t == "ema" else (lambda **p: True))


def _cond(cond, direccional=True):
    def poner(s, **p):
        if "entrada_corta" not in s and not direccional:
            s["_larga_original"] = copy.deepcopy(s["entrada_larga"])
        sumar_condicion(s, cond(**p), direccional)
        s.pop("_larga_original", None)
    return poner


DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes"]
variable("f_dia", "filtro", {"d": ["0", "1", "2", "3", "4"]}, _cond(lambda d: {"no": {"dia": [int(d)]}}, False),
         lambda d: f"sin operar los {DIAS[int(d)]}")
variable("f_ruido", "filtro", {"k": [0.3, 0.5, 0.7, 0.9, 1.1]}, _cond(lambda k: {"gt": [{"i": "close"}, {"i": "noise_up", "k": k, "look": 20}]}),
         lambda k: f"filtro: precio fuera de {n(k)} zonas de ruido")
variable("f_tendencia", "filtro", {"n": [100, 200, 400]}, _cond(lambda n: {"gt": [{"i": "close"}, {"i": "ema", "n": n}]}),
         lambda n: f"filtro: a favor de la media de {n}")
variable("f_apertura", "filtro", {}, _cond(lambda: {"gt": [{"i": "close"}, {"i": "rth_open"}]}), lambda: "filtro: a favor desde la apertura")
variable("f_cuerpo", "filtro", {"v": [0.2, 0.4, 0.6, 0.8]}, _cond(lambda v: {"gt": [{"i": "body"}, {"v": v}]}),
         lambda v: f"filtro: cuerpo de la vela a favor de {n(v)} ATR o más")
variable("lados", "filtro", {"l": ["largo", "corto"]}, lambda s, l: s.update(lados=l), lambda l: {"largo": "solo compras", "corto": "solo ventas"}[l],
         aplica=lambda s: s.get("lados", "ambos") == "ambos")


def _hm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def _min(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _rel(t):
    return (_min(t) - 1080) % 1440


def _horas(s, **k):
    ses = dict({"inicio": "09:30", "ultima_entrada": "15:30", "cierre": "15:58"}, **s.get("sesion", {}))
    for c, d in k.items():
        ses[c] = _hm((_min(ses[c]) + d) % 1440)
    if not _rel(ses["inicio"]) < _rel(ses["ultima_entrada"]) < _rel(ses["cierre"]):
        raise ValueError("horario sin sentido")
    s["sesion"] = ses


_ds = lambda d: f"{abs(d)} min {'más tarde' if d > 0 else 'antes'}"
variable("inicio", "filtro", {"d": [-30, -15, 15, 30, 60, 90, 120]}, lambda s, d: _horas(s, inicio=d), lambda d: f"empieza {_ds(d)}", costo=0)
variable("ultima", "filtro", {"d": [-120, -90, -60, -30, -15, 15, 30, 60, 90]}, lambda s, d: _horas(s, ultima_entrada=d),
         lambda d: f"última entrada {_ds(d)}", costo=0)
variable("cierre", "filtro", {"d": [-240, -180, -120, -90, -60, -30, -15]}, lambda s, d: _horas(s, cierre=d), lambda d: f"cierra {_ds(d)}", costo=0)
variable("max_ops", "filtro", {"n": [1, 2, 3, 5, 10]}, lambda s, n: s.update(max_ops_dia=n), lambda n: f"máximo {n} al día", costo=0)


# ================================================================ los números propios de la estrategia y su temporalidad
def _tf(s, tf):
    from .validate import a_tf
    v = a_tf(s, tf)
    nombre = s.get("nombre")
    s.clear(); s.update(v)
    if nombre:
        s["nombre"] = nombre


_TFS = {"M5": "5 min", "M15": "15 min", "M30": "30 min", "H1": "1 hora"}
variable("tf", "propio", {"tf": list(_TFS)}, _tf, lambda tf: f"velas de {_TFS[tf]}", costo=0)
PASOS = [0.6, 0.7, 0.8, 0.9, 1.1, 1.2, 1.3, 1.5]


def _es_propio(ruta):
    return ruta[0] in ("entrada_larga", "salida_larga", "orden") or "nivel" in ruta


def grupos_propios(base):
    """Los números de la entrada (y de sus niveles), juntando los que son el mismo: si la entrada, el stop y el
    objetivo usan el mismo bloque con k=0,75, se mueven a la vez."""
    from .validate import parametros
    g = {}
    for ruta, val in parametros(base):
        if _es_propio(ruta) and isinstance(val, (int, float)) and abs(val) > 1e-9 and not (ruta[-1] == "v" and val in (0.5,)):
            g.setdefault((ruta[-1], val), []).append(ruta)
    return g


def de_la_estrategia(base):
    """Variables generales que aplican a esta estrategia, más una por cada número propio."""
    from .validate import poner as escribir
    out = {k: v for k, v in VARIABLES.items() if v.aplica(base)}
    for i, ((clave, val), rutas) in enumerate(grupos_propios(base).items()):
        entero = isinstance(val, int)
        lista = []
        for f in PASOS:
            x = max(1, int(round(val * f))) if entero else round(val * f, 4)
            if x != val and x not in lista:
                lista.append(x)
        if not lista:
            continue

        def poner(s, v, rutas=rutas):
            for r in rutas:
                try:
                    escribir(s, r, v)
                except (KeyError, IndexError, TypeError):
                    pass                                 # la salida o el stop se cambiaron por otros
        out[f"p{i}_{clave}"] = Variable(f"p{i}_{clave}", "propio", {"v": sorted(lista)}, poner,
                                        lambda v, clave=clave, val=val: f"{clave} de la entrada: {n(v)} (antes {n(val)})", costo=0, grupo="propio")
    return out


ORDEN = {"propio": 0, "filtro": 1, "gestion": 2}


def construir(base, genes, V=None):
    """Aplica los cambios a una copia de la base: primero los números propios, después filtros, después gestión y
    al final la temporalidad (que reescala lo que cuenta velas)."""
    V = V or de_la_estrategia(base)
    s = copy.deepcopy(base)
    claves = sorted((k for k in genes if k != "tf"), key=lambda k: (ORDEN[V[k].etapa], k))
    for k in claves + (["tf"] if "tf" in genes else []):
        if k == "tf" and genes[k]["tf"] == s.get("tf"):
            continue
        V[k].poner(s, **genes[k])
    return s


def complejidad(genes, V):
    return sum(V[k].costo for k in genes)


def describir(genes, V):
    return [V[k].texto(**genes[k]) for k in sorted(genes, key=lambda k: (-ORDEN[V[k].etapa], k))]
