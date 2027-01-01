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
def _vwap_sd(h, l, c, v, tday, mod, solo_rth):
    """VWAP de la sesión y su desviación estándar ponderada por volumen (las bandas de TradingView)."""
    n = len(c)
    vw = np.full(n, np.nan); sd = np.full(n, np.nan)
    pv = 0.0; p2 = 0.0; vv = 0.0; dia = -1; base = 0.0
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; pv = 0.0; p2 = 0.0; vv = 0.0; base = c[i]
        if solo_rth and (mod[i] < 570 or mod[i] >= 960):
            continue
        x = (h[i] + l[i] + c[i]) / 3.0 - base     # restar una base evita perder precisión al elevar al cuadrado
        w = v[i] if v[i] > 0 else 1.0
        pv += x * w; p2 += x * x * w; vv += w
        m = pv / vv
        vw[i] = base + m; sd[i] = np.sqrt(max(p2 / vv - m * m, 0.0))
    return vw, sd


@nb.njit(cache=True)
def _vww(o, h, l, c, vw, sd, tday, a, dfr, vrel, k, acc, bal, setups, maxr, esp, tol, dmin, vmin, rc):
    """"VWAP Wave System" (reel de traderdrysdale), leído en vela cerrada. Bandas = VWAP +- k desviaciones.
    Estado: 'acc' cierres seguidos fuera de una banda = descubrimiento de precio (solo a favor);
            'bal' cierres seguidos dentro = balance (solo contra los extremos).
    Setups (se suman): 1 continuación (retesteo de la banda por fuera, a favor);
                       2 rechazo del extremo en balance; 4 rebote en el VWAP, primera vez tras descubrimiento;
                       8 vuelta al valor (primer retesteo desde dentro de la banda que se perdió).
    Entrada: la prueba del nivel empieza al tocarlo (tolerancia tol x ATR) y dura hasta 'esp' velas desde el
    último toque; la primera vela a favor que cierra del lado correcto da la señal. dmin: delta aproximado a
    favor mínimo (fracción del volumen, 0 = no se exige). vmin: volumen de la vela contra su media.
    maxr: pruebas del mismo nivel que se aceptan (1 = solo la primera).
    Devuelve señal, stop (extremo de la prueba) y objetivo (VWAP en 2 y 8, banda en 4, rc veces el riesgo en 1)."""
    n = len(c)
    sig = np.zeros(n); st = np.full(n, np.nan); tg = np.full(n, np.nan)
    dia = -1; est = 0; previo = 0; cu = 0; cd = 0; ci = 0
    # pruebas: 0 banda superior, 1 banda inferior, 2 VWAP
    viva = np.zeros(3, np.int64); ext = np.zeros(3); num = np.zeros(3, np.int64)
    ult = np.zeros(3, np.int64); lejos = np.ones(3, np.int64)
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; est = 0; previo = 0; cu = 0; cd = 0; ci = 0
            viva[:] = 0; num[:] = 0; lejos[:] = 1
        if np.isnan(vw[i]) or np.isnan(a[i]) or sd[i] <= 0:
            continue
        up = vw[i] + k * sd[i]; dn = vw[i] - k * sd[i]
        antes = est
        if c[i] > up:
            cu += 1; cd = 0; ci = 0
        elif c[i] < dn:
            cd += 1; cu = 0; ci = 0
        else:
            ci += 1; cu = 0; cd = 0
        if cu >= acc and est != 1:
            est = 1
        elif cd >= acc and est != -1:
            est = -1
        elif ci >= bal and est != 2:
            previo = est; est = 2
        if est != antes:
            viva[:] = 0; num[0] = 0; num[1] = 0; lejos[0] = 0; lejos[1] = 0
            if est != 2:
                previo = 0; num[2] = 0; lejos[2] = 1
        t = tol * a[i]
        for j in range(3):
            # d: +1 si la prueba del nivel j busca compra, -1 venta, 0 no se opera ahora
            d = 0; bit = 0; niv = up if j == 0 else (dn if j == 1 else vw[i])
            if j == 0:
                if est == 1:
                    d = 1; bit = 1
                elif est == 2:
                    d = -1; bit = 8 if previo == 1 and num[0] <= 1 else 2
            elif j == 1:
                if est == -1:
                    d = -1; bit = 1
                elif est == 2:
                    d = 1; bit = 8 if previo == -1 and num[1] <= 1 else 2
            else:
                if est == 1 or (est == 2 and previo == 1):
                    d = 1; bit = 4
                elif est == -1 or (est == 2 and previo == -1):
                    d = -1; bit = 4
            if d == 0:
                viva[j] = 0
                continue
            toca = l[i] <= niv + t if d > 0 else h[i] >= niv - t
            if toca:
                if viva[j] == 0 and lejos[j] == 1:
                    viva[j] = 1; num[j] += 1; ext[j] = l[i] if d > 0 else h[i]
                    if j == 0 and est == 2:
                        bit = 8 if previo == 1 and num[0] <= 1 else 2
                    elif j == 1 and est == 2:
                        bit = 8 if previo == -1 and num[1] <= 1 else 2
                ult[j] = i; lejos[j] = 0
            else:
                lejos[j] = 1
            if viva[j] == 0:
                continue
            ext[j] = min(ext[j], l[i]) if d > 0 else max(ext[j], h[i])
            if i - ult[j] > esp:
                viva[j] = 0
                continue
            if (setups & bit) == 0 or num[j] > maxr:
                continue
            if d * (c[i] - niv) > 0 and d * (c[i] - o[i]) > 0 and d * dfr[i] >= dmin and vrel[i] >= vmin:
                viva[j] = 0
                if sig[i] == 0:
                    sig[i] = d; st[i] = ext[j]
                    riesgo = d * (c[i] - ext[j])
                    if bit == 1:
                        tg[i] = c[i] + d * rc * riesgo
                    elif bit == 4:
                        tg[i] = up if d > 0 else dn
                    else:
                        tg[i] = vw[i]
    return sig, st, tg


@nb.njit(cache=True)
def _emv(o, h, l, c, vw, em, a, tday, mod, modo, prev, esp, maxr, tol, vivo, ini, fin, look):
    """Cruce de la EMA con el VWAP y retesteo de la EMA (reel "EMA x VWAP" de tqe_fifi_trades), en vela cerrada.
    Cruce: la EMA pasa al otro lado del VWAP tras 'prev' velas o más del lado contrario, dentro de [ini, fin).
    Confirmación: la primera vela que cierra más allá del VWAP y de la EMA (el punto verde del reel).
    modo 0: entra ahí mismo, a mercado. modo 1: deja una orden límite en la EMA de la última vela cerrada, que se
    mueve con ella, hasta 'esp' velas (el retesteo del reel; se usa con una orden límite en la EMA).
    modo 2: espera que el precio toque la EMA (tolerancia tol x ATR) y entra a mercado cuando una vela a favor
    cierra del lado correcto. maxr: retesteos que se aceptan por cruce. vivo=1: el cruce muere cuando una vela
    cierra al otro lado de la EMA (el triángulo de salida). Devuelve señal (+1/-1) y stop (extremo del retesteo en
    el modo 2, extremo de las últimas 'look' velas en los otros)."""
    n = len(c)
    sig = np.zeros(n); st = np.full(n, np.nan)
    dia = -1; lado = 0; dur = 0; d = 0; conf = False; num = 0; edad = 0; lejos = False; toco = False; ext = 0.0
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; lado = 0; dur = 0; d = 0
        if np.isnan(vw[i]) or np.isnan(a[i]) or np.isnan(em[i]):
            continue
        s = 1 if em[i] > vw[i] else (-1 if em[i] < vw[i] else lado)
        if s != lado:
            ok = lado != 0 and dur >= prev and mod[i] >= ini and mod[i] < fin
            lado = s; dur = 1; d = s if ok else 0; conf = False; num = 0
        else:
            dur += 1
        if d == 0:
            continue
        e = em[i]; t = tol * a[i]; nuevo = False
        if not conf:
            if d * (c[i] - vw[i]) > 0 and d * (c[i] - e) > 0:
                conf = True; nuevo = True; edad = 0; lejos = True; toco = False
            else:
                continue
        else:
            edad += 1
        x = l[i] if d > 0 else h[i]
        j = 1
        while j < look and i - j >= 0 and tday[i - j] == dia:
            x = min(x, l[i - j]) if d > 0 else max(x, h[i - j])
            j += 1
        if modo == 0:
            if nuevo:
                sig[i] = d; st[i] = x; d = 0
            continue
        if modo == 1:
            if not nuevo:
                p = em[i - 1]
                if (l[i] <= p) if d > 0 else (h[i] >= p):     # la orden ya se llenó en esta vela
                    num += 1; edad = 0
                    if num >= maxr:
                        d = 0
                        continue
                if vivo and d * (c[i] - e) < 0:
                    d = 0
                    continue
            if edad >= esp:
                d = 0
                continue
            if d * (c[i] - e) > 0:
                sig[i] = d; st[i] = x
            continue
        if nuevo:
            continue
        if vivo and d * (c[i] - e) < -t and d * (o[i] - e) > 0:
            d = 0
            continue
        if (l[i] <= e + t) if d > 0 else (h[i] >= e - t):
            if lejos and not toco:
                toco = True; num += 1; ext = l[i] if d > 0 else h[i]; edad = 0
            lejos = False
        else:
            lejos = True
        if toco:
            ext = min(ext, l[i]) if d > 0 else max(ext, h[i])
        if edad >= esp:
            if toco:
                toco = False; edad = 0
                if num >= maxr:
                    d = 0
            else:
                d = 0
            continue
        if toco and d * (c[i] - e) > 0 and d * (c[i] - o[i]) > 0 and d * (c[i] - vw[i]) > 0:
            sig[i] = d; st[i] = ext; toco = False; edad = 0
            if num >= maxr:
                d = 0
    return sig, st


@nb.njit(cache=True)
def _cisd(o, h, l, c, a, tday, mod, tf, hm, modo, vida, ret, dmin, dmax, uno, mecha, giro):
    """Fractal de tres velas mayores + CISD (reel "Fractal + CISD" de dc_sniperflow), en vela cerrada.
    Velas mayores de 'hm' minutos contadas desde las 18:00 NY (con 60 son las horas de reloj de TradingView).
    C1 deja un mínimo; C2 lo barre; la línea CISD es la apertura de la primera vela de la racha bajista que llegó al
    mínimo del barrido, y el CISD es una vela menor que cierra por encima. Todo en espejo para los cortos.
    modo 0: entra en el CISD, si ya cerró de vuelta dentro de C1. modo 1: además espera que C2 cierre dentro de C1 y
    entra en ese cierre (el orden del reel). modo 2: tras el modo 1 deja una orden límite en la línea CISD (ret 0) o a
    la fracción 'ret' entre la línea y el mínimo, durante 'vida' velas mayores. modo 3: como el 1, pero acepta que el
    CISD llegue en las 'vida' velas mayores siguientes. modo 4 (al revés): C2 cierra fuera de C1, sigue la ruptura.
    modo 5 (al revés): el fractal se completó y una vela menor cierra más allá del barrido; sigue la ruptura.
    dmin / dmax: tamaño del tramo barrido-origen en ATR. uno=1: descarta si C2 barrió los dos lados.
    mecha: parte mínima del rango de C2 que debe ser mecha del lado barrido (0 a 1). giro=0: no exige el CISD.
    Devuelve señal, stop (extremo contrario), origen del tramo (de ahí se proyectan los objetivos) y línea."""
    n = len(c)
    sig = np.zeros(n); st = np.full(n, np.nan); og = np.full(n, np.nan); lv = np.full(n, np.nan)
    for d in (1, -1):
        dia = -1; blo = -1; ph = np.nan; pl = np.nan; qh = np.nan; ql = np.nan; qo = np.nan
        barrio = False; hecho = False; usado = False; ext = np.nan; linea = np.nan; orig = np.nan
        act = 0; acisd = False; ax = np.nan; al = np.nan; ao = np.nan; am = np.nan
        for i in range(n):
            rel = (mod[i] - 1080) % 1440
            k = rel // hm
            if tday[i] != dia:
                dia = tday[i]; blo = -1; act = 0
            if k != blo:
                if blo >= 0 and k == blo + 1:
                    ph = qh; pl = ql
                else:
                    ph = np.nan; pl = np.nan
                    act = 0
                if act > 0 and blo >= 0:
                    act -= 1
                blo = k; qo = o[i]; qh = h[i]; ql = l[i]; barrio = False; hecho = False; usado = False
            else:
                qh = max(qh, h[i]); ql = min(ql, l[i])
            x = l[i] if d > 0 else h[i]; y = h[i] if d > 0 else l[i]
            nivel = pl if d > 0 else ph                 # el lado de C1 que se barre
            otro = ph if d > 0 else pl
            s = 0; sx = np.nan; so = np.nan; sl = np.nan
            # ---- fractal ya completo: retesteo, CISD tardío o fallo
            if act > 0:
                am = max(am, y) if d > 0 else min(am, y)
                if d * (x - ax) < 0:
                    if modo == 5 and d * (c[i] - ax) < 0:
                        s = -d; sx = am; so = ax; sl = ax
                    if modo != 5 or s != 0:
                        act = 0
                elif modo == 3 and d * (c[i] - al) > 0:
                    s = d; sx = ax; so = ao; sl = al; act = 0
                elif modo == 2:
                    if d * (x - al) <= 0:
                        act = 0
                    elif not (act == 1 and rel + tf >= (k + 1) * hm):
                        s = d; sx = ax; so = ao; sl = al
            # ---- barrido de C1 por la vela mayor en curso
            if not np.isnan(nivel):
                if d * (x - nivel) < 0 and (not barrio or d * (x - ext) < 0):
                    barrio = True; ext = x; hecho = False
                    j = i
                    if d * (c[i] - o[i]) >= 0 and i > 0:
                        j = i - 1
                    if d * (c[j] - o[j]) < 0:
                        while j > 0 and tday[j - 1] == dia and d * (c[j - 1] - o[j - 1]) < 0:
                            j -= 1
                    else:
                        j = i
                    linea = o[j]; orig = y
                    for q in range(j, i):
                        orig = max(orig, h[q]) if d > 0 else min(orig, l[q])
                doble = uno == 1 and (qh > ph and ql < pl)
                if barrio and not hecho and d * (c[i] - linea) > 0:
                    hecho = True
                if modo == 0 and barrio and hecho and not usado and not doble and d * (c[i] - nivel) > 0:
                    usado = True; s = d; sx = ext; so = orig; sl = linea
                if rel + tf >= (k + 1) * hm and barrio and not doble:       # cierre de C2
                    dentro = d * (c[i] - nivel) > 0 and d * (otro - c[i]) > 0
                    if mecha > 0 and dentro:
                        cuerpo = min(d * qo, d * c[i]) - d * ext
                        dentro = cuerpo >= mecha * (qh - ql)
                    if giro == 0:
                        hecho = True
                    if modo == 1 and dentro and hecho:
                        s = d; sx = ext; so = orig; sl = linea
                    if modo == 3 and dentro and hecho:
                        s = d; sx = ext; so = orig; sl = linea
                    elif modo == 3 and dentro:
                        act = vida + 1; ax = ext; al = linea; ao = orig; am = y
                    if modo == 2 and dentro and hecho:
                        act = vida + 1; ax = ext; al = linea - ret * (linea - ext); ao = orig; am = y
                        s = d; sx = ext; so = orig; sl = al
                    if modo == 5 and dentro and hecho:
                        act = vida + 1; ax = ext; al = linea; ao = orig; am = qh if d > 0 else ql
                    if modo == 4 and d * (c[i] - nivel) < 0:
                        s = -d; sx = qh if d > 0 else ql; so = ext; sl = nivel
            if s != 0 and a[i] == a[i]:
                t = abs(so - sx)
                if t >= dmin * a[i] and (dmax <= 0 or t <= dmax * a[i]):
                    if sig[i] != 0:
                        sig[i] = 9          # señales de los dos lados a la vez: ninguna
                    else:
                        sig[i] = s; st[i] = sx; og[i] = so; lv[i] = sl
    for i in range(n):
        if sig[i] == 9:
            sig[i] = 0; st[i] = np.nan; og[i] = np.nan; lv[i] = np.nan
    return sig, st, og, lv


@nb.njit(cache=True)
def _orv(o, h, l, c, vw, a, tday, mod, orb, modo, tol, esp, prev, conf, rota, sk, frc, ext, dmin):
    """Rango de apertura + retroceso al VWAP de las 9:30 (TikTok de keywap_), en vela cerrada.
    Rango: los primeros 'orb' minutos desde las 9:30; antes de que terminen no hay señal.
    modo 0, rebote: al menos 'prev' velas seguidas cerraron de un lado del VWAP, el precio vuelve a tocarlo (a 'tol' ATR
    o menos) sin cerrar al otro lado, y en esa vela o en las 'esp' siguientes una vela a favor confirma. conf 1: debe
    cerrar más allá del extremo de la vela anterior; conf 0: basta con que sea a favor.
    modo 1, cruce: tras 'prev' cierres del otro lado, una vela deja todo su cuerpo más allá del VWAP. modo 2: los dos.
    rota 1: solo si el extremo del rango a favor ya se rompió; 2: solo si todavía no.
    Objetivo: el extremo del rango a favor si no se tocó todavía; si ya se tocó, el extremo del día desde las 9:30. Se
    aleja 'ext' veces el rango. En el cruce se busca la fracción 'frc' del camino (el video se queda antes del extremo).
    Stop: 'sk' veces el rango, desde el cierre. dmin: tamaño mínimo del rango en ATR.
    Devuelve señal, nivel del stop y nivel del objetivo."""
    n = len(c)
    sig = np.zeros(n); st = np.full(n, np.nan); tg = np.full(n, np.nan)
    dia = -1; rh = np.nan; rl = np.nan; dh = np.nan; dl = np.nan
    lado = 0; cuenta = 0; toque = -1; tomado_h = False; tomado_l = False
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; rh = np.nan; rl = np.nan; dh = np.nan; dl = np.nan
            lado = 0; cuenta = 0; toque = -1; tomado_h = False; tomado_l = False
        m = mod[i]
        if m < 570 or m >= 960 or np.isnan(vw[i]):
            continue
        dh = h[i] if np.isnan(dh) else max(dh, h[i])
        dl = l[i] if np.isnan(dl) else min(dl, l[i])
        z = 1 if c[i] > vw[i] else (-1 if c[i] < vw[i] else 0)
        listo = m >= 570 + orb and not np.isnan(rh)
        if not listo:
            rh = dh; rl = dl
        s = 0; cruce = False
        if z != 0 and z != lado:
            if listo and modo >= 1 and lado != 0 and cuenta >= prev and z * (o[i] - vw[i]) > 0 and z * (c[i] - o[i]) > 0:
                s = z; cruce = True
            elif listo and modo >= 1 and lado != 0 and cuenta >= prev:
                cuenta = -1                        # cerró al otro lado sin todo el cuerpo: puede confirmar la siguiente
            else:
                cuenta = 0
            if cuenta == -1:
                lado = z; toque = -1
            else:
                lado = z; cuenta = 1; toque = -1
        elif z != 0:
            if cuenta == -1:
                cuenta = 1
                if listo and z * (o[i] - vw[i]) > 0 and z * (c[i] - o[i]) > 0:
                    s = z; cruce = True
            x = l[i] if z > 0 else h[i]
            if not cruce and cuenta >= prev and z * (x - vw[i]) <= tol * a[i]:
                toque = i
            cuenta += 1
            if listo and modo != 1 and not cruce and toque >= 0 and i - toque <= esp and z * (c[i] - o[i]) > 0:
                y = h[i - 1] if z > 0 else l[i - 1]
                if conf == 0 or z * (c[i] - y) > 0:
                    s = z; toque = -1
        if s != 0 and a[i] == a[i]:
            r = rh - rl
            tomado = tomado_h if s > 0 else tomado_l
            if r > 0 and r >= dmin * a[i] and not (rota == 1 and not tomado) and not (rota == 2 and tomado):
                e = (dh if tomado else rh) if s > 0 else (dl if tomado else rl)
                e += s * ext * r
                if cruce:
                    e = c[i] + frc * (e - c[i])
                sig[i] = s; st[i] = c[i] - s * sk * r; tg[i] = e
        if listo:
            tomado_h = tomado_h or h[i] >= rh
            tomado_l = tomado_l or l[i] <= rl
    return sig, st, tg


@nb.njit(cache=True)
def _previa(o, h, l, c, tday, mod, tf, ancho, k, look):
    """Caja de los 'ancho' minutos anteriores a las 9:30 (reel de fxgerardgarcia: el rango previo a la apertura).
    Devuelve, desde el cierre de la vela que acaba a las 9:30: señal solo en esa vela (+1 si la noche va subiendo desde
    las 18:00, -1 si va bajando), y máximo y mínimo de la caja para poner la orden en la ruptura.
    k: si la caja mide más de k veces la mediana de las últimas 'look' cajas (en % del precio), no hay señal; 0 lo quita."""
    n = len(c)
    sig = np.zeros(n); hi = np.full(n, np.nan); lo = np.full(n, np.nan)
    hist = np.full(look, np.nan); nh = 0
    dia = -1; ab = np.nan; bh = np.nan; bl = np.nan; velas = 0; listo = False
    for i in range(n):
        if tday[i] != dia:
            dia = tday[i]; ab = o[i]; bh = np.nan; bl = np.nan; velas = 0; listo = False
        m = mod[i]
        if 570 - ancho <= m < 570:
            bh = h[i] if np.isnan(bh) else max(bh, h[i])
            bl = l[i] if np.isnan(bl) else min(bl, l[i])
            velas += 1
            if m + tf >= 570 and velas * tf >= 0.8 * ancho and bh > bl:
                listo = True
                w = (bh - bl) / c[i]
                cabe = k <= 0
                if not cabe and nh >= look // 2:
                    cabe = w <= k * np.nanmedian(hist)
                if cabe and c[i] != ab:
                    sig[i] = 1.0 if c[i] > ab else -1.0
                hist[nh % look] = w; nh += 1
        if listo:
            hi[i] = bh; lo[i] = bl
    return sig, hi, lo


@nb.njit(cache=True)
def _vgr(o, h, l, c, tday, mod, look):
    """Vela grande (reel de la envolvente bajista, 30-dic-2026): cuerpo de la vela (cierre - apertura) en veces el rango
    típico de la sesión regular (promedio de máximo/mínimo - 1 de 9:30 a 16:00 en los 'look' días previos, en % del precio).
    Positivo alcista, negativo bajista. Solo usa días ya cerrados."""
    n = len(c); out = np.full(n, np.nan)
    hist = np.full(look, np.nan); pos = 0; filled = 0; dia = -1; hh = -1e18; ll = 1e18
    for i in range(n):
        if tday[i] != dia:
            if dia != -1 and hh > 0 and ll < 1e17:
                hist[pos % look] = hh / ll - 1.0; pos += 1; filled = min(filled + 1, look)
            dia = tday[i]; hh = -1e18; ll = 1e18
        m = mod[i]
        if m >= 570 and m < 960:
            if h[i] > hh: hh = h[i]
            if l[i] < ll: ll = l[i]
        if filled >= min(look, 10):
            tot = 0.0; cnt = 0
            for j in range(look):
                if not np.isnan(hist[j]):
                    tot += hist[j]; cnt += 1
            rt = tot / cnt
            if rt > 0:
                out[i] = (c[i] - o[i]) / (rt * o[i])
    return out


@nb.njit(cache=True)
def _aper(o, h, l, c, tday, mod, tf, caja, fin, ruido, ancho, k, look):
    """Continuación en la apertura de Nueva York (reel de visionclub.io, "modelo de continuación del precio justo").
    Caja: máximo y mínimo de los 'caja' minutos previos a las 9:30 (como mínimo, la última vela previa). Señal +1 / -1 en cada vela que acaba hasta 'fin'
    minutos después de las 9:30 y cierra más allá de la caja y del extremo de la vela anterior, a favor de la noche
    (18:00 -> 9:30) y alejada de la apertura más de 'ruido' veces el movimiento medio a esa hora (últimos 'look' días).
    k: la caja de los 'ancho' minutos previos no mide más de k veces la mediana de las últimas 'look'; 0 lo quita."""
    n = len(c)
    sig = np.zeros(n)
    slots = max(fin // tf, 1)
    mov = np.full((look, slots), np.nan); hoy = np.full(slots, np.nan); nd = 0
    hist = np.full(look, np.nan); nh = 0
    dia = -1; ab = np.nan; bh = bl = wh = wl = np.nan; ap = np.nan; velas = 0; lado = 0.0
    for i in range(n):
        if tday[i] != dia:
            if dia != -1 and not np.isnan(ap):
                mov[nd % look, :] = hoy; nd += 1
            hoy[:] = np.nan
            dia = tday[i]; ab = o[i]; bh = bl = wh = wl = np.nan; ap = np.nan; velas = 0; lado = 0.0
        m = mod[i]
        if 570 - ancho <= m < 570:
            wh = h[i] if np.isnan(wh) else max(wh, h[i]); wl = l[i] if np.isnan(wl) else min(wl, l[i])
            velas += 1
            if m + tf > 570 - caja:      # con velas más largas que la caja, la última vela previa
                bh = h[i] if np.isnan(bh) else max(bh, h[i]); bl = l[i] if np.isnan(bl) else min(bl, l[i])
            if m + tf >= 570 and velas * tf >= 0.8 * ancho and wh > wl:
                w = (wh - wl) / c[i]
                cabe = k <= 0
                if not cabe and nh >= look // 2:
                    cabe = w <= k * np.nanmedian(hist)
                hist[nh % look] = w; nh += 1
                if cabe and c[i] != ab:
                    lado = 1.0 if c[i] > ab else -1.0
        elif 570 <= m and m + tf <= 570 + fin:
            if m == 570:
                ap = o[i]
            if np.isnan(ap):
                continue
            j = (m - 570) // tf
            hoy[j] = abs(c[i] / ap - 1.0)
            if lado == 0 or nd < look // 2 or np.isnan(bh):
                continue
            tot = 0.0; cnt = 0
            for q in range(look):
                if not np.isnan(mov[q, j]):
                    tot += mov[q, j]; cnt += 1
            if cnt < look // 2 or not lado * (c[i] / ap - 1.0) > ruido * tot / cnt:
                continue
            if (lado > 0 and c[i] > bh and c[i] > h[i - 1]) or (lado < 0 and c[i] < bl and c[i] < l[i - 1]):
                sig[i] = lado
    return sig


# velas de 1 minuto del otro mercado para NQ contra ES cuando las barras no son las del almacén (el examen de
# 2014-2016 usa sus propias velas): {símbolo: DataFrame}. Ver con_otros().
OTRO_M1 = {}


class con_otros:
    """with con_otros({"ES": velas_es}): durante el bloque, rel/rel_ap/div toman el otro mercado de ahí."""
    def __init__(self, velas):
        self.velas = velas; self.antes = None

    def __enter__(self):
        self.antes = dict(OTRO_M1); OTRO_M1.clear(); OTRO_M1.update(self.velas)

    def __exit__(self, *a):
        OTRO_M1.clear(); OTRO_M1.update(self.antes)


@nb.njit(cache=True)
def _base_otro(tday, mod, oc):
    """Precio del otro mercado en la apertura de las 9:30: su cierre en la vela anterior (misma base que la
    apertura de este mercado). NaN antes de las 9:30."""
    out = np.full(len(tday), np.nan)
    cur = np.nan; dia = -1; visto = False
    for i in range(len(tday)):
        if tday[i] != dia:
            dia = tday[i]; cur = np.nan; visto = False
        if 570 <= mod[i] < 1080:
            if not visto:
                visto = True
                if i > 0 and tday[i - 1] == dia:
                    cur = oc[i - 1]
            out[i] = cur
    return out


class Indicadores:
    """Calcula y guarda en caché los indicadores de un conjunto de barras (los MAX_CACHE más recientes:
    la búsqueda prueba miles de parámetros y sin tope la memoria crecía sin fin)."""
    MAX_CACHE = 256

    def __init__(self, b):
        from collections import OrderedDict
        self.b = b
        self._c = OrderedDict()
        self.tfmin = {"M1": 1, "M3": 3, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D": 1440}[b.tf]

    def get(self, nombre, **p):
        clave = (nombre, tuple(sorted(p.items())))
        if clave in self._c:
            self._c.move_to_end(clave)
            return self._c[clave]
        v = self._calc(nombre, **p)
        self._c[clave] = v
        while len(self._c) > self.MAX_CACHE:      # vww guarda tres arreglos de una vez
            self._c.popitem(last=False)
        return v

    def _otro(self, otro):
        """Cierre, máximo y mínimo del otro mercado alineados con estas barras (misma hora de inicio); NaN donde
        el otro no tiene vela. Se calcula una vez por mercado."""
        clave = ("_otro", otro)
        if clave in self._c:
            return self._c[clave]
        from .data.store import barras, barras_df
        import pandas as _pd
        try:
            ob = barras_df(OTRO_M1[otro], self.b.tf, otro) if otro in OTRO_M1 else barras(otro, self.b.tf)
        except Exception:      # el otro mercado no está en este equipo
            n = len(self.b); r = (np.full(n, np.nan),) * 3
        else:
            s = _pd.Series(np.arange(len(ob)), index=_pd.Index(ob.df["ts"].values))
            s = s[~s.index.duplicated()]
            j = s.reindex(_pd.Index(self.b.df["ts"].values)).to_numpy()
            ok = np.isfinite(j); jj = np.where(ok, j, 0).astype(np.int64)
            r = tuple(np.where(ok, x[jj].astype(float), np.nan) for x in (ob.c, ob.h, ob.l))
        self._c[clave] = r
        return r

    def _otro_mercado(self, nombre, otro="ES", n=6, look=20):
        """rel_ap: cuánto más (en %) subió este mercado que el otro desde la apertura de las 9:30; rel: lo mismo
        en las últimas n velas. div: divergencia entre mercados hermanos (SMT): +1 si este marca un mínimo nuevo de
        'look' velas y el otro no (alcista), -1 si marca un máximo nuevo y el otro no (bajista), 0 si no."""
        b = self.b
        oc, oh, ol = self._otro(otro)
        c = b.c.astype(float)
        if nombre in ("rel", "rel_ap"):
            with np.errstate(invalid="ignore", divide="ignore"):
                if nombre == "rel":
                    n = max(1, int(n))
                    a = np.full(len(b), np.nan); z = np.full(len(b), np.nan)
                    a[n:] = c[n:] / c[:-n] - 1; z[n:] = oc[n:] / oc[:-n] - 1
                    return 100 * (a - z)
                ap = self.get("rth_open")
                ap_o = _base_otro(b.tday.astype(np.int64), b.mod.astype(np.int64), oc)
                return 100 * ((c / ap - 1) - (oc / ap_o - 1))
        lk = int(look)
        hh = np.r_[np.nan, _rolling_max(b.h.astype(float), lk)[:-1]]
        ll = np.r_[np.nan, _rolling_min(b.l.astype(float), lk)[:-1]]
        ohh = np.r_[np.nan, _rolling_max(np.nan_to_num(oh, nan=-np.inf), lk)[:-1]]
        oll = np.r_[np.nan, _rolling_min(np.nan_to_num(ol, nan=np.inf), lk)[:-1]]
        with np.errstate(invalid="ignore"):
            alc = (b.l < ll) & (ol >= oll) & np.isfinite(ol)
            baj = (b.h > hh) & (oh <= ohh) & np.isfinite(oh)
        out = np.where(alc & ~baj, 1.0, np.where(baj & ~alc, -1.0, 0.0))
        out[:lk] = np.nan
        return out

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
        if nombre in ("vw_med", "vw_sd"):    # VWAP y su desviación; ancla 0 = 18:00, 1 = 9:30
            r = _vwap_sd(b.h.astype(float), b.l.astype(float), b.c.astype(float), b.v.astype(float),
                         b.tday.astype(np.int64), b.mod.astype(np.int64), bool(p.get("ancla", 0)))
            return r[0] if nombre == "vw_med" else r[1]
        if nombre in ("vwb_up", "vwb_dn"):   # bandas del VWAP a k desviaciones
            an = int(p.get("ancla", 0)); k = float(p.get("k", 1.0)) * (1 if nombre == "vwb_up" else -1)
            return self.get("vw_med", ancla=an) + k * self.get("vw_sd", ancla=an)
        if nombre == "delta":   # delta aproximado de la vela (-1 a 1), con el signo de cada vela de 1 minuto
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(b.v > 0, b.dv / np.where(b.v > 0, b.v, 1), 0.0)
        if nombre == "vrel":    # volumen contra la media de las n velas anteriores
            n = p.get("n", 20); m = np.r_[np.nan, sma(b.v.astype(float), n)[:-1]]
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.nan_to_num(np.where(m > 0, b.v / np.where(m > 0, m, 1), 0.0))
        if nombre in ("vww", "vww_st", "vww_tg"):    # reel de traderdrysdale (ver _vww)
            an = int(p.get("ancla", 0))
            r = _vww(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                     self.get("vw_med", ancla=an), self.get("vw_sd", ancla=an), b.tday.astype(np.int64),
                     self.get("atr", n=14), self.get("delta"), self.get("vrel"), float(p.get("k", 1.0)),
                     int(p.get("acc", 3)), int(p.get("bal", 6)), int(p.get("setups", 15)), int(p.get("maxr", 9)),
                     int(p.get("esp", 3)), float(p.get("tol", 0.0)), float(p.get("dmin", 0.0)),
                     float(p.get("vmin", 0.0)), float(p.get("rc", 4.5)))
            clave = tuple(sorted(p.items()))
            for q, x in zip(("vww", "vww_st", "vww_tg"), r):
                self._c[(q, clave)] = x
            return r[("vww", "vww_st", "vww_tg").index(nombre)]
        if nombre in ("emv", "emv_st"):    # reel de tqe_fifi_trades (ver _emv)
            r = _emv(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                     self.get("vw_med", ancla=int(p.get("ancla", 0))), self.get("ema", n=int(p.get("n", 9))),
                     self.get("atr", n=14), b.tday.astype(np.int64), b.mod.astype(np.int64), int(p.get("modo", 1)),
                     int(p.get("prev", 1)), int(p.get("esp", 3)), int(p.get("maxr", 1)), float(p.get("tol", 0.0)),
                     int(p.get("vivo", 1)), int(p.get("ini", 570)), int(p.get("fin", 960)), int(p.get("look", 6)))
            clave = tuple(sorted(p.items()))
            for q, x in zip(("emv", "emv_st"), r):
                self._c[(q, clave)] = x
            return r[0] if nombre == "emv" else r[1]
        if nombre in ("cisd", "cisd_st", "cisd_lv", "cisd_tg"):    # reel de dc_sniperflow (ver _cisd)
            k = p.pop("k", 1.0)
            r = self._c.get(("cisd_todo", tuple(sorted(p.items()))))
            if r is None:
                r = _cisd(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float), self.get("atr", n=14),
                          b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, int(p.get("hm", 60)),
                          int(p.get("modo", 1)), int(p.get("vida", 1)), float(p.get("ret", 0.0)),
                          float(p.get("dmin", 0.0)), float(p.get("dmax", 0.0)), int(p.get("uno", 0)),
                          float(p.get("mecha", 0.0)), int(p.get("giro", 1)))
                self._c[("cisd_todo", tuple(sorted(p.items())))] = r
            if nombre == "cisd_tg":        # objetivo -k del reel: el tramo barrido-origen proyectado k veces desde el origen
                return r[2] + k * (r[2] - r[1])
            return r[("cisd", "cisd_st", None, "cisd_lv").index(nombre)]
        if nombre in ("orv", "orv_st", "orv_tg"):    # TikTok de keywap_: rango de apertura y VWAP (ver _orv)
            r = _orv(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float), self.get("vwap"),
                     self.get("atr", n=14), b.tday.astype(np.int64), b.mod.astype(np.int64), int(p.get("orb", 15)),
                     int(p.get("modo", 2)), float(p.get("tol", 0.0)), int(p.get("esp", 5)), int(p.get("prev", 5)),
                     int(p.get("conf", 1)), int(p.get("rota", 0)), float(p.get("sk", 0.5)), float(p.get("frc", 0.7)),
                     float(p.get("ext", 0.0)), float(p.get("dmin", 0.0)))
            clave = tuple(sorted(p.items()))
            for q, x in zip(("orv", "orv_st", "orv_tg"), r):
                self._c[(q, clave)] = x
            return r[("orv", "orv_st", "orv_tg").index(nombre)]
        if nombre in ("previa", "previa_h", "previa_l"):    # caja previa a la apertura (ver _previa)
            clave = tuple(sorted(p.items()))
            r = self._c.get(("previa_todo", clave))
            if r is None:
                r = _previa(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                            b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, int(p.get("ancho", 90)),
                            float(p.get("k", 1.2)), int(p.get("look", 20)))
                self._c[("previa_todo", clave)] = r
            return r[("previa", "previa_h", "previa_l").index(nombre)]
        if nombre == "aper":    # continuación en la apertura (ver _aper)
            return _aper(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                         b.tday.astype(np.int64), b.mod.astype(np.int64), self.tfmin, int(p.get("caja", 5)),
                         int(p.get("fin", 30)), float(p.get("ruido", 1.1)), int(p.get("ancho", 90)),
                         float(p.get("k", 1.5)), int(p.get("look", 20)))
        if nombre == "vgr":     # cuerpo de la vela en rangos típicos de la sesión regular (ver _vgr)
            return _vgr(b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                        b.tday.astype(np.int64), b.mod.astype(np.int64), int(p.get("look", 20)))
        if nombre in ("rel", "rel_ap", "div"):   # NQ contra ES (u otro índice hermano): ver _otro_mercado
            return self._otro_mercado(nombre, **p)
        if nombre == "body":   # cuerpo de la vela en ATR(14)
            return (b.c - b.o) / self.get("atr", n=14)
        if nombre == "range_atr":
            return (b.h - b.l) / self.get("atr", n=14)
        raise KeyError(f"indicador desconocido: {nombre}")
