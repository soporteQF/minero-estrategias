"""Opciones: el DIX y el GEX de SqueezeMetrics (archivo público DIX.csv), cada día.

El trabajador lo baja en cada corrida (bajar_dix), junto con los índices de volatilidad de Cboe (bajar_cboe:
VIX, VIX9D, VIX3M, VIX6M, VVIX, SKEW, VIX1D, VXN). SqueezeMetrics lo publica unas 2 horas después del cierre
(el del 22 dic 2026 salió a las 17:59 de Nueva York), así que la corrida de las 01:30 UTC ya tiene el dato del
día y queda listo antes de la apertura siguiente. También se puede importar un archivo bajado a mano.

Formato esperado (el del DIX.csv público): columnas date, price, dix, gex. Una fila por día de mercado;
date es el día de la sesión de contado (el dato se conoce después del cierre de ese día).

La historia vive en estado/datos/DIX.csv (en el repo, la comparten GitHub y tu PC). Si un día está en los
dos, gana el archivo nuevo. La copia pública de GitHub (raw/opciones/espejo_lctl_DIX_VIX.csv, hasta el 6 nov
2026) es idéntica al archivo oficial y solo se usa si no hay otra cosa.

Uso:
  python -m minero.data.opciones bajar
  python -m minero.data.opciones importar RUTA_DEL_ARCHIVO
  python -m minero.data.opciones estado
"""
import io
import json
import sys
from datetime import datetime, timezone

import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

from ..config import RAW_DIR, EXTRA_DIR
from .. import archivos

CARPETA = EXTRA_DIR
HISTORIA = EXTRA_DIR / "DIX.csv"
ESPEJO = RAW_DIR / "opciones" / "espejo_lctl_DIX_VIX.csv"
URL_DIX = "https://squeezemetrics.com/monitor/static/DIX.csv"
# Índices de volatilidad de Cboe (OHLC diario; redirige a cdn-api.cboe.com)
URL_CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
INDICES_CBOE = ["VIX", "VIX9D", "VIX3M", "VIX6M", "VVIX", "SKEW", "VIX1D", "VXN"]
CARPETA_CBOE = EXTRA_DIR / "cboe"
COLUMNAS = ["date", "price", "dix", "gex"]


class ArchivoMalo(ValueError):
    pass


def leer(ruta_o_bytes):
    """Lee y revisa un DIX.csv. Devuelve un DataFrame con date (AAAA-MM-DD), price, dix, gex."""
    if isinstance(ruta_o_bytes, (bytes, bytearray)):
        d = pd.read_csv(io.BytesIO(ruta_o_bytes))
    else:
        d = pd.read_csv(ruta_o_bytes)
    d.columns = [str(c).strip().lower() for c in d.columns]
    faltan = [c for c in COLUMNAS if c not in d.columns]
    if faltan:
        raise ArchivoMalo(f"faltan columnas {faltan}; el archivo trae {list(d.columns)[:8]}")
    d = d[COLUMNAS].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    for c in ("price", "dix", "gex"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["date", "dix", "gex"])
    if d.empty:
        raise ArchivoMalo("no tiene filas con fecha, dix y gex")
    # rangos razonables: DIX es una fracción (0,3 a 0,6 en la historia); GEX en dólares, miles de millones
    if not d["dix"].between(0.05, 0.95).all():
        raise ArchivoMalo("hay valores de dix fuera de 0,05-0,95 (¿viene en %? el DIX.csv público usa fracción)")
    if d["gex"].abs().median() < 1e6:
        raise ArchivoMalo("los valores de gex son demasiado chicos (el DIX.csv público los trae en dólares)")
    if (d["date"] > pd.Timestamp.now() + pd.Timedelta(days=1)).any():
        raise ArchivoMalo("hay fechas en el futuro")
    d = d.sort_values("date").drop_duplicates("date", keep="last")
    d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    return d.reset_index(drop=True)


def _historia():
    if HISTORIA.exists():
        return leer(HISTORIA)
    if ESPEJO.exists():
        e = pd.read_csv(ESPEJO).rename(columns={"PRICE": "price", "DIX": "dix", "GEX": "gex"})
        return leer(e[["date", "price", "dix", "gex"]].to_csv(index=False).encode())
    return pd.DataFrame(columns=COLUMNAS)


def importar(ruta, log=print):
    """Une el archivo a la historia y la guarda. Devuelve un resumen (días nuevos, cambiados, rango)."""
    nuevo = leer(ruta)
    vieja = _historia()
    junta = pd.concat([vieja, nuevo]).drop_duplicates("date", keep="last").sort_values("date")
    comunes = vieja.merge(nuevo, on="date", suffixes=("_v", "_n"))
    cambiados = int(((comunes["dix_v"] - comunes["dix_n"]).abs() > 1e-9).sum() +
                    ((comunes["gex_v"] - comunes["gex_n"]).abs() > 1).sum()) if len(comunes) else 0
    dias_nuevos = int((~nuevo["date"].isin(vieja["date"])).sum())
    # un archivo que vuelve a escribir mucha historia con otros valores merece una mirada antes de usarlo
    if len(comunes) and cambiados > max(20, 0.05 * len(comunes)):
        log(f"  aviso: el archivo cambia {cambiados} valores de días que ya estaban; se guarda igual (gana lo nuevo)")
    archivos.texto(HISTORIA, junta.to_csv(index=False))
    r = dict(dias_nuevos=dias_nuevos, valores_cambiados=cambiados, desde=junta["date"].iloc[0],
             hasta=junta["date"].iloc[-1], filas=len(junta),
             importado=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    archivos.texto(CARPETA / "DIX_ultima.json", json.dumps(r, indent=1))
    try:
        from .. import regimen
        regimen.diario.cache_clear(); regimen._MEMO.clear()
    except Exception:
        pass
    log(f"  DIX importado: {dias_nuevos} días nuevos, historia {r['desde']} a {r['hasta']} ({r['filas']} días)")
    return r


def bajar_dix(log=print, intentos=3, espera=20):
    """Baja el DIX.csv oficial y lo une a la historia. Devuelve el resumen de importar() más 'publicado'
    (la hora de la última modificación que da el servidor) o {'error': ...} si no se pudo."""
    ult = None
    for k in range(intentos):
        try:
            req = urllib.request.Request(URL_DIX, headers={"User-Agent": "Mozilla/5.0 (minero)"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                b = resp.read()
                publicado = resp.headers.get("Last-Modified")
            tmp = CARPETA / "DIX_bajado.tmp.csv"
            archivos.binario(tmp, b)
            try:
                r = importar(tmp, log=log)
            finally:
                tmp.unlink(missing_ok=True)
            r["publicado"] = publicado
            archivos.texto(CARPETA / "DIX_ultima.json", json.dumps(r, indent=1))
            return r
        except ArchivoMalo as e:      # el archivo cambió de formato: no tiene sentido reintentar
            return {"error": f"formato inesperado: {e}"}
        except Exception as e:
            ult = f"{type(e).__name__}: {e}"
            if k + 1 < intentos:
                time.sleep(espera)
    return {"error": ult}


def bajar_cboe(log=print):
    """Baja la historia completa de cada índice de volatilidad de Cboe (archivos chicos). Lo que falle no
    frena lo demás ni pisa el archivo bueno anterior. Devuelve {índice: 'hasta AAAA-MM-DD' | 'error ...'}."""
    res = {}
    for i in INDICES_CBOE:
        try:
            req = urllib.request.Request(URL_CBOE.format(i), headers={"User-Agent": "Mozilla/5.0 (minero)"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                b = resp.read()
            d = pd.read_csv(io.BytesIO(b))
            d.columns = [str(c).strip().upper() for c in d.columns]
            if "DATE" not in d or len(d) < 50:
                raise ArchivoMalo(f"columnas {list(d.columns)[:6]}, {len(d)} filas")
            fechas = pd.to_datetime(d["DATE"], format="mixed", errors="coerce").dropna()
            archivos.binario(CARPETA_CBOE / f"{i}_History.csv", b)
            res[i] = f"hasta {fechas.max():%Y-%m-%d}"
        except Exception as e:
            res[i] = f"error {type(e).__name__}: {e}"
    log("  Cboe: " + ", ".join(f"{k} {v}" for k, v in res.items()))
    return res


def estado():
    h = _historia()
    if h.empty:
        return dict(filas=0)
    ult = pd.Timestamp(h["date"].iloc[-1])
    return dict(filas=len(h), desde=h["date"].iloc[0], hasta=h["date"].iloc[-1],
                dias_atras=int((pd.Timestamp.now().normalize() - ult).days),
                fuente="importado" if HISTORIA.exists() else "copia de GitHub")


def main(argv):
    orden = argv[1] if len(argv) > 1 else "estado"
    if orden == "bajar":
        print(json.dumps(bajar_dix(), indent=1))
        print(json.dumps(bajar_cboe(), indent=1))
    elif orden == "importar" and len(argv) > 2:
        print(json.dumps(importar(argv[2]), indent=1))
    elif orden == "estado":
        print(json.dumps(estado(), indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
