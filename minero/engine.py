"""Motor de backtest. Ejecuta SIEMPRE sobre barras de 1 minuto (precisión alta), aunque las señales
vengan de M5, M15, M30 o H1. Así los stops y objetivos se revisan minuto a minuto, como en el
"retest de mayor precisión" de StrategyQuant.

Reglas de llenado (conservadoras):
  * Orden a mercado: se llena en la apertura del minuto siguiente a la señal, con deslizamiento.
  * Orden stop de entrada: se llena si el minuto toca el nivel; si abre más allá, al precio de apertura.
  * Orden límite de entrada: se llena si el precio pasa el nivel por al menos 1 tick.
  * Si en el mismo minuto se tocan el stop y el objetivo, se asume el stop (lo peor).
  * Stops y salidas a mercado pagan deslizamiento; los objetivos (límite) no.
  * Todo resultado se expresa en USD "a precio de hoy": % de movimiento x precio de referencia x
    USD por punto x contratos, menos comisión. Así 2017 y 2026 son comparables.
  * El deslizamiento y el tick son ticks REALES del contrato de ese día: los precios están ajustados por
    los rolls (en 2017 valen ~1,3 veces el precio de entonces), así que el tick se lleva al nivel ajustado
    con esc = precio ajustado / precio real. Antes el deslizamiento de los años viejos salía ~25 % menor.
"""
import numpy as np
import numba as nb

# versión del motor: queda guardada con cada sesión de papel, para saber con qué reglas de llenado se calculó
MOTOR = "2026-12-23d"

RAZONES = {1: "stop", 2: "objetivo", 3: "salida_regla", 4: "tiempo", 5: "cierre_sesion", 6: "stop_dia", 7: "objetivo_dia", 8: "trailing", 9: "giro"}


@nb.njit(cache=True)
def correr(O, H, L, C, mod, tday, sig, lvl, etype, valid, xsig, sd, td, tr_act, tr_dist, maxbars,
           rel_start, rel_last, rel_flat, max_tr_dia, slip0, tick0, pv_ref, comm, day_stop, day_tgt, esc):
    n = len(C)
    cap = 16
    for i in range(n):
        if sig[i] != 0:
            cap += 1
    e_i = np.empty(cap, np.int64); x_i = np.empty(cap, np.int64); dr = np.empty(cap, np.int8)
    e_px = np.empty(cap); x_px = np.empty(cap); pnl = np.empty(cap); why = np.empty(cap, np.int8)
    mae = np.empty(cap); mfe = np.empty(cap)
    k = 0
    pos = 0; ent = 0.0; ent_i = 0; stp = np.nan; tgt = np.nan; ta = np.nan; tdist = np.nan
    best = 0.0; worst = 0.0
    p_dir = 0; p_lvl = np.nan; p_exp = 0; p_sd = np.nan; p_td = np.nan; p_ta = np.nan; p_tdist = np.nan
    p_exit = False; p_razon = 3     # razón de la salida pendiente a mercado: 3 regla, 4 tiempo, 9 giro
    dia = -1; tr_hoy = 0; real_hoy = 0.0; dia_bloq = False

    for i in range(n):
        rel = (mod[i] - 1080) % 1440
        slip = slip0 * esc[i]; tick = tick0 * esc[i]
        # ---------- cambio de sesión: cerrar lo abierto al último precio de la sesión anterior
        if tday[i] != dia:
            if pos != 0 and i > 0:
                px = C[i - 1] - pos * slip0 * esc[i - 1]
                g = pos * (px - ent) / ent * pv_ref - comm
                e_i[k] = ent_i; x_i[k] = i - 1; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = 5
                mae[k] = worst; mfe[k] = best; k += 1
                pos = 0
            dia = tday[i]; tr_hoy = 0; real_hoy = 0.0; dia_bloq = False; p_dir = 0; p_exit = False

        nuevo = False
        # ---------- 1. salida pendiente a mercado (señal de salida, tiempo o giro)
        if pos != 0 and p_exit:
            px = O[i] - pos * slip
            g = pos * (px - ent) / ent * pv_ref - comm
            e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = p_razon
            mae[k] = worst; mfe[k] = best; k += 1
            real_hoy += g; pos = 0
        p_exit = False; p_razon = 3

        # ---------- 2. entrada pendiente
        if pos == 0 and p_dir != 0 and not dia_bloq:
            if i > p_exp or rel >= rel_flat:
                p_dir = 0
            else:
                fill = np.nan
                if etype == 0:
                    fill = O[i] + p_dir * slip
                elif etype == 1:
                    if p_dir > 0 and H[i] >= p_lvl:
                        fill = max(O[i], p_lvl) + slip
                    elif p_dir < 0 and L[i] <= p_lvl:
                        fill = min(O[i], p_lvl) - slip
                else:
                    if p_dir > 0 and L[i] <= p_lvl - tick:
                        fill = min(O[i], p_lvl)
                    elif p_dir < 0 and H[i] >= p_lvl + tick:
                        fill = max(O[i], p_lvl)
                if not np.isnan(fill):
                    pos = p_dir; ent = fill; ent_i = i; best = 0.0; worst = 0.0
                    stp = fill - pos * p_sd if not np.isnan(p_sd) else np.nan
                    tgt = fill + pos * p_td if not np.isnan(p_td) else np.nan
                    ta = p_ta; tdist = p_tdist
                    tr_hoy += 1; p_dir = 0; nuevo = True

        # ---------- 3. gestión de la posición dentro del minuto
        if pos != 0:
            adv = L[i] if pos > 0 else H[i]
            fav = H[i] if pos > 0 else L[i]
            salida = np.nan; razon = 0
            if not nuevo and not np.isnan(stp) and pos * (O[i] - stp) <= 0:
                salida = O[i] - pos * slip; razon = 1          # abrió más allá del stop
            elif not np.isnan(stp) and pos * (adv - stp) <= 0:
                salida = stp - pos * slip; razon = 1
            if np.isnan(salida) and day_stop > 0:
                abierto = pos * (adv - ent) / ent * pv_ref - comm
                if real_hoy + abierto <= -day_stop:
                    nivel = ent * (1 + pos * (-day_stop - real_hoy + comm) / pv_ref)
                    if not nuevo and pos * (O[i] - nivel) <= 0:
                        salida = O[i] - pos * slip          # abrió más allá del stop del día: al precio de apertura
                    else:
                        salida = nivel - pos * slip
                    razon = 6
            # una entrada límite se llena con el precio en contra; si en ese mismo minuto también se toca el
            # objetivo no se sabe qué fue primero: no se cuenta el objetivo en el minuto del llenado (lo peor)
            if np.isnan(salida) and not np.isnan(tgt) and pos * (fav - tgt) >= 0 and not (nuevo and etype == 2):
                if not (nuevo and pos * (O[i] - tgt) >= 0):
                    salida = tgt; razon = 2
            if np.isnan(salida) and day_tgt > 0:
                nivel = ent * (1 + pos * (day_tgt - real_hoy + comm) / pv_ref)
                if pos * (fav - nivel) >= tick:
                    salida = nivel; razon = 7
            if not np.isnan(salida):
                if razon == 1 and ta == ta and best * ent >= ta:
                    razon = 8
                g = pos * (salida - ent) / ent * pv_ref - comm
                e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = salida; pnl[k] = g; why[k] = razon
                mae[k] = min(worst, pos * (adv - ent) / ent); mfe[k] = best; k += 1
                real_hoy += g; pos = 0
                if razon == 6 or razon == 7:
                    dia_bloq = True
            else:
                worst = min(worst, pos * (adv - ent) / ent)
                best = max(best, pos * (fav - ent) / ent)
                # trailing: se activa al ir a favor 'ta' puntos y sigue a 'tdist' puntos del mejor precio
                if not np.isnan(ta) and best * ent >= ta:
                    ns = ent * (1 + pos * best) - pos * tdist
                    if np.isnan(stp) or pos * (ns - stp) > 0:
                        stp = ns
                # fin de la ventana de la sesión: cierre a mercado al cierre del minuto
                if rel >= rel_flat:
                    px = C[i] - pos * slip
                    g = pos * (px - ent) / ent * pv_ref - comm
                    e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = 5
                    mae[k] = worst; mfe[k] = best; k += 1
                    real_hoy += g; pos = 0
                elif maxbars > 0 and i - ent_i + 1 >= maxbars:
                    p_exit = True; p_razon = 4
                elif xsig[i] == 2 or xsig[i] == pos:
                    p_exit = True; p_razon = 3

        if (day_stop > 0 and real_hoy <= -day_stop + 1e-6) or (day_tgt > 0 and real_hoy >= day_tgt - 1e-6):
            dia_bloq = True
            p_dir = 0
        # ---------- 4. nuevas señales al cierre del minuto i (se ejecutan desde i+1)
        if sig[i] != 0 and not dia_bloq and rel >= rel_start and rel <= rel_last and tr_hoy < max_tr_dia:
            if pos == 0 or (pos != 0 and sig[i] == -pos):
                if pos != 0:
                    p_exit = True; p_razon = 9
                p_dir = sig[i]; p_lvl = lvl[i]; p_exp = i + valid
                p_sd = sd[i]; p_td = td[i]; p_ta = tr_act[i]; p_tdist = tr_dist[i]
    return e_i[:k], x_i[:k], dr[:k], e_px[:k], x_px[:k], pnl[:k], why[:k], mae[:k], mfe[:k]


# ---------------------------------------------------------------- motor de varios días
# Igual que correr(), pero la posición NO se cierra al cambiar de sesión: se mantiene hasta su stop, objetivo,
# trailing o salida, y como mucho hasta la hora de cierre de su sesión número max_dias (la de la entrada es la 1).
# Un hueco entre sesiones que salta el stop se llena al precio de apertura (peor caso). La entrada pendiente no
# vence al cambiar de sesión (una señal al cierre del día entra en la apertura de la sesión siguiente).
@nb.njit(cache=True)
def correr_dias(O, H, L, C, mod, tday, sig, lvl, etype, valid, xsig, sd, td, tr_act, tr_dist, maxbars,
                rel_start, rel_last, rel_flat, max_tr_dia, slip0, tick0, pv_ref, comm, day_stop, day_tgt, esc, max_dias):
    n = len(C)
    cap = 16
    for i in range(n):
        if sig[i] != 0:
            cap += 1
    e_i = np.empty(cap, np.int64); x_i = np.empty(cap, np.int64); dr = np.empty(cap, np.int8)
    e_px = np.empty(cap); x_px = np.empty(cap); pnl = np.empty(cap); why = np.empty(cap, np.int8)
    mae = np.empty(cap); mfe = np.empty(cap)
    k = 0
    pos = 0; ent = 0.0; ent_i = 0; stp = np.nan; tgt = np.nan; ta = np.nan; tdist = np.nan
    best = 0.0; worst = 0.0
    p_dir = 0; p_lvl = np.nan; p_exp = 0; p_sd = np.nan; p_td = np.nan; p_ta = np.nan; p_tdist = np.nan
    p_exit = False; p_razon = 3     # razón de la salida pendiente a mercado: 3 regla, 4 tiempo, 9 giro
    dia = -1; tr_hoy = 0; real_hoy = 0.0; dia_bloq = False; ndias = 0

    for i in range(n):
        rel = (mod[i] - 1080) % 1440
        slip = slip0 * esc[i]; tick = tick0 * esc[i]
        # ---------- cambio de sesión: cerrar lo abierto al último precio de la sesión anterior
        if tday[i] != dia:
            # varios días: la posición sigue abierta en la sesión nueva (cuenta un día más); la entrada pendiente
            # sigue viva hasta su validez
            if pos != 0:
                ndias += 1
            dia = tday[i]; tr_hoy = 0; real_hoy = 0.0; dia_bloq = False

        nuevo = False
        # ---------- 1. salida pendiente a mercado (señal de salida, tiempo o giro)
        if pos != 0 and p_exit:
            px = O[i] - pos * slip
            g = pos * (px - ent) / ent * pv_ref - comm
            e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = p_razon
            mae[k] = worst; mfe[k] = best; k += 1
            real_hoy += g; pos = 0
        p_exit = False; p_razon = 3

        # ---------- 2. entrada pendiente
        if pos == 0 and p_dir != 0 and not dia_bloq:
            if i > p_exp:
                p_dir = 0
            else:
                fill = np.nan
                if etype == 0:
                    fill = O[i] + p_dir * slip
                elif etype == 1:
                    if p_dir > 0 and H[i] >= p_lvl:
                        fill = max(O[i], p_lvl) + slip
                    elif p_dir < 0 and L[i] <= p_lvl:
                        fill = min(O[i], p_lvl) - slip
                else:
                    if p_dir > 0 and L[i] <= p_lvl - tick:
                        fill = min(O[i], p_lvl)
                    elif p_dir < 0 and H[i] >= p_lvl + tick:
                        fill = max(O[i], p_lvl)
                if not np.isnan(fill):
                    pos = p_dir; ent = fill; ent_i = i; best = 0.0; worst = 0.0
                    stp = fill - pos * p_sd if not np.isnan(p_sd) else np.nan
                    tgt = fill + pos * p_td if not np.isnan(p_td) else np.nan
                    ta = p_ta; tdist = p_tdist
                    tr_hoy += 1; p_dir = 0; nuevo = True; ndias = 1

        # ---------- 3. gestión de la posición dentro del minuto
        if pos != 0:
            adv = L[i] if pos > 0 else H[i]
            fav = H[i] if pos > 0 else L[i]
            salida = np.nan; razon = 0
            if not nuevo and not np.isnan(stp) and pos * (O[i] - stp) <= 0:
                salida = O[i] - pos * slip; razon = 1          # abrió más allá del stop
            elif not np.isnan(stp) and pos * (adv - stp) <= 0:
                salida = stp - pos * slip; razon = 1
            if np.isnan(salida) and day_stop > 0:
                abierto = pos * (adv - ent) / ent * pv_ref - comm
                if real_hoy + abierto <= -day_stop:
                    nivel = ent * (1 + pos * (-day_stop - real_hoy + comm) / pv_ref)
                    if not nuevo and pos * (O[i] - nivel) <= 0:
                        salida = O[i] - pos * slip          # abrió más allá del stop del día: al precio de apertura
                    else:
                        salida = nivel - pos * slip
                    razon = 6
            # una entrada límite se llena con el precio en contra; si en ese mismo minuto también se toca el
            # objetivo no se sabe qué fue primero: no se cuenta el objetivo en el minuto del llenado (lo peor)
            if np.isnan(salida) and not np.isnan(tgt) and pos * (fav - tgt) >= 0 and not (nuevo and etype == 2):
                if not (nuevo and pos * (O[i] - tgt) >= 0):
                    salida = tgt; razon = 2
            if np.isnan(salida) and day_tgt > 0:
                nivel = ent * (1 + pos * (day_tgt - real_hoy + comm) / pv_ref)
                if pos * (fav - nivel) >= tick:
                    salida = nivel; razon = 7
            if not np.isnan(salida):
                if razon == 1 and ta == ta and best * ent >= ta:
                    razon = 8
                g = pos * (salida - ent) / ent * pv_ref - comm
                e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = salida; pnl[k] = g; why[k] = razon
                mae[k] = min(worst, pos * (adv - ent) / ent); mfe[k] = best; k += 1
                real_hoy += g; pos = 0
                if razon == 6 or razon == 7:
                    dia_bloq = True
            else:
                worst = min(worst, pos * (adv - ent) / ent)
                best = max(best, pos * (fav - ent) / ent)
                # trailing: se activa al ir a favor 'ta' puntos y sigue a 'tdist' puntos del mejor precio
                if not np.isnan(ta) and best * ent >= ta:
                    ns = ent * (1 + pos * best) - pos * tdist
                    if np.isnan(stp) or pos * (ns - stp) > 0:
                        stp = ns
                # último día permitido: cierre a mercado a la hora de cierre de la sesión
                if ndias >= max_dias and rel >= rel_flat:
                    px = C[i] - pos * slip
                    g = pos * (px - ent) / ent * pv_ref - comm
                    e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = 5
                    mae[k] = worst; mfe[k] = best; k += 1
                    real_hoy += g; pos = 0
                elif maxbars > 0 and i - ent_i + 1 >= maxbars:
                    p_exit = True; p_razon = 4
                elif xsig[i] == 2 or xsig[i] == pos:
                    p_exit = True; p_razon = 3

        if (day_stop > 0 and real_hoy <= -day_stop + 1e-6) or (day_tgt > 0 and real_hoy >= day_tgt - 1e-6):
            dia_bloq = True
            p_dir = 0
        # ---------- 4. nuevas señales al cierre del minuto i (se ejecutan desde i+1)
        if sig[i] != 0 and not dia_bloq and rel >= rel_start and rel <= rel_last and tr_hoy < max_tr_dia:
            if pos == 0 or (pos != 0 and sig[i] == -pos):
                if pos != 0:
                    p_exit = True; p_razon = 9
                p_dir = sig[i]; p_lvl = lvl[i]; p_exp = i + valid
                p_sd = sd[i]; p_td = td[i]; p_ta = tr_act[i]; p_tdist = tr_dist[i]
    return e_i[:k], x_i[:k], dr[:k], e_px[:k], x_px[:k], pnl[:k], why[:k], mae[:k], mfe[:k]


# ---------------------------------------------------------------- motor con gestión de la posición
# Se usa SOLO si la estrategia trae la clave "gestion" (parciales, proteger, acercar el objetivo, sumar en
# contra o a favor, pausa tras pérdidas). Sin ella corre correr(), que no se tocó. Con todo en neutro da
# operación por operación lo mismo que correr() (tests/test_gestion.py).
#
# Reglas dentro del minuto, siempre la peor:
#   * Si se tocan el stop y cualquier cosa a favor (parcial, suma, objetivo), gana el stop.
#   * Si en un minuto se llena una suma en contra y también se toca el objetivo, el objetivo cierra solo lo
#     que ya había: no se cuenta la suma como ganadora.
#   * Si el stop sube en un minuto (proteger o sumar a favor) y el mismo minuto también tocó el stop nuevo,
#     se cuenta como tocado.
#   * Cada parte paga su comisión; las sumas a favor y toda salida a mercado o por stop pagan deslizamiento.
# El resultado es por UNIDAD: el riesgo de 1 micro con una sola entrada. Ver gestion.lote() para saber
# cuántos micros reales hacen falta.
RAZONES[10] = "protegido"


@nb.njit(cache=True)
def _cerrar(pos, px, lp, lq, nl, hecho, pv, comm):
    g = hecho
    for z in range(nl):
        g += lq[z] * (pos * (px - lp[z]) / lp[z] * pv - comm)
    return g


@nb.njit(cache=True)
def _subir_stop(pos, lp, lq, nl, q0, R, stp, modo):
    """modo 1: el riesgo total no pasa del inicial. 2: al precio promedio. 3: la última suma menos R, con el tope de 1."""
    if modo == 0:
        return stp
    Q = 0.0; s = 0.0
    for z in range(nl):
        Q += lq[z]; s += lq[z] * lp[z]
    prom = s / Q
    nv = prom - pos * q0 * R / Q
    if modo == 2:
        nv = prom
    if modo == 3:
        u = lp[nl - 1] - pos * R
        if pos * (u - nv) > 0:
            nv = u
    return nv if (np.isnan(stp) or pos * (nv - stp) > 0) else stp


@nb.njit(cache=True)
def correr_gestion(O, H, L, C, mod, tday, sig, lvl, etype, valid, xsig, sd, td, tr_act, tr_dist, maxbars,
                   rel_start, rel_last, rel_flat, max_tr_dia, slip0, tick0, pv_ref, comm, day_stop, day_tgt, esc,
                   fb, par_r, par_f, pro_r, pro_a, ac_min, ac_r, s_modo, s_f, s_q, s_q0, s_stop, pau_n, pau_ses, pau_tam):
    n = len(C)
    cap = 16
    for i in range(n):
        if sig[i] != 0:
            cap += 1
    e_i = np.empty(cap, np.int64); x_i = np.empty(cap, np.int64); dr = np.empty(cap, np.int8)
    e_px = np.empty(cap); x_px = np.empty(cap); pnl = np.empty(cap); why = np.empty(cap, np.int8)
    mae = np.empty(cap); mfe = np.empty(cap)
    k = 0
    m = len(s_f); np_ = len(par_r)
    lp = np.empty(m + 1); lq = np.empty(m + 1); nl = 0; hecho = 0.0; n_par = 0; q0 = 0.0
    R = np.nan; wusd = 0.0; busd = 0.0; prot = False; prot_hecho = False; pend = False; ult = 0.0
    pos = 0; ent = 0.0; ent_i = 0; stp = np.nan; tgt = np.nan; ta = np.nan; tdist = np.nan; best = 0.0
    p_dir = 0; p_lvl = np.nan; p_exp = 0; p_sd = np.nan; p_td = np.nan; p_ta = np.nan; p_tdist = np.nan
    p_exit = False; p_razon = 3
    dia = -1; tr_hoy = 0; real_hoy = 0.0; dia_bloq = False
    perd = 0; saltar = 0        # pérdidas seguidas y sesiones que faltan por saltar

    for i in range(n):
        rel = (mod[i] - 1080) % 1440
        slip = slip0 * esc[i]; tick = tick0 * esc[i]
        cerro = False; g = 0.0; px = 0.0; rz = 0; ix = i
        if tday[i] != dia:
            if pos != 0 and i > 0:
                px = C[i - 1] - pos * slip0 * esc[i - 1]
                g = _cerrar(pos, px, lp, lq, nl, hecho, pv_ref, comm); rz = 5; ix = i - 1; cerro = True
            dia_nueva = True
        else:
            dia_nueva = False
            if pos != 0 and p_exit:
                px = O[i] - pos * slip
                g = _cerrar(pos, px, lp, lq, nl, hecho, pv_ref, comm); rz = p_razon; cerro = True
        if cerro:
            e_i[k] = ent_i; x_i[k] = ix; dr[k] = pos; e_px[k] = ent; x_px[k] = px; pnl[k] = g; why[k] = rz
            mae[k] = min(wusd, g) / pv_ref; mfe[k] = max(busd, g) / pv_ref; k += 1
            real_hoy += g; pos = 0
            perd = perd + 1 if g < 0 else 0
            if pau_n > 0 and perd >= pau_n and pau_tam >= 1.0:
                if pau_ses > 0:
                    saltar = pau_ses
                dia_bloq = True; perd = 0
        if dia_nueva:
            if dia != -1 and saltar > 0:
                dia_bloq = True; saltar -= 1
            else:
                dia_bloq = False
            dia = tday[i]; tr_hoy = 0; real_hoy = 0.0; p_dir = 0
        p_exit = False; p_razon = 3
        if dia_bloq:
            p_dir = 0
        nuevo = False
        # ---------- entrada pendiente
        if pos == 0 and p_dir != 0:
            if i > p_exp or rel >= rel_flat:
                p_dir = 0
            else:
                fill = np.nan
                if etype == 0:
                    fill = O[i] + p_dir * slip
                elif etype == 1:
                    if p_dir > 0 and H[i] >= p_lvl:
                        fill = max(O[i], p_lvl) + slip
                    elif p_dir < 0 and L[i] <= p_lvl:
                        fill = min(O[i], p_lvl) - slip
                else:
                    if p_dir > 0 and L[i] <= p_lvl - tick:
                        fill = min(O[i], p_lvl)
                    elif p_dir < 0 and H[i] >= p_lvl + tick:
                        fill = max(O[i], p_lvl)
                if not np.isnan(fill):
                    pos = p_dir; ent = fill; ent_i = i; best = 0.0; R = p_sd
                    stp = fill - pos * p_sd if not np.isnan(p_sd) else np.nan
                    tgt = fill + pos * p_td if not np.isnan(p_td) else np.nan
                    ta = p_ta; tdist = p_tdist
                    tr_hoy += 1; p_dir = 0; nuevo = True
                    q0 = s_q0 * (pau_tam if (pau_n > 0 and pau_tam < 1.0 and perd >= pau_n) else 1.0)
                    lp[0] = fill; lq[0] = q0; nl = 1; hecho = 0.0; n_par = 0; prot = False; prot_hecho = False
                    pend = False; ult = fill
                    wusd = -q0 * comm; busd = -q0 * comm

        # ---------- gestión dentro del minuto
        if pos != 0:
            adv = L[i] if pos > 0 else H[i]
            fav = H[i] if pos > 0 else L[i]
            salida = np.nan; razon = 0
            Rq = q0 / s_q0 if s_q0 > 0 else 1.0        # tamaño de esta operación (1 o el reducido)
            if pend and not nuevo and nl - 1 < m and n_par == 0:   # suma a favor pedida al cierre de la vela
                pf = O[i] + pos * slip
                lp[nl] = pf; lq[nl] = s_q[nl - 1] * q0; nl += 1; ult = pf
                s2 = _subir_stop(pos, lp, lq, nl, q0, R, stp, s_stop)
                if s2 != stp:
                    stp = s2; prot = True
            pend = False
            if not nuevo and not np.isnan(stp) and pos * (O[i] - stp) <= 0:
                salida = O[i] - pos * slip; razon = 1
            else:
                toca = not np.isnan(stp) and pos * (adv - stp) <= 0
                obj = not np.isnan(tgt) and pos * (fav - tgt) >= 0 and not (nuevo and etype == 2) \
                    and not (nuevo and pos * (O[i] - tgt) >= 0)
                # sumas en contra: límites entre la entrada y el stop
                if s_modo == 1 and rel <= rel_last and (toca or not obj):
                    while nl - 1 < m:
                        a = ent - pos * s_f[nl - 1] * R
                        if pos * (adv - a) <= -tick:
                            pf = O[i] if (not nuevo and pos * (O[i] - a) < 0) else a
                            lp[nl] = pf; lq[nl] = s_q[nl - 1] * q0; nl += 1; ult = pf
                        else:
                            break
                if toca:
                    salida = stp - pos * slip; razon = 1
            gw = _cerrar(pos, adv, lp, lq, nl, hecho, pv_ref, comm)
            if np.isnan(salida) and day_stop > 0 and real_hoy + gw <= -day_stop:
                Q = 0.0; A = 0.0
                for z in range(nl):
                    Q += lq[z]; A += lq[z] / lp[z]
                nivel = (Q + pos * (-day_stop - real_hoy - hecho + Q * comm) / pv_ref) / A
                salida = (O[i] if (not nuevo and pos * (O[i] - nivel) <= 0) else nivel) - pos * slip
                razon = 6
            if np.isnan(salida) and not (nuevo and etype == 2):
                s0 = stp
                while n_par < np_:                     # parciales: límites a favor
                    a = ent + pos * par_r[n_par] * R
                    # un parcial más lejos que el objetivo no llega a existir: el objetivo ya cerró todo
                    if pos * (fav - a) >= 0 and not (nuevo and pos * (O[i] - a) >= 0) and (np.isnan(tgt) or pos * (tgt - a) > 0):
                        f = par_f[n_par]
                        for z in range(nl):
                            hecho += f * lq[z] * (pos * (a - lp[z]) / lp[z] * pv_ref - comm)
                            lq[z] *= 1 - f
                        n_par += 1
                    else:
                        break
                if s_modo == 2 and rel <= rel_last and n_par == 0:      # sumas a favor: órdenes stop
                    while nl - 1 < m:
                        a = ent + pos * s_f[nl - 1] * R
                        if pos * (fav - a) >= 0 and (np.isnan(tgt) or pos * (tgt - a) > 0):
                            pf = (O[i] if pos * (O[i] - a) > 0 else a) + pos * slip
                            lp[nl] = pf; lq[nl] = s_q[nl - 1] * q0; nl += 1; ult = pf
                            stp = _subir_stop(pos, lp, lq, nl, q0, R, stp, s_stop)
                        else:
                            break
                if pro_r > 0 and not prot_hecho and pos * (fav - (ent + pos * pro_r * R)) >= 0:
                    ns = ent + pos * pro_a * R
                    if np.isnan(stp) or pos * (ns - stp) > 0:
                        stp = ns
                    prot_hecho = True
                if stp != s0 and not (np.isnan(stp) and np.isnan(s0)):
                    prot = True
                    if pos * (adv - stp) <= 0:         # el mismo minuto también tocó el stop nuevo: lo peor
                        salida = stp - pos * slip; razon = 10
            if np.isnan(salida) and not np.isnan(tgt) and pos * (fav - tgt) >= 0 and not (nuevo and etype == 2):
                if not (nuevo and pos * (O[i] - tgt) >= 0):
                    salida = tgt; razon = 2
            if np.isnan(salida) and day_tgt > 0:
                Q = 0.0; A = 0.0
                for z in range(nl):
                    Q += lq[z]; A += lq[z] / lp[z]
                nivel = (Q + pos * (day_tgt - real_hoy - hecho + Q * comm) / pv_ref) / A
                if pos * (fav - nivel) >= tick:
                    salida = nivel; razon = 7
            if not np.isnan(salida):
                if razon == 1 and prot:
                    razon = 10
                if razon == 1 and ta == ta and best * ent >= ta:
                    razon = 8
            else:
                gb = _cerrar(pos, fav, lp, lq, nl, hecho, pv_ref, comm)
                wusd = min(wusd, gw); busd = max(busd, gb)
                best = max(best, pos * (fav - ent) / ent)
                if not np.isnan(ta) and best * ent >= ta:
                    ns = ent * (1 + pos * best) - pos * tdist
                    if np.isnan(stp) or pos * (ns - stp) > 0:
                        stp = ns
                if ac_min > 0 and i - ent_i + 1 >= ac_min:          # acercar el objetivo con el tiempo
                    a = ent + pos * ac_r * R
                    if np.isnan(tgt) or pos * (tgt - a) > 0:
                        tgt = a
                if rel >= rel_flat:
                    salida = C[i] - pos * slip; razon = 5
                elif maxbars > 0 and i - ent_i + 1 >= maxbars:
                    p_exit = True; p_razon = 4
                elif xsig[i] == 2 or xsig[i] == pos:
                    p_exit = True; p_razon = 3
                elif s_modo == 3 and fb[i] and nl - 1 < m and n_par == 0 and rel <= rel_last and pos * (C[i] - ult) >= s_f[nl - 1] * R:
                    pend = True
            if not np.isnan(salida):
                g = _cerrar(pos, salida, lp, lq, nl, hecho, pv_ref, comm)
                e_i[k] = ent_i; x_i[k] = i; dr[k] = pos; e_px[k] = ent; x_px[k] = salida; pnl[k] = g; why[k] = razon
                mae[k] = min(wusd, gw, g) / pv_ref; mfe[k] = max(busd, g) / pv_ref; k += 1
                real_hoy += g; pos = 0
                perd = perd + 1 if g < 0 else 0
                if razon == 6 or razon == 7:
                    dia_bloq = True
                if pau_n > 0 and perd >= pau_n and pau_tam >= 1.0:
                    saltar = pau_ses; dia_bloq = True; perd = 0

        if (day_stop > 0 and real_hoy <= -day_stop + 1e-6) or (day_tgt > 0 and real_hoy >= day_tgt - 1e-6):
            dia_bloq = True
            p_dir = 0
        # ---------- nuevas señales
        if sig[i] != 0 and not dia_bloq and rel >= rel_start and rel <= rel_last and tr_hoy < max_tr_dia:
            if pos == 0 or (pos != 0 and sig[i] == -pos):
                if pos != 0:
                    p_exit = True; p_razon = 9
                p_dir = sig[i]; p_lvl = lvl[i]; p_exp = i + valid
                p_sd = sd[i]; p_td = td[i]; p_ta = tr_act[i]; p_tdist = tr_dist[i]
    return e_i[:k], x_i[:k], dr[:k], e_px[:k], x_px[:k], pnl[:k], why[:k], mae[:k], mfe[:k]
