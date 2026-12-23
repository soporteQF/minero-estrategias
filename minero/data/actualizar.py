"""Actualización diaria de datos: agrega las sesiones nuevas al almacén de 1 minuto.

Fuentes (se eligen en minero.json -> "datos" -> "fuentes"):
  * "github_nqdata": repositorio público mihaixc/nq-data (NQ de Yahoo, 1 min de la última semana y
    5 min de los últimos 60 días, un archivo por sesión). Funciona en la nube y en tu PC. Solo NQ.
  * "yfinance": descarga directa de Yahoo (NQ=F, ES=F, YM=F). Para tu PC (pip install yfinance).
  * "csv": una carpeta con CSV exportados de TradingView o NinjaTrader (timestamp,open,high,low,close,volume en hora NY).

Las sesiones que solo existen en 5 minutos se guardan como barras de 5 minutos (seg = 2): sirven para
señales M5 o mayores; la ejecución en esas sesiones es de 5 minutos en vez de 1.
En el cambio de contrato (roll) se ajusta toda la historia por proporción, igual que en build.py.
"""
import io
import json
import os
import urllib.request
import numpy as np
import pandas as pd
from ..config import STORE_DIR, RAW_DIR, EXTRA_DIR
from .build import _tday, _tercer_viernes
from ..config import clase_de

NQDATA = "https://raw.githubusercontent.com/mihaixc/nq-data/main/data"
YF = {"NQ": "NQ=F", "ES": "ES=F", "YM": "YM=F"}


def _get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode()


def _desde_nqdata(desde_ts):
    idx = _get(f"{NQDATA}/INDEX.md")
    archivos = [l.strip("- ").strip() for l in idx.splitlines() if l.strip().startswith("- data/")]
    por_dia = {}
    for a in archivos:
        nombre = a.split("/")[-1]           # NQ_2026-12-18_1m.csv
        fecha, tf = nombre[3:13], nombre[14:16]
        por_dia.setdefault(fecha, {})[tf] = a
    partes = []
    for fecha in sorted(por_dia):
        if pd.Timestamp(fecha) < (desde_ts - pd.Timedelta(days=1)).normalize():
            continue
        tf = "1m" if "1m" in por_dia[fecha] else "5m"
        txt = _get(f"https://raw.githubusercontent.com/mihaixc/nq-data/main/{por_dia[fecha][tf]}")
        d = pd.read_csv(io.StringIO(txt))
        d["ts"] = pd.to_datetime(d["time_et"])
        d["seg"] = 3 if tf == "1m" else 2
        partes.append(d)
    if not partes:
        return None
    d = pd.concat(partes, ignore_index=True)
    return pd.DataFrame({"ts": d["ts"], "o": d["open"], "h": d["high"], "l": d["low"], "c": d["close"],
                         "v": d["volume"].fillna(0), "seg": d["seg"]})


def _yf(sym, intervalo, periodo, seg):
    import yfinance as yf
    df = yf.download(YF[sym], interval=intervalo, period=periodo, prepost=True, progress=False, auto_adjust=False)
    if df is None or len(df) == 0:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    ts = df.index.tz_convert("America/New_York").tz_localize(None)
    return pd.DataFrame({"ts": ts, "o": df["Open"].values, "h": df["High"].values, "l": df["Low"].values,
                         "c": df["Close"].values, "v": df["Volume"].values, "seg": seg})


def _desde_yfinance(sym, desde_ts):
    """1 minuto de los últimos 7 días. Si al almacén le faltan más días (por ejemplo ES y YM, que solo
    tenían datos hasta octubre), también las velas de 5 minutos de los últimos 60 días para las sesiones
    que el minuto no cubre (seg = 2)."""
    d1 = _yf(sym, "1m", "7d", 3)
    if desde_ts is None or pd.Timestamp(desde_ts) >= pd.Timestamp.now() - pd.Timedelta(days=6):
        return d1
    d5 = _yf(sym, "5m", "60d", 2)
    if d5 is None:
        return d1
    if d1 is not None and len(d1):
        con_minuto = set(_tday(d1["ts"]).unique())
        d5 = d5[~_tday(d5["ts"]).isin(con_minuto).values]
        return pd.concat([d5, d1], ignore_index=True).sort_values("ts").reset_index(drop=True)
    return d5


def _desde_csv(sym, carpeta):
    partes = []
    for p in sorted((RAW_DIR / carpeta).glob(f"{sym}*.csv")):
        d = pd.read_csv(p)
        d.columns = [c.lower() for c in d.columns]
        partes.append(pd.DataFrame({"ts": pd.to_datetime(d["timestamp"]), "o": d["open"], "h": d["high"],
                                    "l": d["low"], "c": d["close"], "v": d.get("volume", 0), "seg": 3}))
    return pd.concat(partes, ignore_index=True) if partes else None


def limpiar(d, cierre_previo):
    """Quita picos falsos típicos de los datos gratuitos (por ejemplo, una apertura a 1.300 puntos del
    precio que se corrige en la misma vela). Un precio cuenta como pico si se aleja más de 15 veces el
    rango típico tanto del cierre anterior como del cierre de su propia vela."""
    d = d.copy().reset_index(drop=True)
    rango = float(np.median(d["h"] - d["l"])) or 1.0
    lim = 15 * max(rango, 1e-9)
    prev = np.r_[cierre_previo, d["c"].values[:-1]]
    o = d["o"].values.copy(); h = d["h"].values.copy(); l = d["l"].values.copy(); c = d["c"].values
    malo_o = (np.abs(o - prev) > lim) & (np.abs(o - c) > lim)
    o[malo_o] = prev[malo_o]
    tope = np.maximum(o, c) + lim; piso = np.minimum(o, c) - lim
    h = np.where(h > tope, np.maximum(o, c), h); l = np.where(l < piso, np.minimum(o, c), l)
    d["o"], d["h"], d["l"] = o, h, l
    return d


COLS_EXTRA = ["ts", "o", "h", "l", "c", "v", "seg"]


def _extra(sym):
    """Las barras nuevas guardadas en el repo: el archivo viejo {SYM}_extra.parquet (ya no se reescribe) más
    un archivo por mes, {SYM}_extra_AAAAMM.parquet."""
    partes = [pd.read_parquet(p) for p in [EXTRA_DIR / f"{sym}_extra.parquet"] + sorted(EXTRA_DIR.glob(f"{sym}_extra_*.parquet"))
              if p.exists()]
    if not partes:
        return None
    todo = pd.concat([x[COLS_EXTRA] for x in partes], ignore_index=True)
    todo = todo.drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)
    # una sesión con velas de 1 minuto no se mezcla con velas de 5 minutos de la misma sesión
    td = _tday(todo["ts"])
    con_minuto = set(td[todo["seg"] != 2].unique())
    return todo[~((todo["seg"] == 2) & td.isin(con_minuto))].reset_index(drop=True)


def _guardar_extra(sym, crudo):
    """Guarda lo nuevo en el archivo de su mes. Antes se reescribía un solo archivo con todo lo acumulado
    en cada corrida (el que más hacía crecer el historial de git); ahora solo cambia el mes en curso."""
    EXTRA_DIR.mkdir(parents=True, exist_ok=True)
    crudo = crudo[COLS_EXTRA]
    for mes, parte in crudo.groupby(crudo["ts"].dt.strftime("%Y%m")):
        p = EXTRA_DIR / f"{sym}_extra_{mes}.parquet"
        todo = parte if not p.exists() else pd.concat([pd.read_parquet(p)[COLS_EXTRA], parte], ignore_index=True)
        todo = todo.drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)
        tmp = p.with_suffix(".parquet.tmp")
        todo.to_parquet(tmp, index=False)
        os.replace(tmp, p)


def actualizar(sym, fuentes, log=print):
    """Agrega al almacén lo que haya de nuevo: primero lo ya guardado en estado/datos (para que un equipo
    recién preparado se ponga al día), después cada fuente en orden. 'error' dice si fallaron TODAS las
    fuentes externas que aplican a este símbolo (no es lo mismo que un día sin barras nuevas)."""
    total = 0; usadas = []; rolls = 0; hasta = None; fallos = []; probadas = 0
    ruta = STORE_DIR / f"{sym}_M1.parquet"
    almacen = pd.read_parquet(ruta)          # se lee y se escribe una sola vez (antes, una vez por fuente)
    cambios = []
    for f in ["extra"] + list(fuentes):
        r = _agregar(sym, f, log, almacen)
        total += r["nuevas_barras"]; rolls += r.get("rolls", 0); hasta = r["hasta"]
        if r["nuevas_barras"]:
            usadas.append(f)
            almacen = r.pop("almacen")
            cambios.append(r.pop("cambio"))
        if r.get("aplica") and f != "extra":
            probadas += 1
            if r.get("error"):
                fallos.append(f"{f}: {r['error']}")
    if cambios:
        from .. import archivos
        archivos.parquet(almacen, ruta)
        meta_p = STORE_DIR / f"{sym}_meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        meta.setdefault("actualizaciones", []).extend(cambios)
        meta["hasta"] = str(almacen["ts"].max()); meta["filas"] = len(almacen)
        archivos.texto(meta_p, json.dumps(meta, indent=1))
    error = "; ".join(fallos) if probadas and len(fallos) == probadas else None
    return dict(sym=sym, nuevas_barras=total, hasta=hasta, fuente=", ".join(usadas) or None, rolls=rolls,
                error=error, fallos_fuentes=fallos)


def _agregar(sym, f, log, s):
    """Lo nuevo de una fuente sobre el almacén s (en memoria). Si hay barras nuevas devuelve el almacén
    actualizado en 'almacen' y la línea para el meta en 'cambio'; no escribe nada."""
    ultimo = s["ts"].max()
    nuevo = None
    usada = f
    aplica = f == "extra" or (f == "github_nqdata" and sym == "NQ") or (f == "yfinance" and sym in YF) or f.startswith("csv:")
    try:
        if f == "extra":
            nuevo = _extra(sym)
        elif f == "github_nqdata" and sym == "NQ":
            nuevo = _desde_nqdata(ultimo)
        elif f == "yfinance" and sym in YF:
            nuevo = _desde_yfinance(sym, ultimo)
        elif f.startswith("csv:"):
            nuevo = _desde_csv(sym, f[4:])
    except Exception as e:
        log(f"  fuente {f} falló para {sym}: {type(e).__name__}: {e}")
        return dict(sym=sym, nuevas_barras=0, hasta=str(ultimo), fuente=None, aplica=aplica, error=f"{type(e).__name__}: {e}")
    if nuevo is None:
        return dict(sym=sym, nuevas_barras=0, hasta=str(ultimo), fuente=None, aplica=aplica)
    nuevo = nuevo.dropna(subset=["o", "h", "l", "c"])
    nuevo = nuevo.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    if f != "extra" and len(nuevo):
        # se guarda todo lo bajado, también lo anterior al final del almacén: así una corrida que arma los
        # datos desde cero (GitHub Actions) rellena con esas velas el hueco entre los datos crudos y hoy
        _guardar_extra(sym, nuevo)
    nuevo = nuevo[nuevo["ts"] > ultimo].reset_index(drop=True)
    if nuevo.empty:
        return dict(sym=sym, nuevas_barras=0, hasta=str(ultimo), fuente=usada, aplica=aplica)
    nuevo = limpiar(nuevo, float(s["raw_c"].iloc[-1]))
    nuevo["raw_c"] = nuevo["c"]
    nuevo["tday"] = _tday(nuevo["ts"])
    if clase_de(sym) == "indices":
        # sin sesiones de sábado o domingo (impresiones sueltas con el mercado cerrado); las sesiones
        # cortas de feriado las quita m1() al cargar, mirando la sesión entera y no solo lo nuevo
        dow = pd.to_datetime(nuevo["tday"].astype(str), format="%Y%m%d").dt.day_of_week
        nuevo = nuevo[dow.values < 5].reset_index(drop=True)
        if nuevo.empty:
            return dict(sym=sym, nuevas_barras=0, hasta=str(ultimo), fuente=usada, aplica=aplica)
    nuevo["mod"] = (nuevo["ts"].dt.hour * 60 + nuevo["ts"].dt.minute).astype(np.int16)
    # roll: salto en el borde de sesión (cierre 17:00 -> apertura 18:00) cerca del vencimiento trimestral.
    # El almacén está en el nivel del contrato vigente (sin ajustar en su último tramo), así que un roll
    # obliga a reajustar toda la historia por la proporción del salto.
    ult_raw = float(s["raw_c"].iloc[-1]); ult_tday = int(s["tday"].iloc[-1])
    rolls = []
    previo_c, previo_tday = ult_raw, ult_tday
    prev_ts = s["ts"].iloc[-1]
    for i in range(len(nuevo)):
        td = int(nuevo["tday"].iloc[i])
        if td != previo_tday:
            ts = nuevo["ts"].iloc[i]
            tv = _tercer_viernes(ts.year, ts.month) if ts.month in (3, 6, 9, 12) else None
            cerca = tv is not None and (tv - pd.Timedelta(days=14)) <= ts <= tv
            salto = float(nuevo["o"].iloc[i]) / previo_c
            pausa = (ts - prev_ts).total_seconds() / 60 if prev_ts is not None else 1e9
            # un roll del índice sube el precio 0,4 % a 2 % (el contrato siguiente cotiza más caro) y aparece
            # justo en la reapertura normal de las 18:00; un salto tras un hueco de datos no se toma como roll
            if cerca and 1.004 <= salto <= 1.02 and pausa <= 90:
                rolls.append(dict(i=i, ratio=salto, ts=str(ts)))
            previo_tday = td
        previo_c = float(nuevo["c"].iloc[i]); prev_ts = nuevo["ts"].iloc[i]
    factor_hist = 1.0
    for rl in rolls:
        factor_hist *= rl["ratio"]
        # lo nuevo anterior al roll también se ajusta
        for col in ("o", "h", "l", "c"):
            nuevo.loc[: rl["i"] - 1, col] = nuevo.loc[: rl["i"] - 1, col] * rl["ratio"]
    if factor_hist != 1.0:
        s = s.copy()
        for col in ("o", "h", "l", "c"):
            s[col] = s[col] * factor_hist
    nuevo["h"] = nuevo[["o", "h", "l", "c"]].max(axis=1)
    nuevo["l"] = nuevo[["o", "h", "l", "c"]].min(axis=1)
    out = pd.concat([s, nuevo[s.columns.intersection(nuevo.columns)]], ignore_index=True)
    out["v"] = out["v"].fillna(0)
    cambio = dict(fecha=str(pd.Timestamp.now())[:19], fuente=usada, barras=len(nuevo), hasta=str(nuevo["ts"].max()), rolls=rolls)
    return dict(sym=sym, nuevas_barras=len(nuevo), hasta=str(nuevo["ts"].max()), fuente=usada, rolls=len(rolls), aplica=aplica,
                almacen=out, cambio=cambio)
