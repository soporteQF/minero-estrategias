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


# ---------------------------------------------------------------- rango estadístico del día y niveles de revisita
# Todo usa solo días ya cerrados (ventana móvil) y lo visto hasta el cierre de la barra actual.

@nb.njit(cache=True)
def _dia_rango(h, l, tday, look):
    """Máximo y mínimo del día hasta la barra actual (el día empieza a las 18:00 de Nueva York) y rango
    típico: mediana del rango completo de los 'look' días anteriores."""
    n = len(h)
    dh = np.full(n, np.nan); dl = np.full(n, np.nan); rt = np.full(n, np.nan)
    hist = np.full(look, np.nan); pos = 0; lleno = 0
    dia = -1; hh = np.nan; ll = np.nan; tip = np.nan
    for i in range(n):
        if tday[i] != dia:
            if dia != -1 and not np.isnan(hh):
                hist[pos % look] = hh - ll; pos += 1; lleno = min(lleno + 1, look)
                if lleno >= look // 2:
                    tip = np.median(hist[:lleno]) if lleno < look else np.median(hist)
            dia = tday[i]; hh = np.nan; ll = np.nan
        hh = h[i] if np.isnan(hh) else max(hh, h[i])
        ll = l[i] if np.isnan(ll) else min(ll, l[i])
        dh[i] = hh; dl[i] = ll; rt[i] = tip
    return dh, dl, rt


@nb.njit(cache=True)
def _cubo_pct(p):
    if p < 50:
        return 0
    if p < 80:
        return 1
    if p < 110:
        return 2
    return 3


@nb.njit(cache=True)
def _prob_extremo(h, l, tday, rel, dh, dl, rt, look):
    """Probabilidad de que el máximo (y el mínimo) del día ya esté hecho, según la hora y cuánto del rango
    típico ya se recorrió, medida en los 'look' días anteriores. Devuelve (p_max, p_min)."""
    n = len(h)
    pmax = np.full(n, np.nan); pmin = np.full(n, np.nan)
    H = 24
    hc = np.full((look, H), -1); hmx = np.zeros((look, H), np.bool_); hmn = np.zeros((look, H), np.bool_)
    pos = 0; lleno = 0
    # foto de hoy al final de cada hora: cubo y máximo/mínimo que había en ese momento
    hoy_c = np.full(H, -1); hoy_dh = np.full(H, np.nan); hoy_dl = np.full(H, np.nan)
    dia = -1; fin_h = np.nan; fin_l = np.nan
    for i in range(n):
        if tday[i] != dia:
            if dia != -1:
                k = pos % look
                for j in range(H):
                    hc[k, j] = hoy_c[j]
                    hmx[k, j] = hoy_c[j] >= 0 and hoy_dh[j] >= fin_h
                    hmn[k, j] = hoy_c[j] >= 0 and hoy_dl[j] <= fin_l
                pos += 1; lleno = min(lleno + 1, look)
            dia = tday[i]
            for j in range(H):
                hoy_c[j] = -1; hoy_dh[j] = np.nan; hoy_dl[j] = np.nan
        fin_h = dh[i]; fin_l = dl[i]
        if np.isnan(rt[i]) or rt[i] <= 0:
            continue
        hr = rel[i] // 60
        cb = _cubo_pct(100.0 * (dh[i] - dl[i]) / rt[i])
        hoy_c[hr] = cb; hoy_dh[hr] = dh[i]; hoy_dl[hr] = dl[i]
        if lleno < 30:
            continue
        tot = 0; mx = 0; mn = 0
        for k in range(lleno):
            if hc[k, hr] == cb:
                tot += 1
                if hmx[k, hr]:
                    mx += 1
                if hmn[k, hr]:
                    mn += 1
        if tot < 8:       # pocos casos con ese cubo: se usa solo la hora
            tot = 0; mx = 0; mn = 0
            for k in range(lleno):
                if hc[k, hr] >= 0:
                    tot += 1
                    if hmx[k, hr]:
                        mx += 1
                    if hmn[k, hr]:
                        mn += 1
        if tot >= 8:
            pmax[i] = mx / tot; pmin[i] = mn / tot
    return pmax, pmin


@nb.njit(cache=True)
def _cubo_dist(d):
    if d < 0.15:
        return 0
    if d < 0.3:
        return 1
    if d < 0.6:
        return 2
    if d < 1.0:
        return 3
    return 4


@nb.njit(cache=True)
def _revisita(h, l, c, tday, rel, lvl, rt, look, arriba):
    """Probabilidad de que el precio toque 'lvl' más tarde en el día, si todavía no lo tocó, según la hora y
    la distancia en rangos típicos, medida en los 'look' días anteriores. NaN si ya lo tocó hoy."""
    n = len(c)
    out = np.full(n, np.nan)
    H = 24
    hc = np.full((look, H), -1); ht = np.zeros((look, H), np.bool_)
    pos = 0; lleno = 0
    hoy_c = np.full(H, -1); tocado = False
    dia = -1
    for i in range(n):
        if tday[i] != dia:
            if dia != -1:
                k = pos % look
                for j in range(H):
                    hc[k, j] = hoy_c[j]
                    ht[k, j] = hoy_c[j] >= 0 and tocado   # no tocado en esa hora y tocado al final = revisita
                pos += 1; lleno = min(lleno + 1, look)
            dia = tday[i]; tocado = False
            for j in range(H):
                hoy_c[j] = -1
        if np.isnan(lvl[i]) or np.isnan(rt[i]) or rt[i] <= 0:
            continue
        if arriba:
            toca = h[i] >= lvl[i]
        else:
            toca = l[i] <= lvl[i]
        hr = rel[i] // 60
        if toca:
            tocado = True
            hoy_c[hr] = -1
            continue
        if tocado:
            continue
        d = (lvl[i] - c[i]) / rt[i] if arriba else (c[i] - lvl[i]) / rt[i]
        cb = _cubo_dist(d)
        hoy_c[hr] = cb
        if lleno < 30:
            continue
        tot = 0; si = 0
        for k in range(lleno):
            if hc[k, hr] == cb:
                tot += 1
                if ht[k, hr]:
                    si += 1
        if tot >= 8:
            out[i] = si / tot
    return out


@nb.njit(cache=True)
def _semana_previa(h, l, semana):
    """Máximo y mínimo de la semana anterior (semanas por fecha de sesión)."""
    n = len(h)
    pwh = np.full(n, np.nan); pwl = np.full(n, np.nan)
    actual = -1; hh = np.nan; ll = np.nan; ant_h = np.nan; ant_l = np.nan
    for i in range(n):
        if semana[i] != actual:
            if actual != -1:
                ant_h = hh; ant_l = ll
            actual = semana[i]; hh = np.nan; ll = np.nan
        hh = h[i] if np.isnan(hh) else max(hh, h[i])
        ll = l[i] if np.isnan(ll) else min(ll, l[i])
        pwh[i] = ant_h; pwl[i] = ant_l
    return pwh, pwl


@nb.njit(cache=True)
def _dual(c, h, l, vn, vd, tday, mod, tf, tipo, fin, cfin, maxc, filt, thr, pend_min):
    """VWAP Dual (indicador de Miguel): VWAP desde las 9:30 contra VWAP desde las 18:00.
    Cruce: el VWAP NY cruza al diario y la vela cierra más allá de los dos (o la primera que cierre así
    antes del cruce contrario). Continuación: alineados sin cruce nuevo y el precio vuelve a cerrar más allá
    de los dos a favor. Filtro: el VWAP diario se movió a favor al menos thr veces el rango medio de 14
    sesiones en los últimos pend_min minutos. Devuelve +1 / -1 en la vela de la señal, 0 si no hay."""
    n = len(c)
    out = np.zeros(n, np.int8)
    dia = -1; bars_d = 0; s_hi = np.nan; s_lo = np.nan
    rngs = np.full(14, np.nan); nr = 0
    dir_prev = 0; pend = 0; n_cont = 0; fuera_prev = 0; start_prev = False
    nbs = max(1, int(round(pend_min / tf)))
    for i in range(n):
        if tday[i] != dia:
            if dia != -1 and not np.isnan(s_hi):
                rngs[nr % 14] = s_hi - s_lo; nr += 1
            dia = tday[i]; s_hi = h[i]; s_lo = l[i]; bars_d = 0
        else:
            s_hi = max(s_hi, h[i]); s_lo = min(s_lo, l[i]); bars_d += 1
        m = mod[i]
        start_n = m == 570
        in_win = (m + tf) > 570 and m < fin and m >= 570 - tf + 1
        lado = 0
        if not np.isnan(vn[i]) and not np.isnan(vd[i]):
            lado = 1 if vn[i] > vd[i] else (-1 if vn[i] < vd[i] else 0)
        # inclinación del VWAP diario
        sl = 0
        if filt and bars_d >= nbs and i >= nbs and nr >= 5:
            cnt = min(nr, 14); tot = 0.0
            for j in range(cnt):
                tot += rngs[j]
            th = thr * tot / cnt
            ds = vd[i] - vd[i - nbs]
            sl = 1 if ds >= th else (-1 if ds <= -th else 0)
        hi = max(vn[i], vd[i]) if lado != 0 else np.nan
        lo = min(vn[i], vd[i]) if lado != 0 else np.nan
        fuera = 0
        if lado > 0 and c[i] > hi:
            fuera = 1
        elif lado < 0 and c[i] < lo:
            fuera = -1
        sig_x = 0
        if start_n:
            dir_prev = lado; pend = 0; n_cont = 0
        elif in_win:
            if lado != 0 and dir_prev != 0 and lado != dir_prev:
                pend = lado
            if lado != 0:
                dir_prev = lado
            if pend != 0:
                conf = (pend > 0 and lado != 0 and c[i] > hi) or (pend < 0 and lado != 0 and c[i] < lo)
                if conf:
                    if not (filt and sl != pend):
                        sig_x = pend
                    pend = 0
        else:
            pend = 0
        sig_c = 0
        if in_win and m < cfin and not start_n and fuera != 0 and (start_prev or fuera_prev != fuera) \
                and sig_x == 0 and n_cont < maxc:
            if not (filt and sl != fuera):
                sig_c = fuera; n_cont += 1
        if (tipo == 1 or tipo == 3) and sig_x != 0:
            out[i] = sig_x
        elif (tipo == 2 or tipo == 3) and sig_c != 0:
            out[i] = sig_c
        fuera_prev = fuera; start_prev = start_n
    return out



@nb.njit(cache=True)
def _dia_completo_previo(h, l, tday):
    """Máximo y mínimo del día ANTERIOR completo (18:00 a 17:00 de Nueva York, la vela diaria de CME)."""
    n = len(h)
    ph = np.full(n, np.nan); pl = np.full(n, np.nan)
    dia = -1; hh = np.nan; ll = np.nan; ant_h = np.nan; ant_l = np.nan
    for i in range(n):
        if tday[i] != dia:
            if dia != -1:
                ant_h = hh; ant_l = ll
            dia = tday[i]; hh = h[i]; ll = l[i]
        else:
            hh = max(hh, h[i]); ll = min(ll, l[i])
        ph[i] = ant_h; pl[i] = ant_l
    return ph, pl


@nb.njit(cache=True)
def _fx4(o, h, l, c, tday, at, eq, look, disp, expira, zona):
    """Modelo del reel de nq_james (FX4 + "failure swing"), leído en vela cerrada.
    Corto: el precio barre la liquidez de arriba (máximo mayor que los de las 'look' velas anteriores), con el
    precio sobre el 50 % del día anterior si zona=1 (premium); luego una vela bajista de desplazamiento
    (cuerpo >= disp x ATR); luego un retroceso (vela alcista) que NO supera el máximo barrido; la primera vela
    bajista después confirma el failure swing y da la señal. Si el precio supera el máximo, el máximo nuevo
    pasa a ser el barrido. Todo dentro del mismo día de CME y con 'expira' velas como máximo desde el barrido.
    Largo: el espejo. Devuelve señal (+1/-1/0), el mínimo barrido (stop del largo) y el máximo barrido
    (stop del corto), vigentes en cada vela."""
    n = len(c)
    sig = np.zeros(n); sw_lo = np.full(n, np.nan); sw_hi = np.full(n, np.nan)
    dia = -1; ini = 0
    st_s = 0; hi_s = np.nan; k_s = 0
    st_l = 0; lo_l = np.nan; k_l = 0
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; ini = i; st_s = 0; st_l = 0
        a = at[i]
        if i - ini < look or np.isnan(a):
            continue
        mx = h[i - look]; mn = l[i - look]
        for j in range(i - look + 1, i):
            if h[j] > mx:
                mx = h[j]
            if l[j] < mn:
                mn = l[j]
        cuerpo = c[i] - o[i]
        # ---- corto
        if st_s > 0 and h[i] > hi_s:
            st_s = 1; hi_s = h[i]; k_s = i
        elif st_s == 0 and h[i] > mx and (zona == 0 or (not np.isnan(eq[i]) and c[i] > eq[i])):
            st_s = 1; hi_s = h[i]; k_s = i
        elif st_s > 0 and i - k_s > expira:
            st_s = 0
        if st_s == 1 and -cuerpo >= disp * a:
            st_s = 2
        elif st_s == 2 and h[i] < hi_s and cuerpo > 0:
            st_s = 3
        elif st_s == 3 and h[i] < hi_s and cuerpo < 0:
            sig[i] -= 1; sw_hi[i] = hi_s; st_s = 0
        if st_s > 0:
            sw_hi[i] = hi_s
        # ---- largo
        if st_l > 0 and l[i] < lo_l:
            st_l = 1; lo_l = l[i]; k_l = i
        elif st_l == 0 and l[i] < mn and (zona == 0 or (not np.isnan(eq[i]) and c[i] < eq[i])):
            st_l = 1; lo_l = l[i]; k_l = i
        elif st_l > 0 and i - k_l > expira:
            st_l = 0
        if st_l == 1 and cuerpo >= disp * a:
            st_l = 2
        elif st_l == 2 and l[i] > lo_l and cuerpo < 0:
            st_l = 3
        elif st_l == 3 and l[i] > lo_l and cuerpo > 0:
            sig[i] += 1; sw_lo[i] = lo_l; st_l = 0
        if st_l > 0:
            sw_lo[i] = lo_l
    return sig, sw_lo, sw_hi


class Indicadores:
    """Calcula y guarda en caché los indicadores de un conjunto de barras (los MAX_CACHE más recientes:
    la búsqueda prueba miles de parámetros y sin tope la memoria crecía sin fin)."""
    MAX_CACHE = 256

    def __init__(self, b):
        from collections import OrderedDict
        self.b = b
        self._c = OrderedDict()
        self.tfmin = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60}[b.tf]

    def get(self, nombre, **p):
        clave = (nombre, tuple(sorted(p.items())))
        if clave in self._c:
            self._c.move_to_end(clave)
            return self._c[clave]
        v = self._calc(nombre, **p)
        self._c[clave] = v
        if len(self._c) > self.MAX_CACHE:
            self._c.popitem(last=False)
        return v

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
        if nombre == "dual":
            vn = self.get("vwap"); vd = self.get("vwap_eth")
            return _dual(b.c.astype(float), b.h.astype(float), b.l.astype(float), vn, vd, b.tday.astype(np.int64),
                         b.mod.astype(np.int64), self.tfmin, int(p.get("tipo", 3)), int(p.get("fin", 960)),
                         int(p.get("cfin", 960)), int(p.get("maxc", 3)), int(p.get("filt", 1)),
                         float(p.get("thr", 0.026)), int(p.get("pend", 60))).astype(float)
        if nombre in ("noise_up", "noise_dn"):
            ap = self.get("rth_open"); pdc = self.get("pdc")
            up, dn = _ruido(b.c.astype(float), b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, ap, pdc,
                            float(p.get("k", 1.0)), int(p.get("look", 14)))
            return up if nombre == "noise_up" else dn
        # rango estadístico del día
        if nombre in ("dia_h", "dia_l", "rango_tip"):
            r = _dia_rango(b.h.astype(float), b.l.astype(float), b.tday.astype(np.int64), int(p.get("look", 20)))
            return r[("dia_h", "dia_l", "rango_tip").index(nombre)]
        if nombre == "rango_pct":   # % del rango típico que el día ya recorrió
            lk = int(p.get("look", 20))
            dh = self.get("dia_h", look=lk); dl = self.get("dia_l", look=lk); rt = self.get("rango_tip", look=lk)
            with np.errstate(invalid="ignore", divide="ignore"):
                return 100 * (dh - dl) / rt
        if nombre in ("ext_up", "ext_dn"):   # extremo proyectado: mínimo + rango típico (o máximo - rango típico)
            lk = int(p.get("look", 20))
            dh = self.get("dia_h", look=lk); dl = self.get("dia_l", look=lk); rt = self.get("rango_tip", look=lk)
            return dl + rt if nombre == "ext_up" else dh - rt
        if nombre in ("p_max", "p_min"):     # probabilidad de que el máximo / mínimo del día ya esté hecho
            dh = self.get("dia_h", look=20); dl = self.get("dia_l", look=20); rt = self.get("rango_tip", look=20)
            rel = ((b.mod.astype(np.int64) - 1080) % 1440)
            pm, pn = _prob_extremo(b.h.astype(float), b.l.astype(float), b.tday.astype(np.int64), rel, dh, dl, rt,
                                   int(p.get("look", 250)))
            return pm if nombre == "p_max" else pn
        if nombre in ("pwh", "pwl"):
            t = b.tday.astype(np.int64)
            import pandas as _pd
            dd = _pd.to_datetime(_pd.Series(t).astype(str), format="%Y%m%d")
            iso = dd.dt.isocalendar()
            semana = (iso["year"].astype(np.int64) * 100 + iso["week"].astype(np.int64)).to_numpy()
            r = _semana_previa(b.h.astype(float), b.l.astype(float), semana)
            return r[0] if nombre == "pwh" else r[1]
        if nombre in ("rev_up", "rev_dn"):   # probabilidad de volver a tocar un nivel previo hoy
            nivel = p.get("nivel", "pdh" if nombre == "rev_up" else "pdl")
            lvl = self.get(nivel)
            rt = self.get("rango_tip", look=20)
            rel = ((b.mod.astype(np.int64) - 1080) % 1440)
            return _revisita(b.h.astype(float), b.l.astype(float), b.c.astype(float), b.tday.astype(np.int64), rel,
                             lvl, rt, int(p.get("look", 250)), nombre == "rev_up")
        if nombre in ("pd_hi", "pd_lo", "pd_eq"):   # día anterior completo (18:00-17:00), como el FX4
            ph, pl = _dia_completo_previo(b.h.astype(float), b.l.astype(float), b.tday.astype(np.int64))
            return {"pd_hi": ph, "pd_lo": pl, "pd_eq": (ph + pl) / 2}[nombre]
        if nombre in ("fx4", "fx4_lo", "fx4_hi"):   # modelo del reel de nq_james (ver _fx4)
            r = _fx4(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                     b.tday.astype(np.int64), self.get("atr", n=14), self.get("pd_eq"), int(p.get("n", 12)),
                     float(p.get("disp", 1.0)), int(p.get("exp", 24)), int(p.get("zona", 1)))
            return r[("fx4", "fx4_lo", "fx4_hi").index(nombre)]
        if nombre == "body":   # cuerpo de la vela en ATR(14)
            return (b.c - b.o) / self.get("atr", n=14)
        if nombre == "range_atr":
            return (b.h - b.l) / self.get("atr", n=14)
        raise KeyError(f"indicador desconocido: {nombre}")
