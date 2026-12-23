"""Opciones: datos diarios gratis sobre el posicionamiento de los dealers y la volatilidad implícita.

Idea (de Miguel): los dealers que venden opciones cubren su riesgo con futuros. Con gamma positiva venden
en las subidas y compran en las caídas (el mercado tiende a ir de lado); con gamma negativa hacen lo
contrario (los movimientos se alargan). Aquí se bajan las series públicas que permiten medirlo:

  * SqueezeMetrics DIX.csv: GEX (exposición gamma estimada de los dealers en el S&P 500, en dólares por
    1 % de movimiento) y DIX (compras en dark pools), diario desde 2011. Se conoce después del cierre.
  * Cboe, índices de volatilidad (diario OHLC): VIX, VIX9D, VIX3M, VIX6M, VVIX, SKEW, VIX1D, VXN.
  * Cboe, archivo histórico de put/call (total, índices, acciones), hasta donde lo publique.
  * Cboe, cadena de opciones con retraso de 15 min (_SPX, _NDX, SPY, QQQ): solo el día de hoy, con interés
    abierto y griegas. No hay historia gratis por strike, así que se guarda una foto por día desde ahora y
    con ella se calcula el perfil de gamma por strike (gamma flip, muro de calls, muro de puts).

Regla anti-futuro: todo valor diario se fecha con la sesión en que se publicó y el minero solo lo usa en
la sesión SIGUIENTE (ver regimen.py).

Uso:
  python -m minero.data.opciones bajar     # baja todo lo que haya (lo que falle no frena lo demás)
  python -m minero.data.opciones armar     # arma estado/datos/opciones_diario.parquet
"""
import gzip
import io
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import RAW_DIR, EXTRA_DIR
from .. import archivos

UA = {"User-Agent": "Mozilla/5.0 (minero)", "Accept": "*/*"}
CARPETA = RAW_DIR / "opciones"
DIARIO = EXTRA_DIR / "opciones_diario.parquet"
NIVELES = EXTRA_DIR / "opciones_niveles.parquet"

SQUEEZE = "https://squeezemetrics.com/monitor/static/DIX.csv"
CBOE_IDX = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
INDICES = ["VIX", "VIX9D", "VIX3M", "VIX6M", "VVIX", "SKEW", "VIX1D", "VXN"]
CBOE_PC = "https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/{}.csv"
PUTCALL = ["totalpc", "indexpc", "equitypc", "spxpc", "vixpc"]
CBOE_CADENA = "https://cdn.cboe.com/api/global/delayed_quotes/options/{}.json"
CADENAS = ["_SPX", "_NDX", "SPY", "QQQ"]


def _bajar(url, intentos=3, espera=2.0):
    ult = None
    for k in range(intentos):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                raise RuntimeError(f"HTTP {e.code}")
            ult = f"HTTP {e.code}"
        except Exception as e:
            ult = f"{type(e).__name__}: {e}"
        time.sleep(espera * (k + 1))
    raise RuntimeError(ult)


def bajar(log=print, cadenas=True):
    """Baja cada fuente a raw/opciones. Devuelve {nombre: 'ok N bytes' | 'error ...'}."""
    CARPETA.mkdir(parents=True, exist_ok=True)
    res = {}
    tareas = [("squeeze_DIX", SQUEEZE, CARPETA / "DIX.csv")]
    tareas += [(f"cboe_{i}", CBOE_IDX.format(i), CARPETA / f"{i}_History.csv") for i in INDICES]
    tareas += [(f"cboe_{p}", CBOE_PC.format(p), CARPETA / f"{p}.csv") for p in PUTCALL]
    for nombre, url, destino in tareas:
        try:
            b = _bajar(url)
            # no pisar un archivo bueno con una respuesta vacía o una página de error
            if len(b) < 200 or b.lstrip()[:1] == b"<":
                raise RuntimeError(f"respuesta rara ({len(b)} bytes)")
            archivos.binario(destino, b)
            res[nombre] = f"ok {len(b)} bytes"
        except Exception as e:
            res[nombre] = f"error {e}"
        log(f"  opciones {nombre}: {res[nombre]}")
    if cadenas:
        hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for c in CADENAS:
            nombre = f"cadena{c}"
            try:
                b = _bajar(CBOE_CADENA.format(c))
                d = json.loads(b)
                ts = str(d.get("timestamp") or hoy)
                fecha = ts[:10]
                destino = CARPETA / "cadenas" / f"{c.strip('_')}_{fecha}.json.gz"
                archivos.binario(destino, gzip.compress(b))
                n = len((d.get("data") or {}).get("options") or [])
                res[nombre] = f"ok {n} opciones, foto {ts}"
            except Exception as e:
                res[nombre] = f"error {e}"
            log(f"  opciones {nombre}: {res[nombre]}")
    archivos.texto(CARPETA / "ultima_bajada.json", json.dumps(
        {"cuando": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fuentes": res}, indent=1))
    return res


def main(argv):
    orden = argv[1] if len(argv) > 1 else "bajar"
    if orden == "bajar":
        r = bajar()
        print(json.dumps(r, indent=1))
    elif orden == "armar":
        from .opciones_armar import armar
        df = armar()
        print(df.tail())
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
