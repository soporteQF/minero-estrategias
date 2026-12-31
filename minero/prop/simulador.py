"""Simulador de evaluación y cuenta fondeada con las reglas de cada prop firm.

Entrada: el historial de operaciones de una estrategia con 1 micro (sale del motor, minuto a minuto) y una
regla de reglas/. Salida: probabilidad de pasar, sesiones para pasar, probabilidad de quemar la cuenta,
probabilidad de cobrar, lo cobrado esperado y el valor esperado por cuenta comprada.

Cómo se simula (Monte Carlo):
  * Se arman caminos de sesiones remuestreando bloques de 5 sesiones reales (así se conservan rachas).
  * Cada sesión trae sus operaciones reales con su PnL, su peor punto (MAE) y su mejor punto (MFE) en USD.
  * Con N micros todo se multiplica por N. El escalado de la firma puede bajar N según el saldo.
  * Dentro del día, antes de sumar cada operación se mira su peor punto: si el saldo con ese flotante toca
    el piso del drawdown, la cuenta se quema (las firmas cuentan el flotante). Si toca la pérdida diaria de
    la firma, se pausa el día (o se quema, si la regla es de falla, como FTMO). Lo mismo para el stop diario
    propio. Si el mejor punto alcanza la meta diaria propia, se cierra el día en la meta.
  * Orden dentro de una operación: primero el peor punto y después el mejor (lo conservador).
  * Al cierre se actualiza el drawdown de fin de día y su bloqueo.

Limitación conocida: con el historial por operación no se conoce el camino exacto del precio dentro de cada
operación, por eso se usa la regla conservadora de arriba.
"""
import math
import numpy as np
import numba as nb
from . import reglas as R

# índices del vector de reglas P
OBJ, DD, DDT, LOCK, DIA, DIAT, CONS, DMIN, DVAL, CMAX, SMAX = range(11)
PDIAS, PMINDIA, PMIN, PMAX, PPCT, REP, MAXP, SALDO, COLCHON, CICLO, TRAS, CICLOPOS, OBJ1, TODO = range(11, 25)
NP = 25


@nb.njit(cache=True)
def _tope(bal, umbrales, valores, defecto):
    v = defecto
    for i in range(len(umbrales)):
        if bal >= umbrales[i]:
            v = valores[i]
    return v


@nb.njit(cache=True)
def correr(pnl, mae, mfe, d0, d1, caminos, inicio, P, esc_u, esc_m, dll_u, dll_m, n, stop_d, meta_d, fondeada):
    """Corre una fase para todos los caminos. Devuelve por camino:
    codigo (0 sin terminar, 1 pasa o llega al máximo de pagos, 2 quemada), índice final, sesiones,
    cobrado (ya con el reparto), número de pagos y saldo final."""
    K, L = caminos.shape
    cod = np.zeros(K, np.int8); fin = np.zeros(K, np.int64); ses = np.zeros(K, np.int64)
    pag = np.zeros(K); npg = np.zeros(K, np.int64); bfin = np.zeros(K)
    dd = P[DD]; lock = P[LOCK]; tiene_lock = not np.isnan(lock)
    for k in range(K):
        bal = 0.0; piso = -dd; pico = 0.0; pico_i = 0.0; mejor = 0.0; dias = 0; s = 0; c = 0
        lk = lock; tl = tiene_lock
        gan = 0; mejor_c = 0.0; ses_c = 0; bal_ult = 0.0; cobrado = 0.0; np_ = 0
        j = inicio[k]
        while j < L:
            h = caminos[k, j]
            ne = n
            if P[CMAX] > 0 and ne > P[CMAX]:
                ne = P[CMAX]
            if len(esc_u) > 0:
                t = _tope(bal, esc_u, esc_m, esc_m[0])
                if ne > t:
                    ne = t
            dl = P[DIA]
            if len(dll_u) > 0:
                dl = _tope(bal, dll_u, dll_m, dll_m[0])
            r = 0.0; parado = False; quemada = False
            for t in range(d0[h], d1[h]):
                if parado:
                    break
                lo = r + ne * mae[t]
                hi = r + ne * mfe[t]
                if bal + lo <= piso:
                    quemada = True; break
                if dl > 0 and lo <= -dl:
                    if P[DIAT] == 1:
                        quemada = True; break
                    r = -dl; parado = True; continue
                if stop_d > 0 and lo <= -stop_d:
                    r = -stop_d; parado = True; continue
                if P[DDT] == 2:
                    pico_i = max(pico_i, bal + hi)
                    nv = pico_i - dd
                    if tl and nv > lk:
                        nv = lk
                    piso = max(piso, nv)
                if meta_d > 0 and hi >= meta_d:
                    r = meta_d; parado = True; continue
                r += ne * pnl[t]
            s += 1
            if quemada:
                cod[k] = 2; break
            bal += r
            if bal <= piso:
                cod[k] = 2; break
            if P[DDT] == 1:
                pico = max(pico, bal)
                nv = pico - dd
                if tl and nv > lk:
                    nv = lk
                piso = max(piso, nv)
            elif P[DDT] == 2:
                pico_i = max(pico_i, bal)
            if d1[h] > d0[h]:
                if P[DVAL] <= 0 or r >= P[DVAL]:
                    dias += 1
            mejor = max(mejor, r)
            j += 1
            if not fondeada:
                if bal >= P[OBJ] and dias >= P[DMIN] and (P[CONS] <= 0 or mejor <= P[CONS] * bal):
                    cod[k] = 1; break
            else:
                ses_c += 1
                if P[PMINDIA] > 0:
                    if r >= P[PMINDIA]:
                        gan += 1
                elif r > 0:
                    gan += 1
                mejor_c = max(mejor_c, r)
                ok = (ses_c >= P[CICLO]) if P[CICLO] > 0 else (gan >= P[PDIAS])
                cyc = bal - bal_ult
                ok = ok and bal >= P[SALDO] and bal > 0
                if P[OBJ1] > 0 and np_ == 0 and bal < P[OBJ1]:
                    ok = False
                if P[CONS] > 0 and (cyc <= 0 or mejor_c > P[CONS] * cyc):
                    ok = False
                if P[CICLOPOS] > 0 and cyc <= 0:
                    ok = False
                if ok:
                    a = bal
                    if P[TODO] <= 0 and P[PPCT] > 0:
                        a = P[PPCT] * bal
                    a = min(a, P[PMAX])
                    if P[COLCHON] > 0:
                        a = min(a, bal - P[COLCHON])
                    if a > 0 and a >= P[PMIN]:
                        cobrado += a * P[REP]; bal -= a; np_ += 1
                        gan = 0; mejor_c = 0.0; ses_c = 0; bal_ult = bal
                        if P[TRAS] == 1 and tl:
                            piso = max(piso, lk)
                        elif P[TRAS] == 2:
                            piso = max(piso, 0.0); lk = 0.0; tl = True
                        if P[MAXP] > 0 and np_ >= P[MAXP]:
                            cod[k] = 1; break
            if s >= P[SMAX]:
                break
        fin[k] = j; ses[k] = s; pag[k] = cobrado; npg[k] = np_; bfin[k] = bal
    return cod, fin, ses, pag, npg, bfin


# ---------------------------------------------------------------- de la regla JSON al vector
def vector(fase: dict, pago: dict | None, ses_max: int) -> tuple:
    P = np.zeros(NP)
    P[OBJ] = fase.get("objetivo") or 0
    P[DD] = fase["drawdown"]["monto"]
    P[DDT] = R.TIPOS_DD[fase["drawdown"]["tipo"]]
    lk = fase["drawdown"].get("lock_ganancia")
    P[LOCK] = np.nan if lk is None else lk
    pdia = fase.get("perdida_diaria")
    dll_u = np.zeros(0); dll_m = np.zeros(0)
    if pdia and not pdia.get("opcional"):
        P[DIA] = pdia["monto"]; P[DIAT] = R.TIPOS_DIARIA[pdia["tipo"]]
        if pdia.get("niveles"):
            dll_u = np.array([x[0] for x in pdia["niveles"]], float)
            dll_m = np.array([x[1] for x in pdia["niveles"]], float)
    P[DMIN] = fase.get("dias_min") or 0
    P[DVAL] = fase.get("dia_valido_min") or 0
    P[CMAX] = fase.get("contratos_max_micro") or 0
    P[SMAX] = ses_max
    esc = fase.get("escalado")
    esc_u = np.array([x[0] for x in esc], float) if esc else np.zeros(0)
    esc_m = np.array([x[1] for x in esc], float) if esc else np.zeros(0)
    if pago is None:
        P[CONS] = fase.get("consistencia") or 0
    else:
        P[CONS] = pago.get("consistencia") or 0
        P[PDIAS] = pago.get("dias_ganadores") or 0
        P[PMINDIA] = pago.get("min_dia") or 0
        P[PMIN] = pago.get("min") or 0
        P[PMAX] = pago["max"] if pago.get("max") else np.inf
        P[PPCT] = pago.get("pct_beneficio") or 0
        P[REP] = pago["reparto"]
        P[MAXP] = pago.get("max_pagos") or 0
        P[SALDO] = pago.get("saldo_min") or 0
        P[COLCHON] = pago.get("colchon") or 0
        P[CICLO] = pago.get("ciclo_sesiones") or 0
        P[TRAS] = R.TRAS_PAGO[pago.get("tras_pago", "nada")]
        P[CICLOPOS] = 1 if pago.get("ciclo_neto_positivo") else 0
        P[OBJ1] = pago.get("objetivo_primer_pago") or 0
        P[TODO] = 1 if pago.get("retira_todo") else 0
    return P, esc_u, esc_m, dll_u, dll_m


# ---------------------------------------------------------------- historial y caminos
class Historial:
    """Operaciones de 1 micro agrupadas por sesión (incluye sesiones sin operar)."""

    def __init__(self, tr, dias, comm=1.5):
        """comm: comisión de ida y vuelta por micro. Si tr trae las columnas 'comm' y 'pv_ref' (una cartera
        con mercados distintos), se usan las de cada operación en vez de un solo valor para todas."""
        self.lote = dict(micros=1, micros_max=1, unidades=1.0)     # ver gestion.lote()
        tr = tr.sort_values(["tday", "entrada"], kind="stable")
        if "mae_usd" in tr and "mfe_usd" in tr:
            comm = 0.0; pv_ref = 0.0; self.pv_ref = 0.0
        elif "comm" in tr and "pv_ref" in tr:
            comm = tr["comm"].to_numpy(float)
            pv_ref = tr["pv_ref"].to_numpy(float)
            self.pv_ref = float(np.median(pv_ref)) if len(pv_ref) else 0.0
        else:
            den = tr["dir"] * (tr["px_sal"] - tr["px_ent"]) / tr["px_ent"]
            ok = den.abs() > 1e-9
            pv_ref = float(np.median(((tr["pnl"] + comm) / den)[ok])) if ok.any() else 0.0
            self.pv_ref = pv_ref
        self.pnl = tr["pnl"].to_numpy(float)
        if "mae_usd" in tr and "mfe_usd" in tr:     # ya en USD (operaciones simultáneas juntadas, ver simultaneas.py)
            self.mae = np.minimum(tr["mae_usd"].to_numpy(float), self.pnl)
            self.mfe = np.maximum(tr["mfe_usd"].to_numpy(float), self.pnl)
        else:
            self.mae = np.minimum(tr["mae"].to_numpy(float) * pv_ref - comm, self.pnl)
            self.mfe = np.maximum(tr["mfe"].to_numpy(float) * pv_ref - comm, self.pnl)
        self.dias = np.asarray(dias)
        td = tr["tday"].to_numpy()
        self.d0 = np.searchsorted(td, self.dias, "left").astype(np.int64)
        self.d1 = np.searchsorted(td, self.dias, "right").astype(np.int64)

    def indices(self, a=None, b=None):
        m = np.ones(len(self.dias), bool)
        if a is not None:
            m &= self.dias >= a
        if b is not None:
            m &= self.dias <= b
        return np.flatnonzero(m)


def caminos(pool, K, L, bloque=5, seed=1):
    rng = np.random.default_rng(seed)
    nb_ = L // bloque + 1
    st = rng.integers(0, len(pool) - bloque, size=(K, nb_))
    idx = (st[:, :, None] + np.arange(bloque)[None, None, :]).reshape(K, -1)[:, :L]
    return pool[idx].astype(np.int64)


def _tope_unidades(h, P, esc_m):
    """Los topes de contratos de la firma cuentan micros reales; el simulador cuenta unidades del motor."""
    f = h.lote["micros_max"] / h.lote["unidades"]
    if f == 1:
        return P, esc_m
    P = P.copy(); P[CMAX] /= f
    return P, esc_m / f


# ---------------------------------------------------------------- simulación completa
def simular(h: Historial, regla: dict, g_eval: dict, g_fond: dict | None, C, ses_eval=120, ses_fond=250):
    """g_eval / g_fond: {'micros': n, 'stop_dia': usd, 'meta_dia': usd}. C: matriz de caminos."""
    K = C.shape[0]
    inicio = np.zeros(K, np.int64)
    vivos = np.ones(K, bool); ses_tot = np.zeros(K, np.int64); quema = np.zeros(K, bool)
    for fase in regla["fases"]:
        P, eu, em, du, dm = vector(fase, None, ses_eval)
        P, em = _tope_unidades(h, P, em)
        cod, fin, ses, _, _, _ = correr(h.pnl, h.mae, h.mfe, h.d0, h.d1, C, inicio, P, eu, em, du, dm,
                                        float(g_eval["micros"]), float(g_eval.get("stop_dia", 0)),
                                        float(g_eval.get("meta_dia", 0)), False)
        ses_tot += np.where(vivos, ses, 0)
        quema |= vivos & (cod == 2)
        vivos &= cod == 1
        inicio = fin
    pasa = vivos
    out = dict(pasa_pct=100 * pasa.mean(), quema_eval_pct=100 * quema.mean(),
               sin_terminar_pct=100 * (~pasa & ~quema).mean(),
               ses_pasar_med=float(np.median(ses_tot[pasa])) if pasa.any() else math.nan,
               ses_intento_med=float(ses_tot.mean()))
    pagado = np.zeros(K); npagos = np.zeros(K, np.int64); quema_f = np.zeros(K, bool)
    if regla.get("fondeada") and g_fond is not None and pasa.any():
        f = regla["fondeada"]
        P, eu, em, du, dm = vector(f, f["pago"], ses_fond)
        P, em = _tope_unidades(h, P, em)
        cod, fin, ses, pag, npg, bfin = correr(h.pnl, h.mae, h.mfe, h.d0, h.d1, C, inicio, P, eu, em, du, dm,
                                               float(g_fond["micros"]), float(g_fond.get("stop_dia", 0)),
                                               float(g_fond.get("meta_dia", 0)), True)
        pagado = np.where(pasa, pag, 0.0); npagos = np.where(pasa, npg, 0); quema_f = pasa & (cod == 2)
        out.update(cobra_pct=100 * (npagos > 0).mean(), cobra_si_pasa_pct=100 * (npagos[pasa] > 0).mean(),
                   pagado_medio=float(pagado.mean()), pagado_si_pasa=float(pagado[pasa].mean()),
                   pagos_si_pasa=float(npagos[pasa].mean()), quema_fondeada_si_pasa_pct=100 * quema_f[pasa].mean())
    # costos
    pr = regla.get("precio") or {}
    precio = pr.get("evaluacion"); act = pr.get("activacion") or 0
    if precio is not None:
        meses = np.ceil(np.maximum(ses_tot, 1) / 21) if pr.get("periodo") == "mensual" else np.ones(K)
        costo = precio * meses + np.where(pasa, act, 0)
        if pr.get("reembolso_con_primer_pago"):
            costo = costo - np.where(npagos > 0, precio, 0)
        out.update(costo_medio=float(costo.mean()), valor_esperado=float((pagado - costo).mean()))
    else:
        out.update(costo_medio=None, valor_esperado=None)
    out["precio_equilibrio"] = float(pagado.mean())  # lo máximo que vale la pena pagar por intento (sin activación)
    return out
