"""Backtest compacto para probar miles de variantes: mismo motor y mismas señales que strategy.backtest(), pero solo
recorre los minutos entre la primera entrada posible y el cierre de los días que tienen alguna señal. Da operación
por operación lo mismo (tests/test_gestion.py); devuelve arreglos en vez de una tabla."""
from collections import OrderedDict
import numpy as np
import numba as nb
from .data.store import barras, m1, m1_arrays, al_limpiar
from .strategy import Evaluador, senales_tf, constantes, simular
from . import gestion

_BASE = {}
_VENTANAS = OrderedDict()
MAX_VENTANAS = 8


@al_limpiar
def limpiar():
    _BASE.clear(); _VENTANAS.clear()


def _base(sym):
    if sym not in _BASE:
        O, H, L, C, mod, tday = m1_arrays(sym)
        d = m1(sym)
        esc = np.ones(len(C))
        if "raw_c" in d:
            e = np.asarray(d["c"].values / d["raw_c"].values, dtype=float)
            esc = np.where(np.isfinite(e) & (e > 0), e, 1.0)
        dias, ini = np.unique(tday, return_index=True)
        clave = np.repeat(np.arange(len(dias)), np.diff(np.r_[ini, len(tday)])) * 1440 + (mod - 1080) % 1440
        _BASE[sym] = dict(velas=(O, H, L, C, mod, tday), esc=esc, dias=dias, clave=clave, c_hoy=float(C[-1]))
    return _BASE[sym]


@nb.njit(cache=True)
def _indices(a, z):
    n = 0
    for i in range(len(a)):
        n += z[i] - a[i]
    out = np.empty(n, np.int64); k = 0
    for i in range(len(a)):
        for j in range(a[i], z[i]):
            out[k] = j; k += 1
    return out


def _ventana(sym, tf, r0, r1, dsel, firma):
    k = (sym, tf, r0, r1, firma)
    if k in _VENTANAS:
        _VENTANAS.move_to_end(k)
        return _VENTANAS[k]
    B = _base(sym); cl = B["clave"]
    a = np.searchsorted(cl, dsel * 1440 + r0, "left")
    z = np.searchsorted(cl, dsel * 1440 + r1, "left") + 1               # incluye la primera vela desde el cierre
    z = np.minimum(z, np.searchsorted(cl, (dsel + 1) * 1440, "left"))    # sin pasar del día
    z = np.maximum(z, a)
    ii = _indices(a, z)
    fin = barras(sym, tf).fin
    kb = np.flatnonzero(np.isin(fin, ii, assume_unique=True))
    pb = np.searchsorted(ii, fin[kb])
    V = dict(velas=tuple(x[ii] for x in B["velas"]), esc=B["esc"][ii], kb=kb, pb=pb, n=len(ii))
    _VENTANAS[k] = V
    if len(_VENTANAS) > MAX_VENTANAS:
        _VENTANAS.popitem(last=False)
    return V


def operaciones(s, perfil=None, hasta=None, simbolo=None):
    """Operaciones de la estrategia: dict con tday, dir, pnl, razon, mae, mfe (arreglos)."""
    sym = simbolo or s.get("simbolo", "NQ"); tf = s.get("tf", "M5")
    if s.get("dias"):      # varios días: las operaciones cruzan sesiones y la ventana por día no sirve
        from .strategy import backtest
        t = backtest(s, simbolo=simbolo, perfil=perfil, hasta=hasta)
        return dict(tday=t["tday"].to_numpy(np.int64), dir=t["dir"].to_numpy(), pnl=t["pnl"].to_numpy(),
                    razon=t["razon"].to_numpy(), mae=t["mae"].to_numpy(), mfe=t["mfe"].to_numpy())
    B = _base(sym); b = barras(sym, tf)
    ev = Evaluador(b)
    ev.precio_ref = float(m1(s.get("simbolo", "NQ"))["c"].values[-1])
    x = senales_tf(s, b, ev)
    k = constantes(s, sym, perfil or {}, ev.ind.tfmin, B["c_hoy"], x["orden"])
    r0, r1 = k["rel_start"], k["rel_flat"]
    G = gestion.argumentos(s, ev.ind.tfmin) if gestion.de(s) else None
    vacio = {c: np.empty(0) for c in ("pnl", "mae", "mfe")} | {c: np.empty(0, np.int64) for c in ("tday", "dir", "razon")}
    # días con alguna señal dentro de la ventana de entradas
    q = np.flatnonzero(x["sig"])
    cl = B["clave"][b.fin[q]]
    rel = cl % 1440
    dsel = np.unique(cl[(rel >= r0) & (rel <= k["rel_last"])] // 1440)
    if hasta is not None:
        dsel = dsel[B["dias"][dsel] <= hasta]
    if len(dsel) == 0 or r1 <= r0:
        return vacio
    if G and G["pau_n"] > 0 and G["pau_ses"] > 0:          # la pausa cuenta sesiones, también las que no dan señal
        dsel = np.arange(dsel[0], dsel[-1] + 1)
    V = _ventana(sym, tf, r0, r1, dsel, (len(dsel), hash(dsel.tobytes())))
    def c(v, fill, dt):
        o = np.full(V["n"], fill, dt); o[V["pb"]] = v[V["kb"]]
        return o
    a = dict(k, etype=x["etype"], esc=V["esc"], sig=c(x["sig"], 0, np.int8), xsig=c(x["xsig"], 0, np.int8),
             **{n: c(x[n], np.nan, float) for n in ("lvl", "sd", "td", "tr_act", "tr_dist")})
    if G:
        fb = np.zeros(V["n"], bool); fb[V["pb"]] = True
        a["fb"] = fb; a["gestion"] = G
    e_i, x_i, dr, e_px, x_px, pnl, why, mae, mfe = simular(V["velas"], a)
    return dict(tday=V["velas"][5][e_i], dir=dr, pnl=pnl, razon=why, mae=mae, mfe=mfe)
