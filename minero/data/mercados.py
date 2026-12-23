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
from .. import archivos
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
            archivos.binario(p, b)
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


def serie_binance(sym, desde=None):
    """desde: date; si se da, solo se leen los archivos que cubren desde esa fecha (armado incremental)."""
    par = SPECS[sym]["par"]
    carpeta = RAW_DIR / "binance" / par
    def sirve(p):
        if desde is None:
            return True
        f = p.stem.split("-1m-")[1]                      # AAAA-MM o AAAA-MM-DD
        fin = (pd.Period(f, "M").end_time if len(f) == 7 else pd.Timestamp(f)).date()
        return fin >= desde
    partes = [_leer_zip_binance(p) for p in sorted(carpeta.glob(f"{par}-1m-*.zip")) if sirve(p)]
    partes += [_leer_zip_binance(p) for p in sorted((carpeta / "dias").glob(f"{par}-1m-*.zip")) if sirve(p)]
    if not partes:
        raise RuntimeError(f"{sym}: no hay archivos de Binance")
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
    limite = time.time() + 60 * float(os.environ.get("MINERO_MIN_DUKAS") or 1e9)   # sin la variable: sin límite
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
        archivos.binario(p, b or b"")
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


def serie_dukascopy(sym, desde=None):
    carpeta = RAW_DIR / "dukascopy" / sym
    div = 10 ** SPECS[sym]["decimales"]
    partes = []
    for p in sorted(carpeta.glob("*/*.bi5")):
        y = int(p.parent.name); m = int(p.stem[:2]); dd = int(p.stem[2:])
        if desde is not None and date(y, m, dd) < desde:
            continue
        x = _leer_bi5(p, date(y, m, dd), div)
        if x is not None and len(x):
            partes.append(x)
    return pd.concat(partes, ignore_index=True)



# ---------------------------------------------------------------- HistData (forex)
HISTDATA = "https://www.histdata.com"


def _histdata_zip(par, anio, mes=None):
    """Pide un archivo de velas de 1 minuto (ASCII) a HistData. La página da un token y el archivo sale
    de un POST a get.php con ese token. Devuelve los bytes del zip o None si no hay archivo."""
    import http.cookiejar
    import re
    import urllib.parse
    ruta = f"/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{par.lower()}/{anio}" + (f"/{mes}" if mes else "")
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    ult = None
    for k in range(4):
        try:
            html = op.open(urllib.request.Request(HISTDATA + ruta, headers=UA), timeout=60).read().decode("utf-8", "ignore")
            m = re.search(r'id="tk"\s+value="([^"]+)"', html) or re.search(r'name="tk"[^>]*value="([^"]+)"', html)
            if not m:
                return None
            datos = urllib.parse.urlencode(dict(tk=m.group(1), date=str(anio), datemonth=f"{anio}{mes:02d}" if mes else str(anio),
                                                platform="ASCII", timeframe="M1", fxpair=par.upper())).encode()
            hd = dict(UA, Origin=HISTDATA, Referer=HISTDATA + ruta)
            hd["Content-Type"] = "application/x-www-form-urlencoded"
            b = op.open(urllib.request.Request(HISTDATA + "/get.php", data=datos, headers=hd), timeout=120).read()
            if b[:2] == b"PK":
                return b
            ult = f"respuesta sin zip ({len(b)} bytes)"
        except Exception as e:
            ult = f"{type(e).__name__}: {e}"
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"HistData {par} {anio}{'-' + str(mes) if mes else ''}: {ult}")


def descargar_histdata(sym, log=print, desde=2017):
    carpeta = RAW_DIR / "histdata" / sym
    carpeta.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    pedidos = [(a, None) for a in range(desde, hoy.year)]
    # el año en curso va por meses; el mes actual y el anterior se vuelven a pedir siempre
    pedidos += [(hoy.year, m) for m in range(1, hoy.month + 1)]
    n = 0; vacios = []
    for a, m in pedidos:
        p = carpeta / (f"{a}.zip" if m is None else f"{a}{m:02d}.zip")
        reciente = m is not None and (hoy.year * 12 + hoy.month) - (a * 12 + m) <= 1
        if p.exists() and p.stat().st_size > 0 and not reciente:
            continue
        b = _histdata_zip(SPECS[sym].get("par_histdata", sym), a, m)
        if b is None and m is None:
            # el año recién cerrado puede no estar todavía en un solo archivo: se piden sus meses
            for mm in range(1, 13):
                pm = carpeta / f"{a}{mm:02d}.zip"
                if pm.exists() and pm.stat().st_size > 0:
                    continue
                bm = _histdata_zip(SPECS[sym].get("par_histdata", sym), a, mm)
                if bm:
                    archivos.binario(pm, bm); n += 1
            continue
        if b is None:
            vacios.append(f"{a}-{m:02d}" if m else str(a))
            continue
        archivos.binario(p, b); n += 1
        time.sleep(1.0)
    log(f"  {sym}: {n} archivos nuevos de HistData" + (f" (sin archivo todavía: {', '.join(vacios)})" if vacios else ""))
    return n


def serie_histdata(sym, desde=None):
    carpeta = RAW_DIR / "histdata" / sym
    partes = []
    for p in sorted(carpeta.glob("*.zip")):
        if desde is not None:
            f = p.stem                                   # AAAA o AAAAMM
            fin = date(int(f), 12, 31) if len(f) == 4 else pd.Period(f"{f[:4]}-{f[4:]}", "M").end_time.date()
            if fin < desde:
                continue
        with zipfile.ZipFile(p) as z:
            for nombre in z.namelist():
                if not nombre.lower().endswith(".csv"):
                    continue
                x = pd.read_csv(z.open(nombre), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"],
                                dtype={"t": str})
                partes.append(x)
    if not partes:
        raise RuntimeError(f"{sym}: no hay archivos de HistData")
    d = pd.concat(partes, ignore_index=True)
    # HistData da la hora del este de EE. UU. sin horario de verano (UTC-5 fija)
    ts = pd.to_datetime(d["t"], format="%Y%m%d %H%M%S") + pd.Timedelta(hours=5)
    return pd.DataFrame({"ts": ts.dt.tz_localize("UTC"), "o": d["o"].astype(float), "h": d["h"].astype(float),
                         "l": d["l"].astype(float), "c": d["c"].astype(float), "v": d["v"].astype(float)})

# ---------------------------------------------------------------- almacén
def _fuente(sym):
    """Cripto sale de Binance. Forex sale de HistData: Dukascopy no responde desde GitHub Actions
    (HTTP 503 y cortes), aunque su descarga queda disponible con MINERO_FOREX=dukascopy."""
    if SPECS[sym]["clase"] == "cripto":
        return "binance"
    return os.environ.get("MINERO_FOREX", SPECS[sym].get("fuente", "histdata"))


def construir(sym, log=print, completo=False):
    """Arma store/{SYM}_M1.parquet. Si el almacén ya existe, solo vuelve a leer los archivos crudos de los
    últimos días y los une a lo que ya estaba (antes leía todos los zips en cada corrida).
    completo=True lo arma desde cero."""
    clase = SPECS[sym]["clase"]
    fuente = _fuente(sym)
    ruta = STORE_DIR / f"{sym}_M1.parquet"
    previo, corte = None, None
    if ruta.exists() and not completo:
        try:
            meta_prev = json.loads((STORE_DIR / f"{sym}_meta.json").read_text(encoding="utf-8"))
            previo = pd.read_parquet(ruta)
            if previo.empty or meta_prev.get("fuente") != fuente:   # otra fuente: se arma desde cero
                previo = None
            else:
                # medianoche de Nueva York 3 días antes del último dato: lo posterior se vuelve a leer
                corte = (previo["ts"].max() - pd.Timedelta(days=3)).normalize()
        except Exception as e:
            log(f"  {sym}: no se pudo leer el almacén ({e}); se arma desde cero")
            previo = None
    desde = corte.date() - timedelta(days=1) if corte is not None else None
    s = serie_binance(sym, desde) if fuente == "binance" else serie_histdata(sym, desde) if fuente == "histdata" else serie_dukascopy(sym, desde)
    # duplicados en UTC, antes de pasar a Nueva York: en noviembre la hora 1:00-2:00 ocurre dos veces en NY
    # y quitar duplicados en hora local borraba 60 velas reales por año (C9)
    s = s.dropna().drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    s["ts"] = s["ts"].dt.tz_convert(NY).dt.tz_localize(None)
    s = s[(s[["o", "h", "l", "c"]] > 0).all(axis=1)]
    s["h"] = s[["o", "h", "l", "c"]].max(axis=1)
    s["l"] = s[["o", "h", "l", "c"]].min(axis=1)
    s["raw_c"] = s["c"]
    s["tday"] = _tday(s["ts"])
    s["mod"] = (s["ts"].dt.hour * 60 + s["ts"].dt.minute).astype(np.int16)
    s["seg"] = 0
    s = s.reset_index(drop=True)
    if previo is not None:
        s = s[s["ts"] >= corte]
        s = pd.concat([previo[previo["ts"] < corte][s.columns], s], ignore_index=True)
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".parquet.tmp")
    s.to_parquet(tmp, index=False)
    os.replace(tmp, ruta)
    meta = dict(sym=sym, clase=clase, fuente=fuente,
                filas=len(s), desde=str(s.ts.min()), hasta=str(s.ts.max()), sesiones=int(s.tday.nunique()),
                actualizaciones=[dict(fecha=str(pd.Timestamp.now())[:19], hasta=str(s.ts.max()))])
    (STORE_DIR / f"{sym}_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    log(f"  {sym}: {len(s):,} velas de 1 minuto, {meta['desde'][:10]} a {meta['hasta'][:16]}".replace(",", "."))
    return meta


def actualizar(sym, log=print):
    """Baja lo que falta y rearma el almacén. Devuelve lo mismo que data.actualizar.actualizar."""
    from ..config import ESTADO_DIR
    marca = ESTADO_DIR / "datos" / "mercados.json"   # hasta dónde llegaba cada mercado (se guarda en el repo)
    try:
        hasta_antes = json.loads(marca.read_text(encoding="utf-8")).get(sym)
    except FileNotFoundError:
        hasta_antes = None
    except Exception as e:
        log(f"  {sym}: no se pudo leer {marca.name} ({e})")
        hasta_antes = None
    f = _fuente(sym)
    error = None
    try:
        if f == "binance":
            descargar_binance(sym, log)
        elif f == "histdata":
            descargar_histdata(sym, log)
        else:
            descargar_dukascopy(sym, log)
    except Exception as e:
        # si la fuente se cae, el almacén se arma igual con lo ya bajado (la caché guarda raw/, no store/)
        error = f"{type(e).__name__}: {e}"
        log(f"  {sym}: la descarga falló ({error}); se arma con lo ya bajado")
    m = construir(sym, log)
    if hasta_antes:
        d = pd.read_parquet(STORE_DIR / f"{sym}_M1.parquet", columns=["ts"])
        nuevas = int((d["ts"] > pd.Timestamp(hasta_antes)).sum())
    else:
        nuevas = m["filas"]
    try:
        todo = json.loads(marca.read_text(encoding="utf-8")) if marca.exists() else {}
        todo[sym] = m["hasta"]
        marca.parent.mkdir(parents=True, exist_ok=True)
        archivos.texto(marca, json.dumps(todo, indent=1))
    except Exception as e:
        log(f"  {sym}: no se pudo guardar {marca.name} ({e})")
    return dict(sym=sym, nuevas_barras=max(0, nuevas), hasta=m["hasta"], fuente=m["fuente"], rolls=0, error=error)


if __name__ == "__main__":
    malos = []
    for sym in (sys.argv[1:] or ["BTC", "ETH", "EURUSD", "GBPUSD", "USDJPY"]):
        t0 = time.time()
        try:
            r = actualizar(sym)
            print(sym, r, f"{time.time() - t0:.0f} s", flush=True)
            if r.get("error"):
                malos.append(sym)
        except Exception as e:
            malos.append(sym)
            print(f"{sym}: falló ({e})", flush=True)
    if malos:
        sys.exit(f"sin datos nuevos para: {', '.join(malos)}")
