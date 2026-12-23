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
