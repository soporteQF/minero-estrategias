"""Reúne tus exportaciones privadas en un solo archivo limpio por mercado. Al repositorio solo va con candado
(minero.data.candado_velas).

    python -m minero.data.limpias NQ --ninjatrader "C:\\exportes\\nt" --parquet "C:\\exportes\\raw_15y"

Escribe busqueda/{SYM}_limpias.parquet en MINERO_PRIVADO (por defecto, MINERO_DATA/privado). La próxima vez que se arme el almacén
(python -m minero.data.build), esas velas reemplazan a las públicas sesión por sesión, sin mover niveles ni
cambios de contrato. Sin el archivo, todo sigue como antes.

Donde hay de los dos, NinjaTrader gana. Las velas anteriores a --desde se dejan fuera (por defecto 2016-09-01: los
años 2011 a jul-2016 son el examen limpio y no deben entrar al almacén de búsqueda).
"""
import argparse
from pathlib import Path
import pandas as pd
from ..config import PRIVADO_DIR
from . import importar as imp
from .build import _tday, limpiar_sesiones

HORA_PARQUET = {"NQ": "America/New_York", "ES": "UTC", "YM": "UTC"}


def _ninjatrader(carpeta, sym):
    partes = []
    for a in sorted(Path(carpeta).glob(f"{sym} *.txt")):
        df, _ = imp.leer(a)
        partes.append((imp._contrato_de_nombre(a.name), imp.a_ny(df, "UTC", "cierre", 1)))
    return imp.frente(partes)[["ts", "o", "h", "l", "c", "v"]] if partes else None


def _parquet(carpeta, sym, zona):
    partes = []
    for a in sorted(Path(carpeta).glob(f"{sym.lower()}_1min_*.parquet")):
        d = pd.read_parquet(a)
        d.columns = [c.lower() for c in d.columns]
        d["ts"] = pd.to_datetime(d["date"] + " " + d["time"])
        partes.append(d.rename(columns=dict(open="o", high="h", low="l", close="c", volume="v"))[["ts", "o", "h", "l", "c", "v"]])
    if not partes:
        return None
    d = pd.concat(partes, ignore_index=True)
    if zona != "America/New_York":
        d["ts"] = d["ts"].dt.tz_localize(zona).dt.tz_convert("America/New_York").dt.tz_localize(None)
    return d


def reunir(sym, ninjatrader=None, parquet=None, desde="2016-09-01", zona=None):
    fuentes = [_ninjatrader(ninjatrader, sym) if ninjatrader else None,
               _parquet(parquet, sym, zona or HORA_PARQUET[sym]) if parquet else None]
    out = None
    for d in fuentes:
        if d is None:
            continue
        d = d[(d["ts"] >= pd.Timestamp(desde)) & (d[["o", "h", "l", "c"]] > 0).all(axis=1)].drop_duplicates("ts").sort_values("ts")
        d = limpiar_sesiones(d.assign(tday=_tday(d["ts"])).reset_index(drop=True))
        # la sesión entera sale de una sola fuente: la primera de la lista que la tenga completa (90 %)
        if out is not None:
            a = out.groupby("tday").size(); b = d.groupby("tday").size()
            mejor = [t for t in b.index if a.get(t, 0) < 0.9 * b[t]]
            d = pd.concat([out[~out["tday"].isin(mejor)], d[d["tday"].isin(mejor)]], ignore_index=True)
        out = d.sort_values(["tday", "ts"]).reset_index(drop=True)
    if out is None:
        raise ValueError(f"no encontré archivos de {sym}")
    ruta = PRIVADO_DIR / "busqueda" / f"{sym}_limpias.parquet"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    out[["ts", "o", "h", "l", "c", "v"]].to_parquet(ruta, index=False)
    return ruta, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Reúne tus exportaciones privadas en un archivo limpio por mercado")
    ap.add_argument("simbolo", choices=["NQ", "ES", "YM"])
    ap.add_argument("--ninjatrader"); ap.add_argument("--parquet"); ap.add_argument("--desde", default="2016-09-01")
    ap.add_argument("--zona", help="zona horaria de los parquet si no es la de siempre")
    a = ap.parse_args()
    ruta, d = reunir(a.simbolo, a.ninjatrader, a.parquet, a.desde, a.zona)
    print(ruta, len(d), "velas,", d["tday"].nunique(), "sesiones, de", d["ts"].min(), "a", d["ts"].max())
