"""Bloques de construcción: indicadores calculados sobre barras de una temporalidad.

Todos devuelven un arreglo alineado con las barras; el valor de la barra k usa solo
información conocida al cierre de k (sin mirar el futuro). NaN = todavía no disponible.
"""
import numpy as np
import numba as nb
from .config import RTH_OPEN, RTH_CLOSE


@nb.njit(cache=True)
def _ema(x, n):
    out = np.full(len(x), np.nan)
    a = 2.0 / (n + 1)
    s = np.nan
    for i in range(len(x)):
        if np.isnan(x[i]):
            out[i] = s
            continue
        s = x[i] if np.isnan(s) else a * x[i] + (1 - a) * s
        out[i] = s
    return out


def sma(x, n):
    c = np.cumsum(np.r_[0.0, x])
    out = np.full(len(x), np.nan)
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


@nb.njit(cache=True)
def _rolling_max(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        m = x[i]
        for j in range(i - n + 1, i):
            if x[j] > m:
                m = x[j]
        out[i] = m
    return out


@nb.njit(cache=True)
def _rolling_min(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        m = x[i]
        for j in range(i - n + 1, i):
            if x[j] < m:
                m = x[j]
        out[i] = m
    return out


@nb.njit(cache=True)
def _rsi(c, n):
    out = np.full(len(c), np.nan)
    ag = 0.0; al = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        g = d if d > 0 else 0.0
        l = -d if d < 0 else 0.0
        if i <= n:
            ag += g / n; al += l / n
            if i == n:
                out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
        else:
            ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n
            out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def atr(b, n):
    pc = np.r_[b.c[0], b.c[:-1]]
    tr = np.maximum(b.h - b.l, np.maximum(np.abs(b.h - pc), np.abs(b.l - pc)))
    return _ema(tr, 2 * n - 1)  # suavizado de Wilder


@nb.njit(cache=True)
def _vwap(h, l, c, v, tday, mod, solo_rth):
    """VWAP de la sesión. solo_rth=True: desde las 9:30 hasta las 16:00. False: desde las 18:00."""
    out = np.full(len(c), np.nan)
    pv = 0.0; vv = 0.0; dia = -1
    for i in range(len(c)):
        if tday[i] != dia:
            dia = tday[i]; pv = 0.0; vv = 0.0
        if solo_rth and (mod[i] < 570 or mod[i] >= 960):
            continue
        tp = (h[i] + l[i] + c[i]) / 3.0
        w = v[i] if v[i] > 0 else 1.0
        pv += tp * w; vv += w
        out[i] = pv / vv
    return out


@nb.njit(cache=True)
def _sesion(o, h, l, c, tday, mod, tf, or_min):
    """Niveles del día: apertura 9:30, máximo/mínimo de la sesión regular previa, cierre previo,
    rango de apertura (primeros or_min minutos) y rango nocturno (18:00 a 9:30)."""
    n = len(c)
    rth_open = np.full(n, np.nan); pdh = np.full(n, np.nan); pdl = np.full(n, np.nan); pdc = np.full(n, np.nan)
    orh = np.full(n, np.nan); orl = np.full(n, np.nan); onh = np.full(n, np.nan); onl = np.full(n, np.nan)
    dia = -1
    hoy_h = np.nan; hoy_l = np.nan; hoy_c = np.nan; ant_h = np.nan; ant_l = np.nan; ant_c = np.nan
    ap = np.nan; oh = np.nan; ol = np.nan; nh = np.nan; nl = np.nan; or_ok = False
    for i in range(n):
        if tday[i] != dia:
            if not np.isnan(hoy_h):
                ant_h = hoy_h; ant_l = hoy_l; ant_c = hoy_c
            dia = tday[i]; hoy_h = np.nan; hoy_l = np.nan; hoy_c = np.nan
            ap = np.nan; oh = np.nan; ol = np.nan; nh = np.nan; nl = np.nan; or_ok = False
        m = mod[i]
        fin_barra = m + tf  # minuto en que termina la barra
        if m >= 570 and m < 960:
            if np.isnan(ap):
                ap = o[i]
            hoy_h = h[i] if np.isnan(hoy_h) else max(hoy_h, h[i])
            hoy_l = l[i] if np.isnan(hoy_l) else min(hoy_l, l[i])
            hoy_c = c[i]
            if m < 570 + or_min:
                oh = h[i] if np.isnan(oh) else max(oh, h[i])
                ol = l[i] if np.isnan(ol) else min(ol, l[i])
                if fin_barra >= 570 + or_min:
                    or_ok = True
        elif m >= 1080 or m < 570:
            nh = h[i] if np.isnan(nh) else max(nh, h[i])
            nl = l[i] if np.isnan(nl) else min(nl, l[i])
        rth_open[i] = ap; pdh[i] = ant_h; pdl[i] = ant_l; pdc[i] = ant_c
        if or_ok:
            orh[i] = oh; orl[i] = ol
        if m >= 570:
            onh[i] = nh; onl[i] = nl
    return rth_open, pdh, pdl, pdc, orh, orl, onh, onl


@nb.njit(cache=True)
def _ruido(c, tday, mod, tf, rth_open, pdc, k, look):
    """Zona de ruido (Zarattini, Aziz y Barbon 2024): sigma = promedio de |cierre/apertura - 1| a esa
    misma hora en los últimos 'look' días. Banda sup = max(apertura, cierre previo)*(1+k*sigma)."""
    n = len(c)
    up = np.full(n, np.nan); dn = np.full(n, np.nan)
    slots = 390 // tf + 1
    hist = np.full((look, slots), np.nan)
    pos = 0; filled = 0; dia = -1
    hoy = np.full(slots, np.nan)
    for i in range(n):
        if tday[i] != dia:
            if dia != -1 and not np.all(np.isnan(hoy)):
                hist[pos % look, :] = hoy; pos += 1; filled = min(filled + 1, look)
            dia = tday[i]; hoy[:] = np.nan
        m = mod[i]
        if m < 570 or m >= 960 or np.isnan(rth_open[i]):
            continue
        s = (m - 570) // tf
        hoy[s] = abs(c[i] / rth_open[i] - 1.0)
        if filled >= look and not np.isnan(pdc[i]):
            tot = 0.0; cnt = 0
            for j in range(look):
                if not np.isnan(hist[j, s]):
                    tot += hist[j, s]; cnt += 1
            if cnt > look // 2:
                sg = tot / cnt
                up[i] = max(rth_open[i], pdc[i]) * (1 + k * sg)
                dn[i] = min(rth_open[i], pdc[i]) * (1 - k * sg)
    return up, dn


class Indicadores:
    """Calcula y guarda en caché los indicadores de un conjunto de barras."""
    def __init__(self, b):
        self.b = b
        self._c = {}
        self.tfmin = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60}[b.tf]

    def get(self, nombre, **p):
        clave = (nombre, tuple(sorted(p.items())))
        if clave not in self._c:
            self._c[clave] = self._calc(nombre, **p)
        return self._c[clave]

    def _src(self, s):
        return {"close": self.b.c, "open": self.b.o, "high": self.b.h, "low": self.b.l}[s]

    def _calc(self, nombre, **p):
        b = self.b
        if nombre in ("close", "open", "high", "low"):
            return self._src(nombre).astype(float)
        if nombre == "sma":
            return sma(self._src(p.get("src", "close")), p["n"])
        if nombre == "ema":
            return _ema(self._src(p.get("src", "close")).astype(float), p["n"])
        if nombre == "rsi":
            return _rsi(b.c.astype(float), p["n"])
        if nombre == "atr":
            return atr(b, p["n"])
        if nombre in ("bb_up", "bb_dn"):
            m = sma(b.c, p["n"])
            c2 = np.cumsum(np.r_[0.0, b.c ** 2]); n = p["n"]
            var = np.full(len(b), np.nan); var[n - 1:] = (c2[n:] - c2[:-n]) / n - m[n - 1:] ** 2
            sd = np.sqrt(np.maximum(var, 0))
            return m + p["k"] * sd if nombre == "bb_up" else m - p["k"] * sd
        if nombre == "donch_hi":   # máximo de las n barras ANTERIORES
            return np.r_[np.nan, _rolling_max(b.h.astype(float), p["n"])[:-1]]
        if nombre == "donch_lo":
            return np.r_[np.nan, _rolling_min(b.l.astype(float), p["n"])[:-1]]
        if nombre == "roc":       # % de cambio en n barras
            n = p["n"]; out = np.full(len(b), np.nan); out[n:] = (b.c[n:] / b.c[:-n] - 1) * 100
            return out
        if nombre == "stoch":
            n = p["n"]; hh = _rolling_max(b.h.astype(float), n); ll = _rolling_min(b.l.astype(float), n)
            return 100 * (b.c - ll) / np.where(hh - ll > 0, hh - ll, np.nan)
        if nombre == "vwap":
            return _vwap(b.h, b.l, b.c, b.v.astype(float), b.tday.astype(np.int64), b.mod.astype(np.int64), True)
        if nombre == "vwap_eth":
            return _vwap(b.h, b.l, b.c, b.v.astype(float), b.tday.astype(np.int64), b.mod.astype(np.int64), False)
        if nombre in ("rth_open", "pdh", "pdl", "pdc", "or_high", "or_low", "onh", "onl"):
            r = _sesion(b.o, b.h, b.l, b.c, b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, p.get("min", 15))
            nombres = ("rth_open", "pdh", "pdl", "pdc", "or_high", "or_low", "onh", "onl")
            return r[nombres.index(nombre)]
        if nombre in ("noise_up", "noise_dn"):
            ap = self.get("rth_open"); pdc = self.get("pdc")
            up, dn = _ruido(b.c.astype(float), b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, ap, pdc,
                            float(p.get("k", 1.0)), int(p.get("look", 14)))
            return up if nombre == "noise_up" else dn
        if nombre == "body":   # cuerpo de la vela en ATR(14)
            return (b.c - b.o) / self.get("atr", n=14)
        if nombre == "range_atr":
            return (b.h - b.l) / self.get("atr", n=14)
        raise KeyError(f"indicador desconocido: {nombre}")
