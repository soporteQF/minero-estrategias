"""Seguimiento en papel y detección de deterioro.

Cada estrategia guarda una "banda" esperada, calculada con su historia validada (remuestreo por
bloques de días): para cada número de sesiones k, el resultado acumulado típico (p50), el malo (p5)
y la caída máxima que solo empeora en el 5 % de los caminos. Cada noche se compara lo que la
estrategia hizo en papel desde su alta contra esa banda.
"""
import numpy as np
import pandas as pd
from .strategy import backtest
from .metrics import diario
from .validate import sesiones, recorte

HORIZONTE = 250


def banda(dias_pnl: np.ndarray, caminos=3000, bloque=5, seed=21):
    rng = np.random.default_rng(seed)
    n = len(dias_pnl)
    acum = np.empty((caminos, HORIZONTE)); dd = np.empty((caminos, HORIZONTE))
    for j in range(caminos):
        st = rng.integers(0, n - bloque, size=HORIZONTE // bloque + 1)
        x = np.concatenate([dias_pnl[i:i + bloque] for i in st])[:HORIZONTE]
        eq = np.cumsum(x)
        acum[j] = eq
        dd[j] = np.minimum.accumulate(eq - np.maximum.accumulate(np.r_[0.0, eq])[1:])
    return dict(p1=np.percentile(acum, 1, axis=0).round(1).tolist(),
                p5=np.percentile(acum, 5, axis=0).round(1).tolist(),
                p25=np.percentile(acum, 25, axis=0).round(1).tolist(),
                p50=np.percentile(acum, 50, axis=0).round(1).tolist(),
                dd_p95=np.percentile(dd, 5, axis=0).round(1).tolist(),
                dd_p99=np.percentile(dd, 1, axis=0).round(1).tolist())


def banda_de(spec, perfil, hasta_tday):
    sym = spec.get("simbolo", "NQ")
    tr = backtest(spec, perfil=perfil)
    d = diario(recorte(tr, 20170101, hasta_tday), sesiones(sym, 20170101, hasta_tday))
    return banda(d.values)


def seguir(spec, perfil, alta_tday):
    """Operaciones en papel desde alta_tday (incluido) hasta el último dato. Devuelve (dias, trades)."""
    sym = spec.get("simbolo", "NQ")
    tr = backtest(spec, perfil=perfil)
    tr = tr[tr.tday >= alta_tday]
    ses = sesiones(sym, alta_tday, 20991231)
    d = diario(tr, ses)
    ops = tr.groupby("tday").size().reindex(ses, fill_value=0)
    return [(int(t), float(d[t]), int(ops[t])) for t in ses], tr


def diagnostico(dias, b, min_ses=10, ses_viva=20):
    """Compara el papel con la banda. Devuelve (estado_sugerido, texto).
    Retiro: peor que el 1 % de los caminos simulados (acumulado o caída). Entre el 1 % y el 5 % es solo
    una alerta: revisar cada día no debe retirar estrategias sanas por mala suerte."""
    k = len(dias)
    if k == 0:
        return None, "sin sesiones en papel todavía"
    pnl = np.array([p for _, p, _ in dias])
    eq = np.cumsum(pnl)
    dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
    i = min(k, HORIZONTE) - 1
    acum = float(eq[-1])
    txt = (f"{k} sesiones en papel: acumulado {acum:.0f} USD (esperado {b['p50'][i]:.0f}, malo {b['p5'][i]:.0f}); "
           f"caída {dd:.0f} (límite {b['dd_p95'][i]:.0f})")
    if k >= min_ses and (acum < b["p1"][i] or dd < b["dd_p99"][i]):
        return "retirada", "deterioro: " + txt + f"; límites de retiro {b['p1'][i]:.0f} y {b['dd_p99'][i]:.0f}"
    if acum < b["p5"][i] or dd < b["dd_p95"][i]:
        return "alerta", "ALERTA, peor de lo esperado: " + txt
    if k >= ses_viva and acum >= b["p25"][i]:
        return "viva", "incubación superada: " + txt
    return None, txt


# ---------------------------------------------------------------- confirmación estadística (prueba secuencial)
def expectativa(spec, perfil, alta_tday):
    """Lo que prometía la historia antes del alta: P&L medio y desvío por sesión, y operaciones por sesión."""
    sym = spec.get("simbolo", "NQ")
    tr = recorte(backtest(spec, perfil=perfil), 20170101, alta_tday - 1)
    ses = sesiones(sym, 20170101, alta_tday - 1)
    d = diario(tr, ses).values
    return dict(mu=float(d.mean()), sd=float(d.std(ddof=1)) if len(d) > 1 else 0.0,
                ops_ses=float(len(tr) / max(len(ses), 1)), sesiones=len(ses))


def secuencial(dias, exp, n_candidatas, conf):
    """Prueba secuencial de razón de verosimilitud (SPRT de Wald) sobre el P&L por sesión en papel.

    H1: la estrategia rinde al menos una fracción ('recorte', 50 % por defecto) de lo que prometía su historia.
    H0: no tiene ventaja (P&L medio 0).
    Se confirma cuando la evidencia a favor de H1 supera log((1-beta)/alfa) con al menos 'min_ops_confirmar'
    operaciones; se retira cuando cae por debajo de log(beta/(1-alfa)). El alfa se divide por el número de
    candidatas que corren a la vez (Bonferroni), para que ninguna se confirme por suerte."""
    alfa = conf.get("alfa", 0.05) / max(1, n_candidatas)
    beta = conf.get("beta", 0.2)
    A = float(np.log((1 - beta) / alfa)); B = float(np.log(beta / (1 - alfa)))
    mu, sd = exp["mu"], exp["sd"]
    ops = int(sum(o for _, _, o in dias))
    out = dict(alfa=round(alfa, 5), beta=beta, umbral_confirmar=round(A, 2), umbral_retirar=round(B, 2), ops=ops,
               sesiones=len(dias), llr=0.0, decision=None, sesiones_esperadas=None, candidatas=int(n_candidatas),
               min_ops=int(conf.get("min_ops_confirmar", 30)))
    if mu <= 0 or sd <= 0:
        out["decision"] = None
        return out
    mu1 = conf.get("recorte", 0.5) * mu
    x = np.clip(np.array([p for _, p, _ in dias], float), mu - 5 * sd, mu + 5 * sd)
    llr = float(np.sum(mu1 * (x - mu1 / 2)) / sd ** 2) if len(x) else 0.0
    # cuántas sesiones haría falta, en promedio, para confirmar si rinde como prometía
    por_sesion = mu1 * (mu - mu1 / 2) / sd ** 2
    out.update(llr=round(llr, 3), mu_esperado=round(mu, 1), mu_papel=round(float(x.mean()), 1) if len(x) else None,
               sesiones_esperadas=int(np.ceil(A / por_sesion)) if por_sesion > 0 else None,
               avance=round(max(0.0, min(1.0, llr / A)), 3) if A > 0 else 0.0)
    if llr >= A and ops >= conf.get("min_ops_confirmar", 30):
        out["decision"] = "confirmar"
    elif llr <= B and ops >= conf.get("min_ops_retirar", 10):
        out["decision"] = "retirar"
    return out


def texto_secuencial(sq):
    if sq.get("decision") == "confirmar":
        return f"confirmada: la evidencia ({sq['llr']:.1f}) superó el umbral {sq['umbral_confirmar']:.1f} con {sq['ops']} operaciones"
    if sq.get("decision") == "retirar":
        return f"retirada: la evidencia ({sq['llr']:.1f}) cayó bajo {sq['umbral_retirar']:.1f}; rinde como una estrategia sin ventaja"
    falta = ""
    if sq.get("sesiones_esperadas"):
        falta = f"; si rinde como prometía, confirmarla toma unas {sq['sesiones_esperadas']} sesiones"
    return (f"evidencia {sq['llr']:.2f} de {sq['umbral_confirmar']:.1f} para confirmar (retiro bajo {sq['umbral_retirar']:.1f}), "
            f"{sq['ops']} operaciones en {sq['sesiones']} sesiones{falta}")
