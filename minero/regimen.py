"""Régimen diario de opciones: ¿los dealers están largos o cortos de gamma, y qué tan cara está la volatilidad?

De dónde sale (ver data/opciones.py):
  * GEX y DIX de SqueezeMetrics (S&P 500), diario desde mayo de 2011. Historia en estado/datos/DIX.csv, que el
    trabajador baja en cada corrida (data/opciones.py). Si no está, se usa la copia publicada en GitHub
    (espejo_lctl_DIX_VIX.csv, idéntica al oficial hasta el 6 nov 2026).
  * Índices de volatilidad de Cboe en estado/datos/cboe (VIX, VIX9D, VIX3M, VIX6M, VVIX, SKEW, VIX1D, VXN),
    bajados en cada corrida. Sin ellos, el VIX sale de la copia de GitHub (media OHLC, hasta el 6 nov 2026).

Regla anti-futuro: el valor del día d se publica después del cierre de d. La sesión de futuros T (que
empieza a las 18:00 del día anterior) usa SOLO el valor de la sesión anterior a T (fecha < T); si ese día
falta, no hay régimen y las condiciones "reg" dan falso. Los percentiles se calculan con
una ventana móvil que termina en ese día (nunca con la historia completa).

Variables por sesión (todas conocidas antes de que abra):
  gex          GEX del último día publicado (USD de cobertura por 1 % de movimiento)
  gex_neg      1 si GEX < 0 (gamma negativa: los dealers persiguen el precio)
  gex_pct      percentil de GEX en los 252 días anteriores (0 a 1). Sirve aunque GEX casi nunca sea
               negativo en 2024-2026: mide gamma "baja" o "alta" para la época.
  gex_cambio   GEX de ayer menos la media de los 5 días previos, en desviaciones de 60 días
  dix_pct      percentil de DIX en 252 días
  vix          VIX (media OHLC en la copia de GitHub; cierre en el archivo de Cboe)
  vix_pct      percentil de VIX en 252 días
  vix_ts       VIX / VIX3M (si VIX3M está): > 1 = estructura invertida (miedo)
  reg_gex      'baja' / 'media' / 'alta' por terciles de gex_pct
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAW_DIR, EXTRA_DIR

CARPETA = RAW_DIR / "opciones"        # copia de GitHub (espejo) y archivos de Cboe si algún día se bajan
HISTORIA = EXTRA_DIR / "DIX.csv"      # el DIX.csv oficial, al día (data/opciones.py)
VENTANA = 252


def _pct_movil(x: pd.Series, n=VENTANA, minimo=120):
    """Percentil del último valor dentro de los n anteriores (incluido él mismo). Causal."""
    v = x.values.astype(float)
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        a = max(0, i - n + 1)
        w = v[a:i + 1]
        w = w[np.isfinite(w)]
        if len(w) >= minimo and np.isfinite(v[i]):
            out[i] = (w < v[i]).mean() + 0.5 * (w == v[i]).mean()
    return pd.Series(out, index=x.index)


def _leer_squeeze():
    of = HISTORIA if HISTORIA.exists() else CARPETA / "DIX.csv"
    if of.exists():
        d = pd.read_csv(of)
        d.columns = [c.strip().lower() for c in d.columns]
        d = d.rename(columns={"price": "spx"})
        d["date"] = pd.to_datetime(d["date"])
        d["fuente_gex"] = "squeezemetrics"
        d = d[["date", "spx", "dix", "gex", "fuente_gex"]]
        esp = CARPETA / "espejo_lctl_DIX_VIX.csv"
        if esp.exists():   # el VIX solo viene en la copia de GitHub
            v = pd.read_csv(esp, usecols=["date", "VIX"]).rename(columns={"VIX": "vix_media"})
            v["date"] = pd.to_datetime(v["date"])
            d = d.merge(v, on="date", how="left")
        return d
    esp = CARPETA / "espejo_lctl_DIX_VIX.csv"
    if esp.exists():
        d = pd.read_csv(esp)
        d = d.rename(columns={"PRICE": "spx", "DIX": "dix", "GEX": "gex", "VIX": "vix_media"})
        d["date"] = pd.to_datetime(d["date"])
        d["fuente_gex"] = "espejo_github"
        return d[["date", "spx", "dix", "gex", "vix_media", "fuente_gex"]]
    return None


def _leer_cboe(nombre):
    p = EXTRA_DIR / "cboe" / f"{nombre}_History.csv"
    if not p.exists():
        p = CARPETA / f"{nombre}_History.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    d.columns = [c.strip().upper() for c in d.columns]
    fecha = "DATE" if "DATE" in d else d.columns[0]
    col = "CLOSE" if "CLOSE" in d else [c for c in d.columns if c != fecha][-1]
    d["date"] = pd.to_datetime(d[fecha], format="mixed", errors="coerce")
    d[col] = pd.to_numeric(d[col], errors="coerce")
    return d.dropna(subset=["date"])[["date", col]].drop_duplicates("date", keep="last").rename(columns={col: nombre.lower()})


@lru_cache(maxsize=2)
def diario():
    """Una fila por día publicado (fecha de mercado contado), con las variables ya calculadas."""
    d = _leer_squeeze()
    if d is None:
        return None
    for n in ("VIX", "VIX9D", "VIX3M", "VVIX", "SKEW", "VXN", "VIX1D"):
        x = _leer_cboe(n)
        if x is not None:
            d = d.merge(x, on="date", how="left")
    if "vix" not in d and "vix_media" in d:
        d["vix"] = d["vix_media"]
    d = d.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
    d["gex_neg"] = (d["gex"] < 0).astype(int)
    d["gex_pct"] = _pct_movil(d["gex"])
    m5 = d["gex"].shift(1).rolling(5).mean()
    sd = d["gex"].diff().rolling(60, min_periods=40).std()
    d["gex_cambio"] = (d["gex"] - m5) / sd
    d["dix_pct"] = _pct_movil(d["dix"])
    if "vix" in d:
        d["vix_pct"] = _pct_movil(d["vix"])
    if "vix3m" in d:
        d["vix_ts"] = d["vix"] / d["vix3m"]
    d["reg_gex"] = pd.cut(d["gex_pct"], [-0.01, 1 / 3, 2 / 3, 1.01], labels=["baja", "media", "alta"]).astype(object)
    d["fecha"] = d["date"].dt.strftime("%Y%m%d").astype(int)
    return d


def por_sesion(tdays):
    """Variables del régimen para cada sesión T: las del último día publicado con fecha < T."""
    d = diario()
    t = pd.DataFrame({"tday": np.asarray(tdays, dtype=np.int64)})
    if d is None or d.empty:
        return t.set_index("tday")
    cols = [c for c in d.columns if c not in ("date",)]
    der = d[cols].rename(columns={"fecha": "fecha_dato"}).sort_values("fecha_dato")
    t = t.sort_values("tday")
    t["clave"] = t["tday"] - 1           # fecha_dato <= T-1  <=>  fecha_dato < T
    der = der.assign(clave=der["fecha_dato"].astype(np.int64))
    m = pd.merge_asof(t, der, on="clave", direction="backward")
    # Solo vale el dato de la sesión inmediatamente anterior: el efecto del DIX dura un día (con el dato de
    # antes de ayer la estrategia del DIX pierde su ventaja). Si falta ese día (archivo sin actualizar), no
    # hay régimen y las condiciones "reg" dan falso: la estrategia no opera con un dato viejo.
    previa = m["tday"].shift(1)
    vieja = m["fecha_dato"].isna() | (m["fecha_dato"] < previa) | \
        ((pd.to_datetime(m["tday"].astype(str)) - pd.to_datetime(m["fecha_dato"].astype("Int64").astype(str), errors="coerce")).dt.days > 5)
    m.loc[vieja, [c for c in cols if c not in ("fecha", "fuente_gex")]] = np.nan
    return m.drop(columns="clave").set_index("tday")


_MEMO = {}


def valores_por_barra(tday, var):
    """Valor de la variable del régimen para cada barra (por su sesión). NaN donde no hay dato."""
    tday = np.asarray(tday, dtype=np.int64)
    u, inv = np.unique(tday, return_inverse=True)
    clave = (var, len(u), int(u[0]) if len(u) else 0, int(u[-1]) if len(u) else 0)
    if clave not in _MEMO:
        r = por_sesion(u)
        if var not in r:
            _MEMO[clave] = np.full(len(u), np.nan)
        else:
            _MEMO[clave] = pd.to_numeric(r[var], errors="coerce").reindex(u).values.astype(float)
    return _MEMO[clave][inv]
