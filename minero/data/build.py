"""Construye las series continuas de 1 minuto (NQ, ES, YM) a partir de los datos públicos.

Fuentes (gratis, ver README):
  * raw/usidx: contratos individuales 2017 - mar 2024 (formato MT5, hora UTC).
  * raw/bars:  serie continua sin ajustar 2024-06 - 2026-10 (hora de Nueva York).

Salida: store/{SYM}_M1.parquet con columnas
  ts (hora NY, sin zona), o, h, l, c, v, raw_c, tday (AAAAMMDD de la sesión), mod (minuto del día NY), seg.
Los precios se ajustan por proporción en cada cambio de contrato (roll) para que los
indicadores de varios días no salten. Los resultados se miden en % y no dependen del ajuste.
"""
import re
import sys
import json
import numpy as np
import pandas as pd
from pathlib import Path
from ..config import RAW_DIR, STORE_DIR

MES = {"H": 3, "M": 6, "U": 9, "Z": 12}
NY = "America/New_York"


def _tday(ts_et: pd.Series) -> pd.Series:
    """Sesión de futuros: de 18:00 del día anterior a 17:00. Se etiqueta con la fecha del día de cierre."""
    return (ts_et + pd.Timedelta(hours=6)).dt.strftime("%Y%m%d").astype(int)


def _leer_contrato(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep="\t")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    ts = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S").dt.tz_localize("UTC")
    out = pd.DataFrame({
        "ts": ts,
        "o": df["open"].astype(float), "h": df["high"].astype(float),
        "l": df["low"].astype(float), "c": df["close"].astype(float),
        "v": df["vol"].astype(float),
    })
    # duplicados y orden en UTC, y recién después a hora de NY: en noviembre la hora 1:00-2:00 de NY ocurre
    # dos veces y quitar duplicados en hora local borraba esas 60 velas reales cada año (C9)
    out = out.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    out["ts"] = out["ts"].dt.tz_convert(NY).dt.tz_localize(None)
    return out


def _contratos(sym: str):
    carpeta = RAW_DIR / "usidx" / sym
    lista = []
    for p in carpeta.glob(f"{sym}*.csv"):
        m = re.match(rf"{sym}([HMUZ])(\d+)\.csv", p.name)
        if not m:
            continue
        anio = int(m.group(2)[:4])  # "20201" es un error de nombre del repositorio: 2021
        if m.group(2) == "20201":
            anio = 2021
        lista.append(((anio, MES[m.group(1)]), p))
    return sorted(lista)


def _fecha_roll(anio, mes):
    """Convención de CME para índices: se pasa al siguiente contrato 8 días antes del vencimiento
    (tercer viernes), es decir, el jueves de la semana anterior."""
    return int((_tercer_viernes(anio, mes) - pd.Timedelta(days=8)).strftime("%Y%m%d"))


def serie_usidx(sym: str):
    """Une los contratos en una serie del contrato del frente según el calendario de roll de CME."""
    lista = _contratos(sym)
    piezas, rolls = [], []
    prev_d, prev_k, desde = None, None, 0
    for clave, p in lista:
        d = _leer_contrato(p)
        d = d[(d[["o", "h", "l", "c"]] > 0).all(axis=1)]
        d["tday"] = _tday(d["ts"])
        hasta = _fecha_roll(*clave)
        tramo = d[(d["tday"] >= desde) & (d["tday"] < hasta)].copy()
        if len(tramo) == 0:
            desde = hasta
            continue
        if prev_d is not None:
            ult = piezas[-1]["tday"].max()
            a = prev_d[prev_d["tday"] == ult].set_index("ts")["c"]
            b = d[d["tday"] == ult].set_index("ts")["c"]
            comun = a.index.intersection(b.index)
            if len(comun) >= 10:
                r = float(np.median(b[comun] / a[comun]))
            else:
                r = float(tramo["o"].iloc[0] / piezas[-1]["c"].iloc[-1])
            rolls.append(dict(de=str(prev_k), a=str(clave), tday=int(tramo["tday"].min()), ratio=r, comunes=int(len(comun))))
        piezas.append(tramo)
        prev_d, prev_k, desde = d, clave, hasta
    s = pd.concat(piezas, ignore_index=True)
    s["raw_c"] = s["c"]
    factor = np.ones(len(s))
    for rl in rolls:
        factor[s["tday"].values < rl["tday"]] *= rl["ratio"]
    for col in ["o", "h", "l", "c"]:
        s[col] = s[col] * factor
    return s, rolls


def _tercer_viernes(anio, mes):
    d = pd.Timestamp(anio, mes, 1)
    off = (4 - d.weekday()) % 7
    return d + pd.Timedelta(days=off + 14)


def serie_bars(path: Path):
    """Serie continua sin ajustar (2024-2026). Detecta los saltos de roll cerca del vencimiento trimestral."""
    df = pd.read_csv(path)
    ts = pd.to_datetime(df["datetime"], utc=True)
    s = pd.DataFrame({"ts": ts, "o": df["open"].astype(float), "h": df["high"].astype(float),
                      "l": df["low"].astype(float), "c": df["close"].astype(float),
                      "v": pd.to_numeric(df["volume"], errors="coerce")})
    s = s.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)   # en UTC (ver _leer_contrato)
    s["ts"] = s["ts"].dt.tz_convert(NY).dt.tz_localize(None)
    s["tday"] = _tday(s["ts"])
    ret = np.log(s["o"].values[1:] / s["c"].values[:-1])
    rolls = []
    for anio in range(s.ts.dt.year.min(), s.ts.dt.year.max() + 1):
        for mes in (3, 6, 9, 12):
            tv = _tercer_viernes(anio, mes)
            ventana = (s["ts"].values[1:] >= np.datetime64(tv - pd.Timedelta(days=12))) & \
                      (s["ts"].values[1:] <= np.datetime64(tv))
            idx = np.where(ventana)[0]
            if len(idx) == 0:
                continue
            j = idx[np.argmax(ret[idx])]
            # el roll del índice SUBE el precio 0,3 % a 2 % (contrato siguiente más caro); un salto de
            # 1 minuto así es raro fuera del roll. Los saltos a la baja no se toman como roll.
            if 0.003 < ret[j] < 0.02:
                rolls.append(dict(tday=int(s["tday"].values[j + 1]), i=int(j + 1), ratio=float(np.exp(ret[j])),
                                  ts=str(s["ts"].values[j + 1])))
    s["raw_c"] = s["c"]
    factor = np.ones(len(s))
    for rl in rolls:
        factor[: rl["i"]] *= rl["ratio"]
    for col in ["o", "h", "l", "c"]:
        s[col] = s[col] * factor
    for rl in rolls:
        rl.pop("i")
    return s, rolls


FUENTES_BARS = {"NQ": "NQ_1min_continuous.csv.gz", "ES": "ES_1min_2025-06-20_2026-10-09_stitched.csv"}


def construir(sym: str):
    s1, r1 = serie_usidx(sym)
    s1["seg"] = 0
    partes = [s1]
    meta = dict(sym=sym, rolls_2017_2024=r1)
    if sym in FUENTES_BARS and (RAW_DIR / "bars" / FUENTES_BARS[sym]).exists():
        s2, r2 = serie_bars(RAW_DIR / "bars" / FUENTES_BARS[sym])
        s2 = s2[s2["ts"] > s1["ts"].max()]
        # nivel: el tramo viejo se escala para empalmar con el nuevo (hay un hueco sin datos entre ambos)
        k = s2["c"].iloc[0] / s1["c"].iloc[-1]
        meta["empalme"] = dict(ultimo_viejo=str(s1["ts"].max()), primero_nuevo=str(s2["ts"].min()), escala_tramo_viejo=float(k))
        for col in ["o", "h", "l", "c"]:
            s1[col] = s1[col] * k
        s2["seg"] = 1
        partes = [s1, s2]
        meta["rolls_2024_2026"] = r2
    s = pd.concat(partes, ignore_index=True)
    s["mod"] = (s["ts"].dt.hour * 60 + s["ts"].dt.minute).astype(np.int16)
    s["v"] = s["v"].fillna(0)
    # limpieza: barras imposibles
    s["h"] = s[["o", "h", "l", "c"]].max(axis=1)
    s["l"] = s[["o", "h", "l", "c"]].min(axis=1)
    # cada parte ya viene sin duplicados y en orden de UTC; ordenar o quitar duplicados por la hora de NY
    # mezclaría o borraría la hora repetida de noviembre
    s = s.reset_index(drop=True)
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    s.to_parquet(STORE_DIR / f"{sym}_M1.parquet", index=False)
    meta.update(filas=len(s), desde=str(s.ts.min()), hasta=str(s.ts.max()), sesiones=int(s.tday.nunique()))
    (STORE_DIR / f"{sym}_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


if __name__ == "__main__":
    for sym in (sys.argv[1:] or ["NQ", "ES", "YM"]):
        m = construir(sym)
        print(sym, m["filas"], m["desde"], m["hasta"], m["sesiones"], "rolls:", len(m["rolls_2017_2024"]), len(m.get("rolls_2024_2026", [])))
