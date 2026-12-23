"""Las pruebas corren con datos sintéticos y un estado/ temporal: nunca tocan los datos reales ni el
registro del repo. MINERO_DATA y MINERO_ESTADO se fijan antes de importar el minero."""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
for p in (str(RAIZ), str(RAIZ / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

_TMP = Path(tempfile.mkdtemp(prefix="minero_pruebas_"))
os.environ["MINERO_DATA"] = str(_TMP / "datos")
os.environ["MINERO_ESTADO"] = str(_TMP / "estado")


def _sintetico(sym, precio, seed, desde="2017-01-02", hasta="2025-06-30"):
    """Sesiones de 9:30 a 16:00 (390 minutos) en días hábiles, paseo aleatorio con algo de tendencia intradía."""
    rng = np.random.default_rng(seed)
    dias = pd.bdate_range(desde, hasta)
    n = len(dias) * 390
    mins = np.tile(np.arange(570, 960), len(dias))
    fecha = np.repeat(dias.values, 390)
    ts = pd.to_datetime(fecha) + pd.to_timedelta(mins, unit="m")
    deriva = np.repeat(rng.normal(0, 0.0004, len(dias)), 390)
    r = rng.normal(0, 0.0006, n) + deriva
    c = precio * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]]
    rango = np.abs(rng.normal(0, 0.0004, n)) * c
    h = np.maximum(o, c) + rango
    l = np.minimum(o, c) - rango
    df = pd.DataFrame({"ts": ts, "o": o, "h": h, "l": l, "c": c, "v": rng.integers(10, 1000, n).astype(float),
                       "raw_c": c, "tday": pd.to_datetime(fecha).strftime("%Y%m%d").astype(int),
                       "mod": mins.astype(np.int16), "seg": 0})
    return df


def _armar():
    store = Path(os.environ["MINERO_DATA"]) / "store"
    store.mkdir(parents=True, exist_ok=True)
    for sym, precio, seed in (("NQ", 5000.0, 1), ("ES", 2200.0, 2)):
        p = store / f"{sym}_M1.parquet"
        if not p.exists():
            _sintetico(sym, precio, seed).to_parquet(p, index=False)
    Path(os.environ["MINERO_ESTADO"]).mkdir(parents=True, exist_ok=True)


_armar()
