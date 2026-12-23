"""Opciones: importa el archivo DIX.csv de SqueezeMetrics que Miguel baja en su navegador y sube al proyecto.

El minero no baja este archivo solo. Miguel lo descarga de la página del DIX de SqueezeMetrics (si sigue
siendo gratis) y lo sube al chat; aquí se revisa y se une a la historia que ya hay.

Formato esperado (el del DIX.csv público): columnas date, price, dix, gex. Una fila por día de mercado;
date es el día de la sesión de contado (el dato se conoce después del cierre de ese día).

La historia guardada vive en raw/opciones/DIX.csv. La primera vez se arma con la copia pública de GitHub
(raw/opciones/espejo_lctl_DIX_VIX.csv, mismo DIX.csv hasta el 6 nov 2026) y luego se le suma lo importado.
Si un día está en los dos, gana el archivo importado (lo más nuevo).

Uso:
  python -m minero.data.opciones importar RUTA_DEL_ARCHIVO
  python -m minero.data.opciones estado
"""
import io
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from ..config import RAW_DIR
from .. import archivos

CARPETA = RAW_DIR / "opciones"
HISTORIA = CARPETA / "DIX.csv"
ESPEJO = CARPETA / "espejo_lctl_DIX_VIX.csv"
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
    archivos.texto(CARPETA / "ultima_importacion.json", json.dumps(r, indent=1))
    try:
        from .. import regimen
        regimen.diario.cache_clear(); regimen._MEMO.clear()
    except Exception:
        pass
    log(f"  DIX importado: {dias_nuevos} días nuevos, historia {r['desde']} a {r['hasta']} ({r['filas']} días)")
    return r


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
    if orden == "importar" and len(argv) > 2:
        print(json.dumps(importar(argv[2]), indent=1))
    elif orden == "estado":
        print(json.dumps(estado(), indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
