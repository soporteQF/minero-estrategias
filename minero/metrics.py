"""Métricas de una lista de operaciones."""
import numpy as np
import pandas as pd
import numba as nb


def con_dias_operados(tr: pd.DataFrame, dias) -> np.ndarray:
    """Las sesiones válidas más las sesiones con operaciones dentro del mismo rango. Así una operación de
    una media sesión (o de un día con huecos en los datos) también cuenta en la caída, el Sharpe y los
    remuestreos por días, no solo en el neto y el PF."""
    dias = np.asarray(dias)
    if len(tr) == 0 or len(dias) == 0:
        return dias
    t = np.unique(tr["tday"].to_numpy())
    t = t[(t >= dias[0]) & (t <= dias[-1])]
    return np.union1d(dias, t).astype(dias.dtype)


def diario(tr: pd.DataFrame, dias: np.ndarray) -> pd.Series:
    """PnL por sesión, con 0 en las sesiones sin operación."""
    d = tr.groupby("tday")["pnl"].sum()
    return d.reindex(con_dias_operados(tr, dias), fill_value=0.0)


def diario_en(tr: pd.DataFrame, dias: np.ndarray) -> pd.Series:
    """Como diario(), pero para comparar mercados con calendarios distintos (cripto opera los fines de
    semana): cada sesión se suma a la primera sesión de 'dias' que no sea anterior a ella."""
    dias = np.asarray(dias)
    if len(tr) == 0:
        return pd.Series(0.0, index=dias)
    i = np.searchsorted(dias, tr["tday"].to_numpy(), "left")
    ok = i < len(dias)
    d = pd.Series(tr["pnl"].to_numpy()[ok]).groupby(dias[i[ok]]).sum()
    return d.reindex(dias, fill_value=0.0)


def racha_max(v):
    m = c = 0
    for x in v:
        c = c + 1 if x < 0 else 0
        m = max(m, c)
    return m


def anios_de(dias) -> float:
    """Años de calendario que cubren las sesiones (sirve igual para índices, forex y cripto)."""
    dias = np.asarray(dias)
    if len(dias) < 2:
        return max(len(dias), 1) / 252.0
    a = pd.Timestamp(str(int(dias[0]))); b = pd.Timestamp(str(int(dias[-1])))
    return max((b - a).days + 1, 1) / 365.25


def sesiones_anio(dias) -> float:
    """Sesiones por año: ~252 en índices, ~260 en forex, ~365 en cripto."""
    return len(dias) / anios_de(dias) if len(dias) >= 30 else 252.0


def stats(tr: pd.DataFrame, dias: np.ndarray) -> dict:
    d = diario(tr, dias)
    n = len(tr)
    if n == 0:
        # todas las claves, también sin operaciones (quien pida media_op no debe caer por KeyError)
        return dict(ops=0, ops_semana=0.0, neto=0.0, neto_anual=0.0, pf=np.nan, acierto=np.nan, media_op=0.0,
                    dd=0.0, ret_dd=np.nan, sharpe=np.nan, anios_pos=0.0, r2=0.0, racha_dias=0, mejor_dia_pct=np.nan)
    g = tr["pnl"].values
    w = g[g > 0].sum(); l = -g[g < 0].sum()
    eq = d.cumsum().values
    dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
    anios = anios_de(dias) if len(dias) >= 30 else len(dias) / 252.0
    spa = sesiones_anio(dias)
    neto = float(g.sum())
    sd = d.std()
    por_anio = d.groupby(d.index // 10000).sum()
    t = np.arange(len(eq))
    r2 = float(np.corrcoef(t, eq)[0, 1] ** 2) if len(eq) > 2 and np.std(eq) > 0 else 0.0
    ganadores = d[d > 0]
    r = dict(
        ops=int(n), ops_semana=round(n / max(anios * 52.18, 1e-9), 2), neto=round(neto, 0),
        neto_anual=round(neto / max(anios, 1e-9), 0), pf=round(w / l, 3) if l > 0 else np.inf,
        acierto=round(100 * (g > 0).mean(), 1), media_op=round(g.mean(), 1),
        dd=round(dd, 0), ret_dd=round(neto / max(anios, 1e-9) / abs(dd), 2) if dd < 0 else np.inf,
        sharpe=round(d.mean() / sd * np.sqrt(spa), 2) if sd > 0 else np.nan,
        anios_pos=round(100 * (por_anio > 0).mean(), 0), r2=round(r2, 3),
        racha_dias=int(racha_max(d[d != 0].values)),
        mejor_dia_pct=round(100 * ganadores.max() / ganadores.sum(), 1) if len(ganadores) else np.nan,
    )
    return {k: (float(v) if isinstance(v, np.floating) else v) for k, v in r.items()}


def por_anio(tr, dias):
    d = diario(tr, dias)
    out = []
    for a, g in d.groupby(d.index // 10000):
        t = tr[(tr.tday // 10000) == a]
        w = t.pnl[t.pnl > 0].sum(); l = -t.pnl[t.pnl < 0].sum()
        eq = g.cumsum().values
        out.append(dict(anio=int(a), ops=len(t), neto=round(g.sum()), pf=round(w / l, 2) if l > 0 else np.inf,
                        dd=round(float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min()))))
    return pd.DataFrame(out)


def sharpe_deflactado(sr_anual, n_dias, n_pruebas, sesgo=0.0, curt=3.0, var_sr_pruebas=None, periodos=252.0):
    """Sharpe deflactado (Bailey y López de Prado, 2014): probabilidad de que el Sharpe real sea > 0
    habiendo probado n_pruebas estrategias. Devuelve un valor entre 0 y 1 (>0,95 es bueno)."""
    from math import erf, sqrt, log, e
    sr = sr_anual / np.sqrt(periodos)
    if n_pruebas <= 1:
        sr0 = 0.0
    else:
        gamma = 0.5772156649
        v = var_sr_pruebas if var_sr_pruebas is not None else (1.0 / n_dias)
        z = lambda p: sqrt(2) * _erfinv(2 * p - 1)
        sr0 = sqrt(v) * ((1 - gamma) * z(1 - 1.0 / n_pruebas) + gamma * z(1 - 1.0 / (n_pruebas * e)))
    den = sqrt(max(1e-12, 1 - sesgo * sr + (curt - 1) / 4 * sr ** 2))
    x = (sr - sr0) * sqrt(n_dias - 1) / den
    return 0.5 * (1 + erf(x / sqrt(2)))


def _erfinv(y):
    # aproximación de Giles (precisión suficiente aquí)
    w = -np.log((1.0 - y) * (1.0 + y))
    if w < 5:
        w -= 2.5
        p = 2.81022636e-08
        for c in (3.43273939e-07, -3.5233877e-06, -4.39150654e-06, 0.00021858087, -0.00125372503,
                  -0.00417768164, 0.246640727, 1.50140941):
            p = c + p * w
    else:
        w = np.sqrt(w) - 3
        p = -0.000200214257
        for c in (0.000100950558, 0.00134934322, -0.00367342844, 0.00573950773, -0.0076224613,
                  0.00943887047, 1.00167406, 2.83297682):
            p = c + p * w
    return p * y


def pbo(matriz: np.ndarray, s: int = 8) -> float:
    """Probabilidad de sobreajuste del backtest (Bailey, Borwein, López de Prado, Zhu) por validación
    cruzada combinatoria. matriz: filas = días, columnas = estrategias probadas (PnL diario)."""
    from itertools import combinations
    T, N = matriz.shape
    if N < 2:
        return np.nan
    bloques = np.array_split(np.arange(T), s)
    malos = 0; total = 0
    for comb in combinations(range(s), s // 2):
        ins = np.concatenate([bloques[i] for i in comb])
        oos = np.concatenate([bloques[i] for i in range(s) if i not in comb])
        def sh(m):
            sd = m.std(axis=0)
            return np.where(sd > 0, m.mean(axis=0) / np.where(sd > 0, sd, 1), -np.inf)
        si = sh(matriz[ins]); so = sh(matriz[oos])
        mejor = int(np.argmax(si))
        rango = (so < so[mejor]).sum() / (N - 1)   # posición relativa del mejor IS en OOS
        w = np.clip(rango, 1e-6, 1 - 1e-6)
        malos += np.log(w / (1 - w)) <= 0
        total += 1
    return malos / total


# ---------------------------------------------------------------- racha de pérdidas
@nb.njit(cache=True)
def _rachas_barajadas(g, n, caminos, semilla):
    np.random.seed(semilla)
    largo = np.zeros(caminos); usd = np.zeros(caminos)
    for k in range(caminos):
        c = 0; s = 0.0; mc = 0; ms = 0.0
        for _ in range(n):
            x = g[np.random.randint(0, len(g))]
            if x < 0:
                c += 1; s += x
                if c > mc:
                    mc = c
                if s < ms:
                    ms = s
            else:
                c = 0; s = 0.0
        largo[k] = mc; usd[k] = ms
    return largo, usd


def rachas(pnl, ops_anio, caminos=2000, semilla=7):
    """Pérdidas seguidas que hay que esperar en UN AÑO, barajando las operaciones: la típica (mediana) y la mala
    (solo 1 de cada 20 años es peor), con lo que cuestan en USD. La máxima vista en el historial es una sola
    tirada de dados, por eso va aparte y no decide nada."""
    g = np.asarray(pnl, float)
    n = int(round(ops_anio))
    if len(g) < 20 or n < 2:
        return None
    L, U = _rachas_barajadas(g, n, caminos, semilla)
    vista = racha_max(g)
    return dict(tipica=int(np.percentile(L, 50)), mala=int(np.ceil(np.percentile(L, 95))), usd_tipica=round(float(np.percentile(U, 50))),
                usd_mala=round(float(np.percentile(U, 5))), vista=int(vista), ops_anio=n, acierto=round(100 * float((g > 0).mean()), 1))


def racha_mala_rapida(pnl, ops_anio):
    """La racha mala (p95 en un año) por fórmula, sin barajar: P(ninguna racha >= k) = exp(-n (1-q) q^k)."""
    g = np.asarray(pnl, float)
    q = float((g < 0).mean()) if len(g) else 0.0
    if q <= 0 or q >= 1 or ops_anio < 2:
        return 0.0
    return max(0.0, float(np.log(ops_anio * (1 - q) / 0.0513) / -np.log(q)))
