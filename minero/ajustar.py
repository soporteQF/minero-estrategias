"""Ajuste general: el mismo ajuste a fondo para CUALQUIER estrategia (no solo zona de ruido).

Etapas, para no cruzar todo con todo (las variables están en variables.py):
  1. gestión con la entrada fija: stop, objetivo (también más chico que el stop), parciales, proteger, seguir,
     acercar, sumar en contra o a favor, pausas, salidas;
  2. filtros y horario, sobre lo mejor de la 1;
  3. los números propios de la entrada y la temporalidad, sobre lo mejor de la 2.

Defensas contra la suerte:
  * La búsqueda solo ve 2017-2021. La elección mira 2022-2023. 2024 en adelante y el papel se miran una vez, al final,
    y no cambian la elección.
  * Meseta, no pico: cada finalista vale lo que valen sus vecinas (cada número movido un paso), no su mejor cifra.
  * La original compite con las mismas reglas y gana los empates.
  * El listón sube con las pruebas: la mejora se compara con la mejor mejora que saldría por azar con tantos
    intentos como se hicieron (igual que el Sharpe deflactado, pero sobre la DIFERENCIA con la original).
  * Cada regla que se agrega cuesta puntos; si dos quedan igual de bien, gana la de racha de pérdidas más corta.
"""
import copy
import json
import math
import random
import time
import numpy as np

from .config import ESTADO_DIR
from .generator import huella
from .metrics import racha_mala_rapida
from .rapido import operaciones, _base
from .variables import de_la_estrategia, construir, complejidad, describir

CARPETA = ESTADO_DIR / "ajustar"
IS = (20170101, 20211231)
OOS = (20220101, 20231231)
CIEGO = (20240101, 20991231)
COSTO_REGLA = 0.04          # castigo por cada regla que se agrega
PRESUPUESTO = {"gestion": 700, "filtro": 450, "propio": 350}


def sesgo_dias(sym):
    d = _base(sym)["dias"]
    return d[d >= IS[0]]


class Medidor:
    """Mide variantes de una estrategia y las recuerda: resultado diario y operaciones por periodo."""

    def __init__(self, base, perfil, hasta=OOS[1]):
        self.base = {k: v for k, v in base.items() if k not in ("descripcion",)}
        self.perfil = perfil; self.hasta = hasta
        self.V = de_la_estrategia(self.base)
        self.dias = sesgo_dias(base.get("simbolo", "NQ"))
        self.dias = self.dias[self.dias <= hasta]
        self.m = {"IS": (self.dias >= IS[0]) & (self.dias <= IS[1]), "OOS": (self.dias >= OOS[0]) & (self.dias <= OOS[1]),
                  "CIEGO": self.dias >= CIEGO[0]}
        self.vistos = {}
        self.iguales = {}        # estrategias distintas en el papel que dan las mismas operaciones

    def clave(self, g):
        return json.dumps(g, sort_keys=True)

    def medir(self, g):
        k = self.clave(g)
        if k in self.vistos:
            return self.vistos[k]
        try:
            s = construir(self.base, g, self.V)
            o = operaciones(s, self.perfil, hasta=self.hasta)
        except (ValueError, KeyError, ZeroDivisionError):
            self.vistos[k] = None
            return None
        i = np.searchsorted(self.dias, o["tday"])
        ok = (o["tday"] >= IS[0]) & (i < len(self.dias))
        d = np.bincount(i[ok], weights=o["pnl"][ok], minlength=len(self.dias)).astype(np.float32)
        r = dict(g=g, d=d, t=o["tday"][ok], p=o["pnl"][ok].astype(np.float32), c=complejidad(g, self.V))
        self.vistos[k] = r
        return r

    def sharpe(self, r, per):
        x = r["d"][self.m[per]]
        s = x.std()
        return float(x.mean() / s * np.sqrt(252)) if s > 0 else 0.0

    def ops(self, r, per):
        a, b = dict(IS=IS, OOS=OOS, CIEGO=CIEGO)[per]
        return r["p"][(r["t"] >= a) & (r["t"] <= b)]


def puntaje_is(M, r, ops_base):
    """Lo que guía la búsqueda (solo 2017-2021): Sharpe diario, castigado por los años flojos y por cada regla extra."""
    if r is None:
        return -9.0
    n = len(M.ops(r, "IS"))
    if n < max(100, 0.35 * ops_base):
        return -5.0
    x = r["d"][M.m["IS"]]; dd = M.dias[M.m["IS"]] // 10000
    s = M.sharpe(r, "IS")
    porano = np.array([x[dd == a].sum() for a in np.unique(dd)])
    esc = x.std() * np.sqrt(252)
    flojo = float(np.sort(porano)[:2].mean() / esc) if esc > 0 else 0.0       # los dos peores años, en la misma escala
    sc = 0.7 * s + 0.3 * flojo
    return sc * (1 - COSTO_REGLA * r["c"]) if sc > 0 else sc


# ---------------------------------------------------------------- búsqueda por etapas
def _mover(g, V, nombres, r, pesos, maximo):
    """Un hijo: agrega, cambia o quita UNA variable de la etapa."""
    g = copy.deepcopy(g)
    mias = [k for k in g if k in nombres]
    x = r.random()
    if mias and x < 0.15:
        g.pop(r.choice(mias)); return g
    if mias and (x < 0.5 or len(g) >= maximo):
        k = r.choice(mias)
        vec = V[k].vecinas(g[k], r.choice([1, 1, 2]))
        g[k] = copy.deepcopy(r.choice(vec) if vec and r.random() < 0.8 else r.choice(V[k].valores()))
        return g
    k = r.choices(nombres, weights=[pesos.get(V[n].grupo, 1.0) for n in nombres])[0]
    for otra in [o for o in g if V[o].grupo == V[k].grupo and V[k].grupo != "propio"]:   # objetivo y sin_objetivo no van juntos
        g.pop(otra)
    g[k] = copy.deepcopy(r.choice(V[k].valores()))
    return g


def buscar(M, presupuesto=None, semilla=1, pesos=None, log=lambda m: None):
    """Recorre las tres etapas mirando solo 2017-2021. Devuelve [(puntaje, medida)] de mejor a peor."""
    presupuesto = presupuesto or PRESUPUESTO; pesos = pesos or {}
    r = random.Random(semilla)
    base = M.medir({}); ops0 = len(M.ops(base, "IS"))
    P = {M.clave({}): (puntaje_is(M, base, ops0), {})}
    def probar(g):
        k = M.clave(g)
        if k not in P:
            P[k] = (puntaje_is(M, M.medir(g), ops0), g)
            return True
        return False
    mejores = lambda n: [g for _, g in sorted(P.values(), key=lambda v: -v[0])[:n]]
    for et, tope in presupuesto.items():
        nombres = [k for k, v in M.V.items() if v.etapa == et]
        n0 = len(P)
        # 1) cada valor de cada variable, solo, sobre la original (lo aprendido decide el orden, no lo que entra)
        solos = [{k: v} for k in nombres for v in M.V[k].valores()]
        r.shuffle(solos)
        solos.sort(key=lambda g: -pesos.get(M.V[next(iter(g))].grupo, 1.0))
        for g in solos[: int(tope * 0.45)]:
            probar(g)
        # 2) lo mismo, combinado de a un cambio sobre lo mejor que haya
        vacios = 0
        while len(P) - n0 < tope and vacios < 2000:
            padres = mejores(24)
            g = padres[min(int(r.expovariate(1 / 6.0)), len(padres) - 1)]
            vacios = 0 if probar(_mover(g, M.V, nombres, r, pesos, 6)) else vacios + 1
        log(f"  {et}: {len(P) - n0} variantes, mejor {max(v[0] for v in P.values()):.2f} (original {P[M.clave({})][0]:.2f})")
    return sorted(((sc, M.vistos[k]) for k, (sc, _) in P.items() if M.vistos[k] is not None), key=lambda v: -v[0])


def vecinas(g, V, maximo=14, semilla=0):
    """Cada número de la variante movido un paso, uno por vez."""
    out = []
    for k, v in g.items():
        for w in V[k].vecinas(v, 1):
            out.append({**g, k: w})
    if len(out) > maximo:
        out = random.Random(semilla).sample(out, maximo)
    return out


# ---------------------------------------------------------------- el listón que sube con las pruebas
def _z(p):
    from .metrics import _erfinv
    return math.sqrt(2) * float(_erfinv(2 * p - 1))


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def t_mejora(d, d0):
    """Cuántos errores estándar gana una variante a la original, día por día y a igual volatilidad."""
    s, s0 = d.std(axis=-1), d0.std()
    x = d / np.where(s > 0, s, 1)[..., None] - d0 / (s0 if s0 > 0 else 1)
    e = x.std(axis=-1)
    return np.where(e > 1e-9, x.mean(axis=-1) / np.where(e > 1e-9, e, 1) * math.sqrt(x.shape[-1]), 0.0)


def liston(ts, n):
    """La mejor mejora (en errores estándar) que saldría por azar con n intentos tan parecidos entre sí como los vistos.
    Sin ninguna mejora real cada intento se dispersa como mucho 1; las variantes que empeoran de verdad no suben el listón."""
    v = min(1.0, float(np.std(ts))) if len(ts) > 10 else 1.0
    n = max(n, 2)
    return v * ((1 - 0.5772156649) * _z(1 - 1.0 / n) + 0.5772156649 * _z(1 - 1.0 / (n * math.e)))


# ---------------------------------------------------------------- elección
FINALISTAS = 60


def meseta(M, r):
    """Lo que vale una variante: la mediana de ella y sus vecinas, en el peor de los dos periodos que se usan para elegir."""
    fam = [r] + [x for x in (M.medir(g) for g in vecinas(r["g"], M.V)) if x is not None]
    return min(float(np.median([M.sharpe(x, p) for x in fam])) for p in ("IS", "OOS"))


def podar(M, r):
    """Quita las reglas que no cambian ninguna operación (por ejemplo, un parcial más lejos que el objetivo)."""
    g = dict(r["g"])
    for k in list(g):
        x = M.medir({a: b for a, b in g.items() if a != k})
        if x is not None and len(x["p"]) == len(r["p"]) and np.allclose(x["p"], r["p"]):
            g.pop(k)
    return M.medir(g)


def elegir(M, R):
    """R: lo que devolvió buscar(). La original siempre compite. Devuelve la elegida, si supera el listón y los números
    con los que se decidió. No mira 2024 en adelante."""
    base = M.medir({})
    cand = [base] + [r for sc, r in R[:FINALISTAS] if sc > 0 and r["g"]]
    val = [meseta(M, r) * (1 - COSTO_REGLA * r["c"]) for r in cand]
    i = int(np.argmax(val))
    n = len(M.vistos)
    ts = t_mejora(np.array([r["d"] for sc, r in R if sc > -4])[:, M.m["IS"] | M.m["OOS"]], base["d"][M.m["IS"] | M.m["OOS"]])
    L = liston(ts, n)
    gana = podar(M, cand[i]) if i else base
    q = M.m["IS"] | M.m["OOS"]
    t = float(t_mejora(gana["d"][q], base["d"][q])) if gana["g"] else 0.0
    return dict(gana=gana, base=base, cambia=bool(gana["g"]), t=round(t, 2), liston=round(L, 2), pasa=bool(gana["g"]) and t > L, pruebas=n,
                meseta=round(val[i], 2), meseta_original=round(val[0], 2), finalistas=len(cand))


def tranquila(M, R, minimo=0.9, ops_max=1.3):
    """La que tiene la racha mala más corta sin dejar más del 10 % del rendimiento por riesgo de la original en ninguno
    de los dos periodos, sin operar mucho más y sin que esa racha cueste más dólares (a igual riesgo): alejar el stop acorta
    la racha pero agranda cada pérdida, y eso no vale. Es una elección de comodidad, no una mejora: por eso va aparte."""
    base = M.medir({})
    a, b = M.sharpe(base, "IS"), M.sharpe(base, "OOS"); n0 = len(base["p"])
    if min(a, b) <= 0:
        return None
    an = len(M.dias) / 252
    racha = lambda r: racha_mala_rapida(r["p"], len(r["p"]) / an)
    costo = lambda r, k: k * float(-r["p"][r["p"] < 0].mean()) / float(r["d"].std())
    k0 = racha(base); c0 = costo(base, k0); mejor = None
    for sc, r in R:
        if not r["g"] or len(r["p"]) > ops_max * n0 or len(r["p"]) < 0.7 * n0 or len(r["g"]) > 2:
            continue
        if M.sharpe(r, "IS") >= minimo * a and M.sharpe(r, "OOS") >= minimo * b:
            k = racha(r)
            if k <= k0 - 2 and costo(r, k) <= c0 and (mejor is None or k < mejor[0]):
                mejor = (k, r)
    return podar(M, mejor[1]) if mejor else None


# ---------------------------------------------------------------- sensibilidad: ¿meseta o pico?
def _poner_factor(s, que, f):
    s = copy.deepcopy(s)
    if que == "stop":
        st = s["stop"]
        k = next((k for k in ("pts", "atr", "pct") if k in st and "nivel" not in st), "x")
        st[k] = st.get(k, 1.0) * f
        return s, st[k], {"pts": "puntos", "atr": "ATR", "pct": "%", "x": "veces"}[k]
    if que == "objetivo":
        o = s["objetivo"]; k = "r" if "r" in o else "atr" if "atr" in o else "pts" if "pts" in o else "pct"
        o[k] = o[k] * f
        return s, o[k], {"r": "veces el riesgo", "atr": "ATR", "pts": "puntos", "pct": "%"}[k]
    raise ValueError(que)


def _forma(ys, centro):
    """meseta: moverlo poco casi no cambia nada. pico: solo ese número funciona."""
    y0 = ys[centro]
    cerca = [y for i, y in enumerate(ys) if i != centro and abs(i - centro) <= max(2, len(ys) // 3)]
    if y0 <= 0 or not cerca:
        return "fragil"
    med = float(np.median(cerca)); piso = float(np.percentile(cerca, 10))
    if med < 0.7 * y0:
        return "pico"
    return "meseta" if piso >= 0.7 * y0 else "irregular"


def sensibilidad(spec, perfil):
    """Mueve stop y objetivo en pasos finos (2 %) y los números de la entrada (5 %). Solo 2017-2023."""
    M = Medidor(spec, perfil); q = M.m["IS"] | M.m["OOS"]; out = []

    def sh(s):
        try:
            o = operaciones(s, perfil, hasta=OOS[1])
        except (ValueError, KeyError):
            return None
        d = np.bincount(np.searchsorted(M.dias, o["tday"][o["tday"] >= IS[0]]), weights=o["pnl"][o["tday"] >= IS[0]], minlength=len(M.dias))[q]
        return round(float(d.mean() / d.std() * np.sqrt(252)), 3) if d.std() > 0 else 0.0
    if spec.get("stop"):
        partes = ["stop"]
        if spec.get("objetivo") and "nivel" not in spec["objetivo"]:
            partes.append("objetivo")
        fs = [round(0.7 + 0.02 * i, 2) for i in range(31)]
        for que in partes:
            xs, ys = [], []
            for f in fs:
                s, x, un = _poner_factor(M.base, que, f)
                y = sh(s)
                if y is not None:
                    xs.append(round(x, 3)); ys.append(y)
            c = int(np.argmin([abs(f - 1) for f in fs[: len(xs)]]))
            out.append(dict(que="Stop" if que == "stop" else "Objetivo", unidad=un, x=xs, y=ys, centro=c, forma=_forma(ys, c)))
    from .variables import grupos_propios
    from .validate import poner as escribir
    for (clave, val), rutas in list(grupos_propios(M.base).items())[:6]:
        ent = isinstance(val, int); xs, ys = [], []
        for f in [round(0.7 + 0.05 * i, 2) for i in range(13)]:
            x = max(1, int(round(val * f))) if ent else round(val * f, 4)
            if x in xs:
                continue
            s = copy.deepcopy(M.base)
            for r in rutas:
                escribir(s, r, x)
            y = sh(s)
            if y is not None:
                xs.append(x); ys.append(y)
        if len(xs) >= 4 and val in xs:
            c = xs.index(val)
            out.append(dict(que=f"Entrada: {NOMBRE_NUM.get(clave, clave)}", unidad="", x=xs, y=ys, centro=c, forma=_forma(ys, c)))
    return out


NOMBRE_NUM = {"k": "ancho de la banda", "look": "días que mira", "atr": "margen en ATR", "n": "velas", "v": "umbral", "min": "minutos del rango",
              "thr": "inclinación mínima", "validez": "velas que espera la orden"}


# ---------------------------------------------------------------- antes y después
def ficha(spec, perfil, dias, periodos=(("2017-21", *IS), ("2022-23", *OOS), ("2024+", *CIEGO))):
    """Los números que se muestran de una versión, por periodo."""
    from .metrics import rachas
    o = operaciones(spec, perfil); out = {}
    for nom, a, b in periodos:
        q = (o["tday"] >= a) & (o["tday"] <= b); d = dias[(dias >= a) & (dias <= b)]
        p = o["pnl"][q]
        if len(p) < 5 or len(d) < 30:
            out[nom] = None
            continue
        an = len(d) / 252
        x = np.bincount(np.searchsorted(d, o["tday"][q]), weights=p, minlength=len(d)); eq = x.cumsum()
        dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min()); per = -p[p < 0].sum()
        out[nom] = dict(ops=int(len(p)), ops_anio=round(len(p) / an), neto_anual=round(float(p.sum() / an)), dd=round(dd),
                        pf=round(float(p[p > 0].sum() / per), 2) if per > 0 else None, acierto=round(100 * float((p > 0).mean()), 1),
                        sharpe=round(float(x.mean() / x.std() * np.sqrt(252)), 2) if x.std() > 0 else 0.0, racha=rachas(p, len(p) / an))
    return out


def ajustar(spec, perfil, semilla=None, pesos=None, presupuesto=None, log=lambda m: None, examen=True, perfil_nombre="dinero_real",
            pruebas_previas=0):
    """El ajuste completo de una estrategia. Devuelve lo que se guarda y se muestra; no cambia ninguna estrategia."""
    t0 = time.time()
    base = {k: v for k, v in spec.items() if k != "descripcion"}
    M = Medidor(base, perfil)
    if len(M.ops(M.medir({}), "IS")) < 60:
        return dict(estado="pocas_operaciones", nombre=spec.get("nombre"), segundos=round(time.time() - t0))
    R = buscar(M, presupuesto, semilla if semilla is not None else int(huella(base), 16) % 10 ** 6, pesos, log)
    solos = [(M.V[next(iter(r["g"]))].grupo, r["g"], M.sharpe(r, "IS") - M.sharpe(M.medir({}), "IS")) for sc, r in R if len(r["g"]) == 1]
    e = elegir(M, R); c = tranquila(M, R)
    # recién aquí se mira 2024 en adelante, y no cambia la elección
    dias = sesgo_dias(base.get("simbolo", "NQ"))
    ver = lambda s: ficha(s, perfil, dias)
    from . import gestion
    def version(r):
        s = construir(M.base, r["g"], M.V)
        return dict(cambios=describir(r["g"], M.V), genes=r["g"], spec=s, huella=huella(s), ficha=ver(s), lote=gestion.lote(s))
    out = dict(estado="listo", nombre=spec.get("nombre"), huella=huella(base), original=ver(M.base), decision={k: v for k, v in e.items() if k not in ("gana", "base")},
               elegida=version(e["gana"]) if e["cambia"] else None, tranquila=version(c) if c is not None else None,
               sensibilidad=sensibilidad(M.base, perfil), solos=[[a, b, round(d, 3)] for a, b, d in solos], calculado=time.strftime("%Y-%m-%d %H:%M", time.gmtime()))
    if e["cambia"] and e["pasa"] and examen:
        from .validate import validar
        s = dict(out["elegida"]["spec"], nombre=f"{spec.get('nombre', 'estrategia')}_v2")
        V, _ = validar(s, perfil_nombre, n_pruebas=pruebas_previas + e["pruebas"])
        out["elegida"]["examen"] = dict(robusta=V["robusta"], ciego_ok=V["ciego_ok"], aprobada=V["aprobada"], pruebas=V["pruebas"])
    out["evaluacion"] = evaluacion(base)
    d = out["decision"]
    if not e["cambia"]:
        out["veredicto"] = "original"
    elif not e["pasa"]:
        out["veredicto"] = "suerte"
    else:
        out["veredicto"] = "mejora" if out["elegida"].get("examen", {}).get("aprobada", not examen) else "no_aprueba"
    out["segundos"] = round(time.time() - t0)
    return out


# ---------------------------------------------------------------- para evaluaciones: la misma regla para todas
MITAD = {"parcial": {"r": 1.5, "frac": 0.5}}       # cerrar la mitad al llegar a 1.5 veces el riesgo
FIRMAS = ["alpha_standard_50k", "apex_eod_50k", "lucid_flex_50k", "nys_thunder_50k", "topstep_combine_50k", "tradeify_select_flex_50k"]


def evaluacion(spec, K=500):
    """Cuántas evaluaciones de 50K pasa la original y cuántas la misma cerrando la mitad a 1.5R, comparadas al MISMO
    número de sesiones (con más tamaño siempre se va más rápido y se falla más: comparar sin eso engaña). La regla es fija,
    igual para todas las estrategias: no se elige por estrategia, así que no hay nada que sobreajustar."""
    if spec.get("simbolo", "NQ") not in ("NQ", "ES", "YM") or spec.get("gestion"):
        return None
    from .prop import reglas as RG
    from .prop.adaptar import historial_de, ENTRENO, CIEGO, _ses
    from .prop.simulador import simular as sim, caminos
    R = [{**RG.cargar(i), "fondeada": None} for i in FIRMAS]
    h0, h1 = historial_de(spec), historial_de(construir(spec, MITAD, de_la_estrategia(spec)))

    def curva(h, micros, per):
        pool = h.indices(*per); o = []
        if len(pool) < 100:
            return o
        for m in micros:
            x = []
            for r in R:
                q = sim(h, r, dict(micros=m, stop_dia=0, meta_dia=0), None, caminos(pool, K, _ses(r), seed=3))
                x.append((q["pasa_pct"], q["ses_pasar_med"] if q["pasa_pct"] > 0 else np.nan))
            ses = [b for _, b in x if b == b]
            if ses:
                o.append(dict(micros=int(m), pasa=round(float(np.mean([a for a, _ in x])), 1), sesiones=round(float(np.mean(ses)), 1)))
        return o
    out = {}
    for nombre, per in (("2017-23", ENTRENO), ("2024+", CIEGO)):
        a = curva(h0, (1, 2, 3, 4, 6, 8, 12), per); b = curva(h1, (2, 4, 6, 8), per)
        xs = sorted((q["sesiones"], q["pasa"]) for q in a)
        for q in b:                                  # lo que pasaría la original a esa misma velocidad
            if xs and xs[0][0] <= q["sesiones"] <= xs[-1][0]:
                q["original"] = round(float(np.interp(q["sesiones"], [x[0] for x in xs], [x[1] for x in xs])), 1)
        d = [q["pasa"] - q["original"] for q in b if "original" in q]
        out[nombre] = dict(original=a, mitad=b, mejora=round(float(np.mean(d)), 1) if d else None)
    m = [out[k]["mejora"] for k in out]
    out["firmas"] = len(R)
    out["sirve"] = bool(all(x is not None and x >= 2 for x in m))       # tiene que ayudar en los dos periodos
    return out


# ---------------------------------------------------------------- lo aprendido entre estrategias
def familia(spec):
    """Estrategias parecidas: mismo tipo de mercado, misma temporalidad corta o larga y el bloque principal de la entrada."""
    from .config import clase_de
    from .aprendizaje import _tipo
    e = spec.get("entrada_larga", {}); inds = set()
    for c in e.get("y", [e]):
        inds |= _tipo(c)[1]
    principal = next((i for i in ("noise_up", "vwap", "vwap_eth", "onh", "pdh", "or_high") if i in inds), "otro")
    return f"{clase_de(spec.get('simbolo', 'NQ'))}/{'corta' if spec.get('tf', 'M5') in ('M5', 'M15') else 'larga'}/{principal}"


def aprender(resultados):
    """Junta el efecto de cada cambio suelto en todas las estrategias ya ajustadas, SOLO con 2017-2021 (la parte que guía la
    búsqueda; nunca 2022 en adelante ni el papel). Por grupo de variables y por familia: efecto medio y en cuántas ayudó."""
    G = {}
    for r in resultados:
        if r.get("estado") != "listo":
            continue
        fam = r.get("familia", "")
        por = {}
        for g, _, d in r["solos"]:
            por.setdefault(g, []).append(d)
        for g, ds in por.items():
            b = max(ds)
            for f in ("todas", fam):
                G.setdefault(f, {}).setdefault(g, []).append((float(np.median(ds)), b))
    return {f: {g: dict(n=len(v), tipico=round(float(np.mean([a for a, _ in v])), 3), mejor=round(float(np.mean([b for _, b in v])), 3),
                        ayuda=round(float(np.mean([b > 0.02 for _, b in v])), 2)) for g, v in x.items()} for f, x in G.items()}


EXPLORAR = 0.25      # peso mínimo: nada queda descartado para siempre


def pesos_de(aprendido, spec):
    """Con qué frecuencia probar cada grupo de variables en esta estrategia: manda su familia cuando ya hay 5 parecidas."""
    todas, mias = (aprendido or {}).get("todas", {}), (aprendido or {}).get(familia(spec), {})
    out = {}
    for g in set(todas) | set(mias):
        x = mias[g] if mias.get(g, {}).get("n", 0) >= 5 else todas.get(g)
        if x and x["n"] >= 5:
            out[g] = float(np.clip(math.exp(6 * x["mejor"] + 1.5 * x["tipico"]), EXPLORAR, 3.0))
    return out


# ---------------------------------------------------------------- paso de cada corrida
VERSION = 1           # subirla vuelve a ajustar todo (por ejemplo, al declarar variables nuevas)


def ruta(h):
    return CARPETA / f"{h}.json"


def cargar(h):
    try:
        return json.loads(ruta(h).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _uno(a):
    spec, perfil_nombre, pesos, previas = a
    from . import profiles
    try:
        r = ajustar(spec, profiles.cargar(perfil_nombre), pesos=pesos, perfil_nombre=perfil_nombre, pruebas_previas=previas)
    except Exception as ex:  # una estrategia rota no detiene a las demás
        r = dict(estado="error", nombre=spec.get("nombre"), error=f"{type(ex).__name__}: {ex}")
    r.update(version=VERSION, familia=familia(spec), huella=huella({k: v for k, v in spec.items() if k != "descripcion"}))
    return r


def paso_ajustar(c, conf, log=print, procesos=None, maximo=None):
    """Ajusta unas cuantas estrategias por corrida: primero las de papel, después la biblioteca. Guarda el resultado en
    estado/ajustar/. NO cambia nada de lo que ya corre: una versión que pasa todo entra a la biblioteca como estrategia
    nueva ('_v2'), y si llega al papel empieza su cuenta de cero."""
    from multiprocessing import Pool
    from . import registro as reg, archivos, biblioteca
    a = conf.get("ajustar", {})
    if not a.get("activo"):
        return None
    CARPETA.mkdir(parents=True, exist_ok=True)
    cola = {}
    for e in reg.activas(c):
        s = json.loads(e["spec"]); cola[huella({k: v for k, v in s.items() if k != "descripcion"})] = s
    biblioteca.conectar(c)
    for h, sp in c.execute("SELECT huella, spec FROM biblioteca ORDER BY fecha DESC"):
        s = json.loads(sp); cola.setdefault(huella({k: v for k, v in s.items() if k != "descripcion"}), s)
    from .config import STORE_DIR
    hechos = {h: cargar(h) for h in cola}
    pend = [s for h, s in cola.items() if not s.get("gestion") and (hechos[h] or {}).get("version") != VERSION and (STORE_DIR / f"{s.get('simbolo', 'NQ')}_M1.parquet").exists()
            and not s.get("nombre", "").endswith("_v2")]
    lote = pend[: maximo or a.get("por_corrida", 12)]
    todos = [json.loads(p.read_text(encoding="utf-8")) for p in CARPETA.glob("*.json") if p.name != "aprendido.json"]
    ap = aprender(todos)
    previas = reg.pruebas_acumuladas(c); t0 = time.time(); res = []
    if lote:
        with Pool(procesos or conf["busqueda"]["procesos"], maxtasksperchild=4) as pool:
            for r in pool.imap_unordered(_uno, [(s, conf["perfil"], pesos_de(ap, s), previas) for s in lote]):
                archivos.texto(ruta(r["huella"]), json.dumps(r, ensure_ascii=False, default=float))
                res.append(r)
                d = r.get("decision") or {}
                log(f"  ajuste {r.get('nombre')}: {r.get('veredicto') or r.get('estado')}"
                    + (f" (mejora {d.get('t')} contra listón {d.get('liston')}, {d.get('pruebas')} pruebas, {r.get('segundos')} s)" if d else f" {r.get('error', '')}"))
        # todos los intentos cuentan para el Sharpe deflactado de lo que venga
        reg.sumar_pruebas(c, sum((r.get("decision") or {}).get("pruebas", 0) for r in res), len([r for r in res if r.get("decision")]))
        for r in res:
            if r.get("veredicto") == "mejora":
                s = dict(r["elegida"]["spec"], nombre=f"{r['nombre']}_v2")
                if biblioteca.agregar(c, s, None, origen=f"ajuste de {r['nombre']}"):
                    log(f"  {s['nombre']} pasó el listón y el examen: entra a la biblioteca como versión nueva")
        archivos.texto(CARPETA / "aprendido.json", json.dumps(aprender(todos + res), ensure_ascii=False, indent=1))
    log(f"ajuste: {len(res)} estrategias en {time.time() - t0:.0f} s; quedan {len(pend) - len(res)}")
    return dict(hechas=len(res), quedan=len(pend) - len(res), mejoras=[r["nombre"] for r in res if r.get("veredicto") == "mejora"])


if __name__ == "__main__":
    # python -m minero.ajustar strategies/mi_estrategia.json     (en tu PC o en la nube; solo informa)
    import sys
    from . import profiles
    s = json.loads(open(sys.argv[1], encoding="utf-8").read())
    r = ajustar(s, profiles.cargar("dinero_real"), log=print)
    print(json.dumps({k: v for k, v in r.items() if k not in ("solos", "sensibilidad")}, indent=1, ensure_ascii=False, default=float))
