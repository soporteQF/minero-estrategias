"""Cripto y forex: descarga gratis las velas de 1 minuto y arma el almacén con el mismo formato que NQ.

Fuentes:
  * Cripto (BTC, ETH): data.binance.vision, el archivo público de Binance. Un zip por mes de velas de
    1 minuto del par al contado contra USDT (BTCUSDT, ETHUSDT) y, para el mes en curso, un zip por día.
    El precio al contado sigue de cerca al del perpetuo.
  * Forex (EURUSD, GBPUSD, USDJPY): el archivo público de Dukascopy, un archivo por día con las velas
    de 1 minuto del precio BID (formato bi5: LZMA con registros de 24 bytes).

Todo se guarda en raw/binance y raw/dukascopy; cada corrida solo baja lo que falta y vuelve a armar
store/{SYM}_M1.parquet. Las horas se pasan a Nueva York y la sesión (tday) corta a las 18:00, igual
que en futuros, para que los indicadores del día (apertura de las 9:30, cierre previo, zona de ruido)
signifiquen lo mismo en todos los mercados.

Uso:  python -m minero.data.mercados BTC ETH EURUSD GBPUSD USDJPY
"""
import io
import json
import lzma
import struct
import sys
import os
import time
import zipfile
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import numpy as np
import pandas as pd
from ..config import RAW_DIR, STORE_DIR, SPECS
from .build import _tday

NY = "America/New_York"
BINANCE = "https://data.binance.vision/data/spot"
DUKAS = "https://datafeed.dukascopy.com/datafeed"
UA = {"User-Agent": "Mozilla/5.0 (minero)"}


def _bajar(url, intentos=4, espera=1.5):
    ult = None
    for k in range(intentos):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            ult = f"HTTP {e.code}"
        except Exception as e:
            ult = f"{type(e).__name__}: {e}"
        time.sleep(espera * (k + 1) ** 2)
    raise RuntimeError(f"no se pudo bajar {url} ({ult})")


# ---------------------------------------------------------------- Binance
def _meses(desde, hasta):
    a = pd.Period(desde, "M"); b = pd.Period(hasta, "M")
    return [str(p) for p in pd.period_range(a, b, freq="M")]


def descargar_binance(sym, log=print):
    par = SPECS[sym]["par"]
    carpeta = RAW_DIR / "binance" / par
    carpeta.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    ultimo_mes = (pd.Period(hoy, "M") - 1)
    pend = []
    for m in _meses(SPECS[sym]["desde"], str(ultimo_mes)):
        p = carpeta / f"{par}-1m-{m}.zip"
        if not p.exists():
            pend.append((f"{BINANCE}/monthly/klines/{par}/1m/{par}-1m-{m}.zip", p))
    # días del mes en curso (y del anterior, por si su archivo mensual todavía no está publicado)
    inicio = date(hoy.year, hoy.month, 1) - timedelta(days=31)
    d = inicio
    while d < hoy:
        p = carpeta / "dias" / f"{par}-1m-{d.isoformat()}.zip"
        if not p.exists():
            pend.append((f"{BINANCE}/daily/klines/{par}/1m/{par}-1m-{d.isoformat()}.zip", p))
        d += timedelta(days=1)
    (carpeta / "dias").mkdir(exist_ok=True)

    def uno(t):
        url, p = t
        b = _bajar(url)
        if b:
            p.write_bytes(b)
            return 1
        return 0
    with ThreadPoolExecutor(8) as ex:
        n = sum(ex.map(uno, pend))
    log(f"  {sym}: {n} archivos nuevos de Binance ({len(pend) - n} todavía no publicados)")
    return n


def _leer_zip_binance(p):
    with zipfile.ZipFile(p) as z:
        nombre = z.namelist()[0]
        df = pd.read_csv(z.open(nombre), header=None, usecols=[0, 1, 2, 3, 4, 5])
    if df.iloc[0, 0] == "open_time" or isinstance(df.iloc[0, 0], str):
        df = df.iloc[1:].astype(float)
    t = df[0].astype("int64")
    # desde 2025 Binance publica el contado en microsegundos
    t = np.where(t > 10**14, t // 1000, t)
    ts = pd.to_datetime(t, unit="ms", utc=True)
    return pd.DataFrame({"ts": ts, "o": df[1].astype(float), "h": df[2].astype(float), "l": df[3].astype(float),
                         "c": df[4].astype(float), "v": df[5].astype(float)})


def serie_binance(sym):
    par = SPECS[sym]["par"]
    carpeta = RAW_DIR / "binance" / par
    partes = [_leer_zip_binance(p) for p in sorted(carpeta.glob(f"{par}-1m-*.zip"))]
    partes += [_leer_zip_binance(p) for p in sorted((carpeta / "dias").glob(f"{par}-1m-*.zip"))]
    return pd.concat(partes, ignore_index=True)


# ---------------------------------------------------------------- Dukascopy
def _dias_forex(desde=date(2017, 1, 1)):
    d = desde; hoy = date.today()
    while d < hoy:
        if d.weekday() != 5:   # el sábado no hay mercado
            yield d
        d += timedelta(days=1)


def descargar_dukascopy(sym, log=print, desde=date(2017, 1, 1)):
    carpeta = RAW_DIR / "dukascopy" / sym
    pend = []
    for d in _dias_forex(desde):
        p = carpeta / str(d.year) / f"{d.month:02d}{d.day:02d}.bi5"
        # el día de hoy y el de ayer se vuelven a bajar hasta que estén completos
        if not p.exists() or (date.today() - d).days <= 2:
            pend.append((d, p))

    fallos = []
    # presupuesto de tiempo: lo que no alcance se baja en la próxima corrida (lo bajado queda guardado)
    limite = time.time() + 60 * float(os.environ.get("MINERO_MIN_DUKAS", "0") or 1e9)
    sin_tiempo = []

    def uno(t):
        d, p = t
        if time.time() > limite:
            sin_tiempo.append(d)
            return 0
        url = f"{DUKAS}/{sym}/{d.year}/{d.month - 1:02d}/{d.day:02d}/BID_candles_min_1.bi5"
        try:
            b = _bajar(url, intentos=5, espera=2.0)
        except RuntimeError as e:
            # no se escribe nada: el día se vuelve a pedir en la próxima corrida
            fallos.append(str(e))
            return 0
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b or b"")
        return 1 if b else 0
    # Dukascopy corta si se le pide mucho a la vez: pocos hilos
    with ThreadPoolExecutor(int(os.environ.get("MINERO_HILOS_DUKAS", "4"))) as ex:
        n = sum(ex.map(uno, pend))
    log(f"  {sym}: {n} días nuevos de Dukascopy ({len(pend)} pedidos, {len(fallos)} fallaron, {len(sin_tiempo)} quedan para la próxima)")
    if fallos:
        log(f"    ejemplo de fallo: {fallos[0]}")
    if sin_tiempo:
        raise RuntimeError(f"{sym}: faltan {len(sin_tiempo)} días de Dukascopy; se siguen bajando en la próxima corrida")
    hechos = len(pend) - len(sin_tiempo)
    if hechos and len(fallos) > 0.2 * hechos:
        raise RuntimeError(f"{sym}: Dukascopy no respondió en {len(fallos)} de {len(pend)} días")
    return n


def _leer_bi5(p, d, div):
    b = p.read_bytes()
    if not b:
        return None
    raw = lzma.decompress(b)
    n = len(raw) // 24
    a = np.frombuffer(raw[: n * 24], dtype=np.dtype([("t", ">i4"), ("o", ">i4"), ("c", ">i4"), ("l", ">i4"),
                                                       ("h", ">i4"), ("v", ">f4")]))
    base = pd.Timestamp(d.year, d.month, d.day, tz="UTC")
    ts = base + pd.to_timedelta(a["t"].astype(np.int64), unit="s")
    out = pd.DataFrame({"ts": ts, "o": a["o"] / div, "h": a["h"] / div, "l": a["l"] / div, "c": a["c"] / div,
                        "v": a["v"].astype(float)})
    # Dukascopy rellena con velas planas y sin volumen las horas sin cotización
    return out[(out["v"] > 0) | (out["h"] > out["l"])]


def serie_dukascopy(sym):
    carpeta = RAW_DIR / "dukascopy" / sym
    div = 10 ** SPECS[sym]["decimales"]
    partes = []
    for p in sorted(carpeta.glob("*/*.bi5")):
        y = int(p.parent.name); m = int(p.stem[:2]); dd = int(p.stem[2:])
        x = _leer_bi5(p, date(y, m, dd), div)
        if x is not None and len(x):
            partes.append(x)
    return pd.concat(partes, ignore_index=True)


# ---------------------------------------------------------------- almacén
def construir(sym, log=print):
    clase = SPECS[sym]["clase"]
    s = serie_binance(sym) if clase == "cripto" else serie_dukascopy(sym)
    s["ts"] = s["ts"].dt.tz_convert(NY).dt.tz_localize(None)
    s = s.dropna().drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    s = s[(s[["o", "h", "l", "c"]] > 0).all(axis=1)]
    s["h"] = s[["o", "h", "l", "c"]].max(axis=1)
    s["l"] = s[["o", "h", "l", "c"]].min(axis=1)
    s["raw_c"] = s["c"]
    s["tday"] = _tday(s["ts"])
    s["mod"] = (s["ts"].dt.hour * 60 + s["ts"].dt.minute).astype(np.int16)
    s["seg"] = 0
    s = s.reset_index(drop=True)
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    s.to_parquet(STORE_DIR / f"{sym}_M1.parquet", index=False)
    meta = dict(sym=sym, clase=clase, fuente="binance" if clase == "cripto" else "dukascopy",
                filas=len(s), desde=str(s.ts.min()), hasta=str(s.ts.max()), sesiones=int(s.tday.nunique()),
                actualizaciones=[dict(fecha=str(pd.Timestamp.now())[:19], hasta=str(s.ts.max()))])
    (STORE_DIR / f"{sym}_meta.json").write_text(json.dumps(meta, indent=1))
    log(f"  {sym}: {len(s):,} velas de 1 minuto, {meta['desde'][:10]} a {meta['hasta'][:16]}".replace(",", "."))
    return meta


def actualizar(sym, log=print):
    """Baja lo que falta y rearma el almacén. Devuelve lo mismo que data.actualizar.actualizar."""
    antes = None
    p = STORE_DIR / f"{sym}_meta.json"
    if p.exists():
        antes = json.loads(p.read_text()).get("filas")
    if SPECS[sym]["clase"] == "cripto":
        descargar_binance(sym, log)
    else:
        descargar_dukascopy(sym, log)
    m = construir(sym, log)
    nuevas = m["filas"] - (antes or 0)
    return dict(sym=sym, nuevas_barras=max(0, nuevas), hasta=m["hasta"], fuente=m["fuente"], rolls=0)


if __name__ == "__main__":
    malos = []
    for sym in (sys.argv[1:] or ["BTC", "ETH", "EURUSD", "GBPUSD", "USDJPY"]):
        t0 = time.time()
        try:
            r = actualizar(sym)
            print(sym, r, f"{time.time() - t0:.0f} s", flush=True)
        except Exception as e:
            malos.append(sym)
            print(f"{sym}: falló ({e})", flush=True)
    if malos:
        sys.exit(f"sin datos nuevos para: {', '.join(malos)}")
