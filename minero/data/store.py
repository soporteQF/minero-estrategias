"""Carga de datos y paso de 1 minuto a otras temporalidades (M5, M15, M30, H1)."""
from functools import lru_cache
import numpy as np
import pandas as pd
from ..config import STORE_DIR, TIMEFRAMES, RTH_OPEN


class Barras:
    """Barras de una temporalidad + el índice de la última barra de 1 minuto de cada una.

    Cada barra se conoce al cierre de su último minuto. Las señales calculadas en la barra k
    se ejecutan en la barra de 1 minuto siguiente a fin[k] (sin mirar el futuro).
    """
    def __init__(self, df: pd.DataFrame, fin: np.ndarray, tf: str, sym: str):
        self.df = df.reset_index(drop=True)
        self.fin = fin.astype(np.int64)
        self.tf = tf
        self.sym = sym
        for c in ("o", "h", "l", "c", "v", "dv", "tday", "mod", "dow"):
            setattr(self, c, self.df[c].values)

    def __len__(self):
        return len(self.df)


@lru_cache(maxsize=8)
def m1(sym: str) -> pd.DataFrame:
    df = pd.read_parquet(STORE_DIR / f"{sym}_M1.parquet")
    if "seg" not in df:
        df["seg"] = 0
    from ..config import clase_de
    if clase_de(sym) == "indices":
        # velas sueltas con el mercado cerrado (las que build.py ya quita; también las que llegan después con
        # los datos diarios). La última sesión se deja aunque tenga pocas velas: puede estar empezando.
        from .build import limpiar_sesiones
        df = limpiar_sesiones(df, conservar_ultima=True)
    df["dow"] = df["ts"].dt.day_of_week.astype(np.int8)
    return df


@lru_cache(maxsize=48)      # 8 mercados x 5 temporalidades caben sin expulsar ninguna
def barras(sym: str, tf: str) -> Barras:
    return barras_df(m1(sym), tf, sym)


_LIMPIEZAS = []


def al_limpiar(f):
    """Registra una función que se llama cuando cambian los datos (para cachés de otros módulos)."""
    _LIMPIEZAS.append(f)
    return f


def limpiar_caches():
    """Vacía todas las cachés que dependen de los datos de 1 minuto (llamar tras actualizar el almacén)."""
    m1.cache_clear()
    barras.cache_clear()
    for f in _LIMPIEZAS:
        f()


def delta_velas(d: pd.DataFrame) -> np.ndarray:
    """Delta aproximado de cada vela de 1 minuto: todo su volumen es de compra si cierra arriba de su apertura y
    de venta si cierra abajo (en un doji decide el cierre anterior). No es el delta real por agresor: ese
    necesita la cinta. Es la misma aproximación que se hace con velas de una temporalidad menor."""
    o, c, v = d["o"].values, d["c"].values, d["v"].values.astype(float)
    previo = np.r_[c[:1], c[:-1]]
    return np.where(c != o, np.sign(c - o), np.sign(c - previo)) * v


def barras_df(d: pd.DataFrame, tf: str, sym: str) -> Barras:
    n = TIMEFRAMES[tf]
    if n == 1:
        return Barras(d[["ts", "o", "h", "l", "c", "v", "tday", "mod", "dow"]].assign(dv=delta_velas(d)), np.arange(len(d)), tf, sym)
    # bloques anclados a las 9:30 NY: con M5/M15/M30/H1 las barras de la sesión empiezan a las 9:30
    mod = d["mod"].values.astype(np.int64)
    rel = (mod - RTH_OPEN) % 1440
    bloque = rel // n
    clave = d["tday"].values.astype(np.int64) * 10000 + bloque
    cambio = np.r_[True, clave[1:] != clave[:-1]]
    ini = np.flatnonzero(cambio)
    fin = np.r_[ini[1:] - 1, len(d) - 1]
    o = d["o"].values[ini]
    c = d["c"].values[fin]
    h = np.maximum.reduceat(d["h"].values, ini)
    l = np.minimum.reduceat(d["l"].values, ini)
    v = np.add.reduceat(d["v"].values, ini)
    dv = np.add.reduceat(delta_velas(d), ini)
    # hora de inicio de la barra (anclada al bloque), en minutos del día NY
    mod_ini = ((RTH_OPEN + bloque[ini] * n) % 1440).astype(np.int16)
    out = pd.DataFrame({"ts": d["ts"].values[ini], "o": o, "h": h, "l": l, "c": c, "v": v, "dv": dv,
                        "tday": d["tday"].values[ini], "mod": mod_ini, "dow": d["dow"].values[ini]})
    return Barras(out, fin, tf, sym)


def m1_arrays(sym: str):
    d = m1(sym)
    return (d["o"].values, d["h"].values, d["l"].values, d["c"].values,
            d["mod"].values.astype(np.int64), d["tday"].values.astype(np.int64))
