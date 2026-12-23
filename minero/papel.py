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
    ses = d.index.to_numpy()          # incluye las medias sesiones en las que operó (ver metrics.diario)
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
    """Lo que prometía la historia antes del alta: P&L medio y desvío por sesión, y operaciones por sesión.
    También la parte que la estrategia no usó para crearse (2022 en adelante): es la que manda en la
    prueba de consistencia, porque 2017-2021 está inflado por la propia búsqueda."""
    sym = spec.get("simbolo", "NQ")
    tr = recorte(backtest(spec, perfil=perfil), 20170101, alta_tday - 1)
    ses = sesiones(sym, 20170101, alta_tday - 1)
    d = diario(tr, ses)
    fuera = d[d.index >= 20220101].values
    dv = d.values
    return dict(mu=float(dv.mean()), sd=float(dv.std(ddof=1)) if len(dv) > 1 else 0.0,
                ops_ses=float(len(tr) / max(len(ses), 1)), sesiones=len(ses),
                mu_fuera=float(fuera.mean()) if len(fuera) else float(dv.mean()),
                sd_fuera=float(fuera.std(ddof=1)) if len(fuera) > 1 else float(dv.std(ddof=1)),
                n_fuera=int(len(fuera)))


ETAPAS = {1: "Examen y periodo ciego", 2: "Papel", 3: "Lista para 1 micro o evaluación barata", 4: "Escalar tamaño"}


def consistencia(dias, exp, n_candidatas, conf):
    """¿El papel se comporta como su historial, o se rompió?

    No intenta demostrar desde cero que la estrategia gana: eso ya lo dijeron el examen y el periodo ciego.
    Pregunta si lo que hace en papel cabe en lo que prometía la parte de su historia que no usó para crearse
    (2022 en adelante, a la mitad si hay que ser prudente: 'recorte').

    - Prueba de consistencia (cola baja): z = (media en papel - esperado) / incertidumbre de ambas medias.
      p < 'p_rota' (1 %) con al menos 'min_ops_retirar' operaciones => rota. p < 5 % => alerta.
    - Bayes: el historial fuera de muestra es el previo; el papel lo actualiza. Da la probabilidad de que la
      ventaja siga siendo positiva. El listón (1 - 5 % / candidatas) sube con las que corren a la vez.
    - Etapas: 2 papel (menos de 30 operaciones), 3 lista para 1 micro o evaluación barata (30 o más y
      consistente), 4 escalar tamaño (90 o más, consistente y rindiendo al menos la mitad de lo esperado).
    Lo que no da: certeza. Una estrategia que perdió la ventaja sin romperse se nota recién con el tiempo;
    'sesiones_para_detectar' dice cuánto."""
    from statistics import NormalDist
    nd = NormalDist()
    ops = int(sum(o for _, _, o in dias))
    n = len(dias)
    min_ops = int(conf.get("min_ops_confirmar", 30))
    out = dict(prueba="consistencia", ops=ops, sesiones=n, min_ops=min_ops, candidatas=int(n_candidatas),
               decision=None, etapa=2, etapa_txt=ETAPAS[2])
    mu0 = conf.get("recorte_consistencia", 1.0) * exp.get("mu_fuera", exp["mu"])
    sd = exp.get("sd_fuera") or exp["sd"]
    N0 = max(int(exp.get("n_fuera") or exp.get("sesiones") or 1), 1)
    # El historial 2022+ ya se usó para elegir la estrategia (OOS y ciego): su media viene inflada por la
    # selección. Como previo cuenta a lo sumo como 'previo_sesiones_max' sesiones de papel; así la
    # confirmación depende sobre todo de lo que hace el papel y no de ~1.100 sesiones ya usadas.
    N0_previo = max(1, min(N0, int(conf.get("previo_sesiones_max", 60))))
    ops_ses = exp.get("ops_ses") or 0
    if sd <= 0 or mu0 <= 0:
        out.update(nota="sin historial fuera de muestra positivo para comparar")
        return out
    x = np.clip(np.array([p for _, p, _ in dias], float), mu0 - 6 * sd, mu0 + 6 * sd)
    xm = float(x.mean()) if n else 0.0
    se = sd * np.sqrt((1.0 / n if n else 1e9) + 1.0 / N0)
    z = (xm - mu0) / se if n else 0.0
    p = float(nd.cdf(z)) if n else 0.5
    # previo N(mu0, sd²/N0_previo) actualizado con el papel
    post_mu = (N0_previo * mu0 + n * xm) / (N0_previo + n)
    post_sd = sd / np.sqrt(N0_previo + n)
    p_pos = float(nd.cdf(post_mu / post_sd))
    # evidencia del papel solo (sin previo): ¿la media en papel es positiva?
    p_papel = float(nd.cdf(xm / (sd / np.sqrt(n)))) if n else 0.5
    alfa = conf.get("alfa", 0.05) / max(1, n_candidatas)
    # listón para la etapa 3 (1 micro o evaluación barata); la etapa 4 (escalar) siempre pide 1 - alfa
    liston3 = float(conf.get("liston_etapa3") or (1 - alfa))
    p_papel_min = float(conf.get("p_papel_min", 0.90))
    p_rota = conf.get("p_rota", 0.01); p_alerta = conf.get("p_alerta", 0.05)
    # cuántas sesiones haría falta para notar, la mitad de las veces, que perdió toda la ventaja (media 0)
    zc = nd.inv_cdf(1 - p_rota)
    q = (mu0 / (sd * zc)) ** 2 - 1.0 / N0
    detectar = int(np.ceil(1.0 / q)) if q > 0 else None
    falta_ops = max(0, min_ops - ops)
    out.update(mu_esperado=round(mu0, 1), mu_papel=round(xm, 1) if n else None, z=round(float(z), 2),
               p_consistencia=round(p, 4), p_positiva=round(p_pos, 4), alfa=round(alfa, 5),
               p_papel=round(p_papel, 4), previo_sesiones=int(N0_previo), liston_etapa3=round(liston3, 5),
               rinde_pct=round(100 * xm / mu0, 0) if n else None,
               ops_por_sesion=round(ops_ses, 2),
               sesiones_para_etapa3=int(np.ceil(falta_ops / ops_ses)) if ops_ses > 0 and falta_ops else 0,
               sesiones_para_etapa4=int(np.ceil(max(0, 90 - ops) / ops_ses)) if ops_ses > 0 else None,
               sesiones_para_detectar=detectar)
    if ops >= conf.get("min_ops_retirar", 10) and p < p_rota:
        out["decision"] = "retirar"; out["etapa"] = 0
    elif ops >= min_ops and p >= p_alerta and p_pos >= liston3 and p_papel >= p_papel_min:
        out["decision"] = "confirmar"
        out["etapa"] = 4 if (ops >= 90 and xm >= 0.5 * mu0 and p_pos >= 1 - alfa) else 3
    out["alerta"] = bool(n and p < p_alerta and out["decision"] != "retirar")
    out["etapa_txt"] = ETAPAS.get(out["etapa"], "Retirada")
    return out


def texto_consistencia(sq):
    if sq.get("decision") == "retirar":
        return (f"rota: rinde {sq.get('mu_papel')} USD por sesión contra {sq.get('mu_esperado')} esperado "
                f"(probabilidad {100 * sq.get('p_consistencia', 0):.1f} % de verlo si siguiera igual)")
    if sq.get("decision") == "confirmar":
        return (f"se comporta como su historial con {sq['ops']} operaciones: etapa {sq['etapa']}, {sq['etapa_txt'].lower()}")
    falta = f"; faltan unas {sq['sesiones_para_etapa3']} sesiones para 30 operaciones" if sq.get("sesiones_para_etapa3") else ""
    return f"{sq['ops']} operaciones en {sq['sesiones']} sesiones, consistencia {100 * sq.get('p_consistencia', 0.5):.0f} %{falta}"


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


def consistencia_cartera(miembros, n_carteras, conf):
    """La misma pregunta para una cartera: ¿el papel de sus estrategias juntas cabe en lo que prometían?

    miembros: lista de (dias, esperado) con el papel de cada estrategia desde su propia alta. Cada día se compara
    lo que hizo la suma con lo que prometían las que ya estaban en papel ese día. Suma las operaciones de todas,
    así que llega antes a las 30 que cualquiera sola."""
    from statistics import NormalDist
    nd = NormalDist()
    min_ops = int(conf.get("min_ops_confirmar", 30))
    por_dia = {}
    ops = 0; M = 0.0; S2 = 0.0; var_dia = 0.0; ops_ses = 0.0
    for dias, ex in miembros:
        mu = ex.get("mu_fuera", ex["mu"]); sd = ex.get("sd_fuera") or ex["sd"]
        N0 = max(1, min(int(ex.get("n_fuera") or 1), int(conf.get("previo_sesiones_max", 60))))   # ver consistencia()
        M += mu; S2 += sd ** 2 / N0; var_dia += sd ** 2; ops_ses += ex.get("ops_ses") or 0
        for t, p, o in dias:
            d = por_dia.setdefault(t, [0.0, 0.0, 0.0])
            d[0] += float(np.clip(p, mu - 6 * sd, mu + 6 * sd)); d[1] += mu; d[2] += sd ** 2
            ops += int(o)
    n = len(por_dia)
    out = dict(prueba="consistencia", ops=ops, sesiones=n, min_ops=min_ops, decision=None, etapa=2, etapa_txt=ETAPAS[2],
               mu_esperado=round(M, 1), ops_por_sesion=round(ops_ses, 2),
               sesiones_para_etapa3=int(np.ceil(max(0, min_ops - ops) / ops_ses)) if ops_ses > 0 else None)
    if M <= 0 or var_dia <= 0:
        return out
    D = sum(v[0] - v[1] for v in por_dia.values())
    V = sum(v[2] for v in por_dia.values()) + S2 * n * n
    z = D / np.sqrt(V) if n else 0.0
    p = float(nd.cdf(z)) if n else 0.5
    m_obs = M + (D / n if n else 0.0)
    prec = 1 / S2 + (n / var_dia if n else 0)
    post = (M / S2 + (n * m_obs / var_dia if n else 0)) / prec
    p_pos = float(nd.cdf(post * np.sqrt(prec)))
    alfa = conf.get("alfa", 0.05) / max(1, n_carteras)
    out.update(z=round(float(z), 2), p_consistencia=round(p, 4), p_positiva=round(p_pos, 4), alfa=round(alfa, 5),
               mu_papel=round(m_obs, 1) if n else None, rinde_pct=round(100 * m_obs / M, 0) if n else None)
    p_papel = float(nd.cdf(m_obs / np.sqrt(var_dia / n))) if n else 0.5   # evidencia del papel solo
    out["p_papel"] = round(p_papel, 4)
    liston3 = float(conf.get("liston_etapa3") or (1 - alfa))
    if ops >= conf.get("min_ops_retirar", 10) and p < conf.get("p_rota", 0.01):
        out["decision"] = "retirar"; out["etapa"] = 0
    elif ops >= min_ops and p >= conf.get("p_alerta", 0.05) and p_pos >= liston3 and p_papel >= float(conf.get("p_papel_min", 0.90)):
        out["decision"] = "confirmar"; out["etapa"] = 4 if (ops >= 90 and m_obs >= 0.5 * M and p_pos >= 1 - alfa) else 3
    out["etapa_txt"] = ETAPAS.get(out["etapa"], "Rota")
    return out
