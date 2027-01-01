"""Formato de estrategia (JSON) y su traducción a señales.

Una estrategia es un diccionario como este:

{
  "nombre": "ruptura_rango_apertura",
  "simbolo": "NQ", "tf": "M5",
  "sesion": {"inicio": "09:30", "ultima_entrada": "11:00", "cierre": "15:55"},
  "lados": "ambos",                       # "largo", "corto" o "ambos" (el corto es el espejo del largo)
  "entrada_larga": {"y": [ {"gt": [{"i": "close"}, {"i": "or_high", "min": 15}]},
                           {"gt": [{"i": "close"}, {"i": "vwap"}]} ]},
  "orden": {"tipo": "mercado"},           # o {"tipo": "stop", "nivel": {...}, "atr": 0.1, "validez": 3}
  "salida_larga": {"lt": [{"i": "close"}, {"i": "vwap"}]},      # opcional
  "stop": {"atr": 1.5}, "objetivo": {"r": 2.0},                   # atr | pct | pts (a precio de hoy) | r | nivel
  "trailing": {"act_atr": 1.0, "dist_atr": 0.8},                 # opcional; o en veces el riesgo: {"act_r": 1, "dist_r": 1}
  "gestion": {...},                                              # opcional: parciales, proteger, sumar, pausa (ver gestion.py)
  "max_barras": 0, "max_ops_dia": 1
}

Condiciones: gt, lt, xa (cruza hacia arriba), xb (cruza hacia abajo), y, o, no, hora ["10:00","12:00"], dia [0..4].
Una comparación puede llevar "atr": k  ->  A > B + k*ATR(14)  (o A < B - k*ATR para lt).
Expresiones: {"i": nombre, parámetros...} o {"v": número} (constante).
"""
import copy
import json
from collections import OrderedDict
import numpy as np
from .config import SPECS
from .indicators import Indicadores
from .data.store import barras, barras_df, m1_arrays, m1, al_limpiar
from .engine import correr, correr_gestion
from . import gestion

ESPEJO = {"or_high": "or_low", "or_low": "or_high", "donch_hi": "donch_lo", "donch_lo": "donch_hi",
          "bb_up": "bb_dn", "bb_dn": "bb_up", "pdh": "pdl", "pdl": "pdh", "onh": "onl", "onl": "onh",
          "noise_up": "noise_dn", "noise_dn": "noise_up", "high": "low", "low": "high",
          "ext_up": "ext_dn", "ext_dn": "ext_up", "p_max": "p_min", "p_min": "p_max",
          "rev_up": "rev_dn", "rev_dn": "rev_up", "vwb_up": "vwb_dn", "vwb_dn": "vwb_up", "pwh": "pwl", "pwl": "pwh", "dia_h": "dia_l", "dia_l": "dia_h",
          "previa_h": "previa_l", "previa_l": "previa_h"}
OSC_100 = {"rsi", "stoch"}       # osciladores 0-100: el espejo de 70 es 30
OSC_0 = {"roc", "body", "dual", "delta", "vww", "emv", "cisd", "orv", "previa", "aper", "vgr", "rel", "rel_ap", "div", "dif"}          # centrados en 0: el espejo de x es -x
# probabilidades y porcentajes: el espejo cambia el indicador (máximo <-> mínimo) pero no la comparación
SIN_SENTIDO = {"rango_pct", "p_max", "p_min", "rev_up", "rev_dn", "range_atr", "vrel"}


def hm(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def _es_osc(e):
    return isinstance(e, dict) and e.get("i") in (OSC_100 | OSC_0)


def espejo(c):
    """Convierte la regla larga en la corta."""
    c = copy.deepcopy(c)
    if isinstance(c, list):
        return [espejo(x) for x in c]
    if not isinstance(c, dict):
        return c
    if "i" in c:
        if c["i"] == "dif":      # regla libre: (a - b) / ATR; el corto usa el espejo de cada lado
            c["a"] = espejo(c["a"]); c["b"] = espejo(c["b"])
            return c
        if c["i"] in ESPEJO:
            c["i"] = ESPEJO[c["i"]]
        if isinstance(c.get("nivel"), str) and c["nivel"] in ESPEJO:   # rev_up sobre pdh -> rev_dn sobre pdl
            c["nivel"] = ESPEJO[c["nivel"]]
        return c
    for op in ("gt", "lt", "xa", "xb"):
        if op in c and isinstance(c[op][0], dict) and c[op][0].get("i") in SIN_SENTIDO and "v" in c[op][1]:
            c[op] = [espejo(c[op][0]), c[op][1]]
            return c
    for op_a, op_b in (("gt", "lt"), ("xa", "xb")):
        for a, b in ((op_a, op_b), (op_b, op_a)):
            if a in c:
                A, B = c.pop(a)
                osc = A if _es_osc(A) else (B if _es_osc(B) else None)
                if osc is not None:
                    A, B = _espejo_osc(A, osc), _espejo_osc(B, osc)
                c[b] = [espejo(A), espejo(B)]
                return c
    for k in ("y", "o"):
        if k in c:
            c[k] = [espejo(x) for x in c[k]]
    if "no" in c:
        c["no"] = espejo(c["no"])
    if "nivel" in c:
        c["nivel"] = espejo(c["nivel"])
    return c


def _espejo_osc(e, osc):
    if isinstance(e, dict) and "v" in e:
        return {"v": 100 - e["v"]} if osc["i"] in OSC_100 else {"v": -e["v"]}
    return e


# Caché de indicadores: una entrada por (mercado, temporalidad), con las barras de las que salió. Antes la
# clave llevaba id(b): al expulsar barras de la caché los indicadores viejos seguían vivos y un id reciclado
# podía devolver indicadores de otras barras.
_CACHE_IND = {}


@al_limpiar
def _limpiar_indicadores():
    _CACHE_IND.clear()
    _MEMO_BT.clear()


class Evaluador:
    def __init__(self, b, cache=True):
        self.b = b
        clave = (b.sym, b.tf)
        guardado = _CACHE_IND.get(clave) if cache else None
        if guardado is not None and guardado[0] is b:
            self.ind = guardado[1]
        else:
            self.ind = Indicadores(b)
            if cache:
                _CACHE_IND[clave] = (b, self.ind)
        self.atr = self.ind.get("atr", n=14)

    def expr(self, e):
        if "v" in e:
            return np.full(len(self.b), float(e["v"]))
        if e.get("i") == "dif":    # regla libre: distancia entre dos series, en ATR(14)
            with np.errstate(invalid="ignore", divide="ignore"):
                return (self.expr(e["a"]) - self.expr(e["b"])) / self.atr
        p = {k: v for k, v in e.items() if k != "i"}
        return self.ind.get(e["i"], **p)

    def cond(self, c):
        b = self.b
        if "y" in c:
            out = np.ones(len(b), bool)
            for x in c["y"]:
                out &= self.cond(x)
            return out
        if "o" in c:
            out = np.zeros(len(b), bool)
            for x in c["o"]:
                out |= self.cond(x)
            return out
        if "no" in c:
            return ~self.cond(c["no"])
        if "hora" in c:
            a, z = hm(c["hora"][0]), hm(c["hora"][1])
            return (b.mod >= a) & (b.mod < z)
        if "dia" in c:
            return np.isin(b.dow, c["dia"])
        if "cal" in c:      # días especiales (calendario.py): {"cal": {"tipo": "opex", "si": 1}}; si 0 = todos menos esos
            from .calendario import marca_por_barra
            m = marca_por_barra(b.tday, c["cal"]["tipo"])
            return m if c["cal"].get("si", 1) else ~m
        if "reg" in c:      # régimen de opciones del día (regimen.py): {"reg": {"var": "gex_pct", "min": 0, "max": 0.33}}
            from .regimen import valores_por_barra
            q = c["reg"]
            v = valores_por_barra(b.tday, q["var"])
            with np.errstate(invalid="ignore"):
                return np.isfinite(v) & (v >= q.get("min", -np.inf)) & (v <= q.get("max", np.inf))
        off = c.get("atr", 0.0) * self.atr
        off = np.nan_to_num(off, nan=0.0)
        for op in ("gt", "lt", "xa", "xb"):
            if op in c:
                A = self.expr(c[op][0]); B = self.expr(c[op][1])
                Bu = B + off if op in ("gt", "xa") else B - off
                with np.errstate(invalid="ignore"):
                    if op in ("gt", "xa"):
                        r = A > Bu
                    else:
                        r = A < Bu
                    if op in ("xa", "xb"):
                        prev = np.r_[False, r[:-1]]
                        r = r & ~prev
                return r & ~np.isnan(A) & ~np.isnan(B)
        raise ValueError(f"condición desconocida: {c}")

    def cond_memo(self, c):
        """cond() con memoria: el ajuste prueba miles de salidas con la misma entrada. Devuelve una copia."""
        memo = self.ind.__dict__.setdefault("_memo_cond", OrderedDict())
        k = json.dumps(c, sort_keys=True)
        if '"reg"' in k:      # el régimen de opciones viene de otro archivo, que puede cambiar en la misma corrida
            return self.cond(c)
        if k in memo:
            memo.move_to_end(k)
        else:
            memo[k] = np.packbits(self.cond(c))
            if len(memo) > 400:
                memo.popitem(last=False)
        return np.unpackbits(memo[k], count=len(self.b)).astype(bool)

    def dist(self, d, precio, stop_d=None):
        """Distancia en precio para stop u objetivo."""
        if d is None:
            return np.full(len(self.b), np.nan)
        if "atr" in d:
            return d["atr"] * self.atr
        if "pct" in d:
            return d["pct"] / 100 * precio
        if "pts" in d:   # puntos al precio de hoy, escalados al nivel de cada fecha
            return d["pts"] * precio / self.precio_ref
        if "r" in d:
            return d["r"] * stop_d
        raise ValueError(d)


def _dist_nivel(ev, d, precio, sig, es_stop):
    """Distancia hasta un nivel de precio: {"nivel": expresión del largo, "atr": margen opcional en ATR}.
    El corto usa el espejo del nivel. El margen aleja el stop y acerca el objetivo."""
    m = d.get("atr", 0.0) * np.nan_to_num(ev.atr, nan=0.0)
    lv_l = ev.expr(d["nivel"]); lv_s = ev.expr(espejo(d["nivel"]))
    if es_stop:
        dl = precio - (lv_l - m); ds = (lv_s + m) - precio
    else:
        dl = (lv_l - m) - precio; ds = precio - (lv_s + m)
    if "x" in d:       # la misma referencia, a x veces su distancia
        dl, ds = dl * d["x"], ds * d["x"]
    with np.errstate(invalid="ignore"):
        return np.where(sig > 0, dl, np.where(sig < 0, ds, np.nan))


def senales_tf(s, b, ev):
    """Señales, niveles, stop, objetivo y trailing de la estrategia, una fila por vela de su temporalidad."""
    lados = s.get("lados", "ambos")
    larga = ev.cond_memo(s["entrada_larga"])
    corta = ev.cond_memo(s["entrada_corta"]) if "entrada_corta" in s else ev.cond_memo(espejo(s["entrada_larga"]))
    if lados == "largo":
        corta[:] = False
    if lados == "corto":
        larga[:] = False
    sig_tf = larga.astype(np.int8) - corta.astype(np.int8)
    sig_tf[larga & corta] = 0
    # con una orden límite el riesgo se mide desde el precio de la orden, no desde el cierre
    ref = b.c
    orden = s.get("orden", {"tipo": "mercado"})
    if orden["tipo"] == "limite":
        m = orden.get("atr", 0.0) * ev.atr
        ref = np.where(sig_tf > 0, ev.expr(orden["nivel"]) - m, np.where(sig_tf < 0, ev.expr(espejo(orden["nivel"])) + m, b.c))
    sd_tf = _dist_nivel(ev, s["stop"], ref, sig_tf, True) if "nivel" in (s.get("stop") or {}) \
        else ev.dist(s.get("stop"), b.c)
    if "nivel" in (s.get("objetivo") or {}):
        # objetivo en un nivel: si ya quedó atrás, o queda a menos de r_min veces el riesgo, no hay operación
        td_tf = _dist_nivel(ev, s["objetivo"], ref, sig_tf, False)
        with np.errstate(invalid="ignore"):
            sig_tf[(sig_tf != 0) & ~((td_tf > 0) & (td_tf >= s["objetivo"].get("r_min", 0.0) * sd_tf))] = 0
    else:
        td_tf = ev.dist(s.get("objetivo"), b.c, sd_tf)
    tr = s.get("trailing")
    if tr and "act_r" in tr:       # en veces el riesgo de esa operación
        ta_tf = tr["act_r"] * sd_tf; tdist_tf = tr["dist_r"] * sd_tf
    else:
        ta_tf = tr["act_atr"] * ev.atr if tr else np.full(len(b), np.nan)
        tdist_tf = tr["dist_atr"] * ev.atr if tr else np.full(len(b), np.nan)
    etype = {"mercado": 0, "stop": 1, "limite": 2}[orden["tipo"]]
    if etype:
        lv_l = ev.expr(orden["nivel"]) + orden.get("atr", 0.0) * ev.atr
        lv_s = ev.expr(espejo(orden["nivel"])) - orden.get("atr", 0.0) * ev.atr
        if etype == 2:
            lv_l, lv_s = ev.expr(orden["nivel"]) - orden.get("atr", 0.0) * ev.atr, ev.expr(espejo(orden["nivel"])) + orden.get("atr", 0.0) * ev.atr
        lvl_tf = np.where(sig_tf > 0, lv_l, np.where(sig_tf < 0, lv_s, np.nan))
    else:
        lvl_tf = np.full(len(b), np.nan)
    xs_tf = np.zeros(len(b), np.int8)
    if "salida_larga" in s:
        xl = ev.cond_memo(s["salida_larga"])
        xc = ev.cond_memo(s["salida_corta"]) if "salida_corta" in s else ev.cond_memo(espejo(s["salida_larga"]))
        xs_tf = np.where(xl & xc, 2, np.where(xl, 1, np.where(xc, -1, 0))).astype(np.int8)
    # validez: no operar sin stop definido
    malo = np.isnan(sd_tf) | (sd_tf <= 0)
    if etype:
        malo |= np.isnan(lvl_tf)
    sig_tf[malo & (sig_tf != 0)] = 0
    return dict(sig=sig_tf, lvl=lvl_tf, xsig=xs_tf, sd=sd_tf, td=td_tf, tr_act=ta_tf, tr_dist=tdist_tf, etype=etype, orden=orden)


def constantes(s, sym, perfil, tfmin, c_hoy, orden):
    """Horario, costos y valor en USD: lo que no cambia de una vela a otra. c_hoy: último precio real del mercado
    (también con datos alterados o recortados, como en el Monte Carlo de precios)."""
    ses = s.get("sesion", {})
    rel = lambda t: (hm(t) - 1080) % 1440
    spec = SPECS[sym]
    qty = perfil.get("contratos", 1)
    # costos: el perfil está pensado para micros de índices; en cripto y forex se usan los costos del
    # instrumento, escalados igual que el perfil (así la prueba de costos dobles también los dobla)
    if spec.get("clase", "indices") == "indices":
        comm_u = perfil.get("comision", spec["comm"]); slip_t = perfil.get("slip_ticks", 1)
    else:
        comm_u = spec["comm"] * perfil.get("comision", 1.5) / 1.5
        slip_t = spec.get("slip_ticks", 1) * perfil.get("slip_ticks", 1)
    pv_ref = float(spec["nocional"]) * qty if "nocional" in spec else c_hoy * spec["pv"] * qty
    return dict(valid=int(orden.get("validez", 1) * tfmin), maxbars=int(s.get("max_barras", 0) * tfmin),
                rel_start=rel(ses.get("inicio", "09:30")), rel_last=rel(ses.get("ultima_entrada", "15:30")),
                rel_flat=rel(ses.get("cierre", "15:58")), max_tr_dia=int(s.get("max_ops_dia", 1)),
                slip=slip_t * spec["tick"], tick=spec["tick"], pv_ref=pv_ref, comm=comm_u * qty,
                day_stop=float(perfil.get("stop_dia", 0.0)), day_tgt=float(perfil.get("objetivo_dia", 0.0)),
                **({"max_dias": int(s["dias"])} if s.get("dias") else {}))


def preparar(s, simbolo=None, perfil=None, m1df=None):
    """Devuelve los arreglos que necesita el motor para la estrategia s.
    m1df: datos de 1 minuto alternativos (por ejemplo, alterados para Monte Carlo)."""
    sym = simbolo or s.get("simbolo", "NQ")
    if m1df is None:
        b = barras(sym, s.get("tf", "M5"))
        O, H, L, C, mod, tday = m1_arrays(sym)
        base = m1(sym)
    else:
        b = barras_df(m1df, s.get("tf", "M5"), sym)
        O, H, L, C = (m1df[c].values for c in ("o", "h", "l", "c"))
        mod = m1df["mod"].values.astype(np.int64); tday = m1df["tday"].values.astype(np.int64)
        base = m1df
    # escala del tick: precio ajustado por los rolls / precio real del contrato (1 donde no hay ajuste)
    if "raw_c" in base:
        esc = np.asarray(base["c"].values / base["raw_c"].values, dtype=float)
        esc = np.where(np.isfinite(esc) & (esc > 0), esc, 1.0)
    else:
        esc = np.ones(len(C))
    ev = Evaluador(b, cache=m1df is None)
    # "pts" son puntos del símbolo base al precio de hoy; en otro mercado valen el mismo %
    ev.precio_ref = float(m1(s.get("simbolo", "NQ"))["c"].values[-1])
    n1 = len(C)
    x = senales_tf(s, b, ev)
    sig_tf, lvl_tf, xs_tf, sd_tf, td_tf, ta_tf, tdist_tf, etype, orden = (
        x[k] for k in ("sig", "lvl", "xsig", "sd", "td", "tr_act", "tr_dist", "etype", "orden"))
    # pasar a 1 minuto: la señal de la barra k vive en su último minuto fin[k]
    fin = b.fin
    def a_m1(x, fill, dtype):
        out = np.full(n1, fill, dtype=dtype)
        out[fin] = x
        return out
    c_hoy = float(C[-1]) if m1df is None else float(m1(sym)["c"].values[-1])
    k = constantes(s, sym, perfil or {}, ev.ind.tfmin, c_hoy, orden)
    args = dict(
        sig=a_m1(sig_tf, 0, np.int8), lvl=a_m1(lvl_tf, np.nan, float), etype=etype, xsig=a_m1(xs_tf, 0, np.int8),
        sd=a_m1(sd_tf, np.nan, float), td=a_m1(td_tf, np.nan, float),
        tr_act=a_m1(ta_tf, np.nan, float), tr_dist=a_m1(tdist_tf, np.nan, float), esc=esc, **k,
    )
    if gestion.de(s):
        args["fb"] = a_m1(np.ones(len(b), bool), False, bool)
        args["gestion"] = gestion.argumentos(s, ev.ind.tfmin)
    return (O, H, L, C, mod, tday), args


def simular(velas, a):
    """Corre el motor que toca: el de siempre, o el de gestión si la estrategia la trae."""
    base = (*velas, a["sig"], a["lvl"], a["etype"], a["valid"], a["xsig"], a["sd"], a["td"],
            a["tr_act"], a["tr_dist"], a["maxbars"], a["rel_start"], a["rel_last"], a["rel_flat"],
            a["max_tr_dia"], a["slip"], a["tick"], a["pv_ref"], a["comm"], a["day_stop"], a["day_tgt"], a["esc"])
    if a.get("max_dias"):      # operaciones de varios días (motor aparte; la gestión no se combina con él)
        if "gestion" in a:
            raise ValueError("una estrategia de varios días no lleva gestión de la posición")
        from .engine import correr_dias
        return correr_dias(*base, a["max_dias"])
    if "gestion" not in a:
        return correr(*base)
    g = a["gestion"]
    return correr_gestion(*base, a["fb"], g["par_r"], g["par_f"], g["pro_r"], g["pro_a"], g["ac_min"], g["ac_r"],
                          g["s_modo"], g["s_f"], g["s_q"], g["s_q0"], g["s_stop"], g["pau_n"], g["pau_ses"], g["pau_tam"])


# Resultados ya calculados en este proceso: en una corrida las mismas estrategias se simulan varias veces
# (papel, búsqueda, biblioteca, carteras, panel). Se vacía junto con las cachés de datos.
_MEMO_BT = OrderedDict()
MAX_MEMO_BT = 512
POR_MINUTO = ("sig", "lvl", "xsig", "sd", "td", "tr_act", "tr_dist", "esc")


def backtest(s, simbolo=None, perfil=None, m1df=None, hasta=None):
    """Corre la estrategia y devuelve un DataFrame de operaciones.
    hasta: AAAAMMDD; si se da, solo se simula hasta esa sesión (las estrategias cierran cada día, así que
    las operaciones hasta esa fecha son las mismas que con toda la historia, pero cuesta menos)."""
    import pandas as pd
    clave = None
    if m1df is None:
        clave = (json.dumps(s, sort_keys=True, default=str), simbolo,
                 json.dumps(perfil or {}, sort_keys=True, default=str), hasta)
        if clave in _MEMO_BT:
            _MEMO_BT.move_to_end(clave)
            return _MEMO_BT[clave].copy()
    (O, H, L, C, mod, tday), a = preparar(s, simbolo, perfil, m1df)
    if hasta is not None:
        k = int(np.searchsorted(tday, int(hasta), "right"))
        O, H, L, C, mod, tday = O[:k], H[:k], L[:k], C[:k], mod[:k], tday[:k]
        a = dict(a, **{x: a[x][:k] for x in POR_MINUTO + (("fb",) if "fb" in a else ())})
    r = simular((O, H, L, C, mod, tday), a)
    e_i, x_i, dr, e_px, x_px, pnl, why, mae, mfe = r
    ts = (m1df if m1df is not None else m1(simbolo or s.get("simbolo", "NQ")))["ts"].values
    out = pd.DataFrame({"entrada": ts[e_i], "salida": ts[x_i], "tday": tday[e_i], "dir": dr, "px_ent": e_px,
                        "px_sal": x_px, "pnl": pnl, "razon": why, "mae": mae, "mfe": mfe})
    if "gestion" in a:      # con varias partes, mae y mfe ya traen la comisión: el simulador de cuentas no la resta otra vez
        out["comm"] = 0.0; out["pv_ref"] = a["pv_ref"]
    if clave is not None:
        _MEMO_BT[clave] = out.copy()
        if len(_MEMO_BT) > MAX_MEMO_BT:
            _MEMO_BT.popitem(last=False)
    return out


def cargar(path):
    return json.loads(open(path, encoding="utf-8").read())
