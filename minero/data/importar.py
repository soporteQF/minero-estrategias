"""Importa velas exportadas de tus plataformas (NinjaTrader, TradingView, Sierra Chart, Databento u otra)
para rellenar los huecos del almacén. Gratis: solo usa lo que tú exportas.

    python -m minero.data.importar ARCHIVO [ARCHIVO ...] --simbolo NQ
    python -m minero.data.importar "C:\\exportes\\NQ 06-24.Last.txt" "C:\\exportes\\NQ 09-24.Last.txt" --simbolo NQ

Formatos que reconoce solo:
  * NinjaTrader 8 (Herramientas > Datos históricos > Exportar): 'AAAAMMDD HHMMSS;apertura;máximo;mínimo;cierre;volumen'.
    Marca la hora de CIERRE de cada vela.
  * TradingView (Exportar datos del gráfico): 'time,open,high,low,close,Volume'. Marca la hora de APERTURA.
  * Cualquier CSV con columnas de fecha/hora, open, high, low, close (o last) y volume (Sierra Chart, Databento...).
    Si trae una columna 'symbol' con varios contratos (Databento), toma el de más volumen de cada sesión.

La zona horaria y si la hora marca la apertura o el cierre de la vela se detectan solos: se prueban las
combinaciones y se elige la que mejor calza con las velas que ya tenemos (o, si no hay solape, la que deja
la pausa diaria de 17:00 a 18:00 de Nueva York vacía). También se pueden fijar con --zona y --marca.

Varios archivos de contratos sueltos (NQ 06-24, NQ 09-24...): se arma el contrato del frente con el
calendario de CME (se cambia 8 días antes del vencimiento) y se mide la proporción de cada roll en las velas
que ambos contratos comparten. Una serie continua sin ajustar (NQ1! de TradingView): los rolls se detectan
por el salto. No exportes series ajustadas (back-adjust): el minero ajusta por proporción.

Resultado: MINERO_PRIVADO/importados/{SIMBOLO}_{desde}_{hasta}.parquet (se cierra con minero.data.candado_velas
y así GitHub Actions también lo usa) y un informe de calidad. La próxima vez que se armen los datos (build.py) esas
velas rellenan los huecos y reemplazan a las de 3 minutos.
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from ..config import PRIVADO_DIR, STORE_DIR
from .build import _tday, _tercer_viernes, ajustar_rolls, limpiar_sesiones

NY = "America/New_York"
ZONAS = [NY, "America/Chicago", "UTC", "America/Lima", "Europe/London", "Europe/Madrid", "America/Los_Angeles",
         "Asia/Tokyo", "Australia/Sydney"] + [f"Etc/GMT{h:+d}" for h in range(-12, 13) if h not in (0, 5)]
MESES = {"F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6, "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12}
CARPETA = PRIVADO_DIR / "importados"


# ---------------------------------------------------------------- lectura
def _contrato_de_nombre(nombre):
    """'NQ 06-24.Last.txt' -> (2024, 6); 'NQM24' / 'MNQM2024' -> (2024, 6); None si no se ve."""
    m = re.search(r"(\d{2})-(\d{2})", nombre)
    if m and 1 <= int(m.group(1)) <= 12:
        return 2000 + int(m.group(2)), int(m.group(1))
    # NQM24, MNQM2024, ESZ25 (un solo dígito, como NQ1! o NQM4, es ambiguo: se toma como serie continua)
    m = re.search(r"(?<![A-Z])M?(?:NQ|ES|YM)([FGHJKMNQUVXZ])(\d{4}|\d{2})(?![\d!])", nombre.upper())
    if m:
        a = m.group(2)
        anio = int(a) if len(a) == 4 else 2000 + int(a)
        return anio, MESES[m.group(1)]
    return None


def leer(path):
    """Lee un archivo exportado. Devuelve (DataFrame con ts sin zona, o, h, l, c, v [, symbol], info)."""
    path = Path(path)
    info = {"archivo": path.name}
    if path.suffix.lower() == ".parquet":
        return _columnas(pd.read_parquet(path), path, info, "Parquet")
    texto = path.read_bytes().decode("utf-8-sig", errors="replace")
    primera = texto.splitlines()[0] if texto else ""
    # NinjaTrader 8: sin encabezado, ';' y 'AAAAMMDD HHMMSS'
    if re.match(r"^\d{8} \d{6};", primera):
        d = pd.read_csv(io.StringIO(texto), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"])
        ts = pd.to_datetime(d["t"], format="%Y%m%d %H%M%S")
        info.update(formato="NinjaTrader 8", marca="cierre", zona=None)
        out = pd.DataFrame({"ts": ts, "o": d["o"], "h": d["h"], "l": d["l"], "c": d["c"], "v": d["v"]})
        return out, info
    sep = ";" if primera.count(";") > primera.count(",") else ("\t" if "\t" in primera else ",")
    return _columnas(pd.read_csv(io.StringIO(texto), sep=sep), path, info, "CSV")


def _columnas(d, path, info, formato):
    """Columnas de un CSV o Parquet con encabezado (open/high/low/close/volume y la hora)."""
    d.columns = [str(c).strip().lower().strip("<>") for c in d.columns]
    col = {}
    for k in d.columns:
        if k in ("open", "o", "apertura"):
            col["o"] = k
        elif k in ("high", "h", "máximo", "maximo"):
            col["h"] = k
        elif k in ("low", "l", "mínimo", "minimo"):
            col["l"] = k
        elif k in ("close", "c", "last", "cierre"):
            col["c"] = k
        elif k in ("volume", "vol", "v", "volumen", "tickvol"):
            col.setdefault("v", k)
    faltan = {"o", "h", "l", "c"} - set(col)
    if faltan:
        raise ValueError(f"{path.name}: no encuentro las columnas {sorted(faltan)} (hay {list(d.columns)})")
    # hora: una columna (time, datetime, timestamp, ts_event, date time) o fecha + hora por separado
    zona = None; marca = None
    tcol = next((k for k in ("time", "datetime", "timestamp", "ts_event", "date time", "fecha y hora") if k in d.columns), None)
    if tcol == "time" and any(k in d.columns for k in ("date", "fecha", "day")):
        tcol = None                                   # fecha y hora en columnas separadas
    if tcol is not None:
        bruto = d[tcol]
        if pd.api.types.is_numeric_dtype(bruto):
            escala = "s" if bruto.abs().max() < 1e11 else ("ms" if bruto.abs().max() < 1e14 else "ns")
            ts = pd.to_datetime(bruto, unit=escala, utc=True); zona = "UTC"
        else:
            ts = pd.to_datetime(bruto, utc=False, errors="coerce", format="mixed")
            if getattr(ts.dt, "tz", None) is not None:
                zona = "con desfase"
                ts = ts.dt.tz_convert(NY)
    else:
        fcol = next((k for k in ("date", "fecha", "day") if k in d.columns), None)
        hcol = next((k for k in ("time", "hora") if k in d.columns), None)
        if fcol is None:
            raise ValueError(f"{path.name}: no encuentro la columna de fecha/hora (hay {list(d.columns)})")
        txt = d[fcol].astype(str).str.strip() + (" " + d[hcol].astype(str).str.strip() if hcol else "")
        ts = pd.to_datetime(txt, errors="coerce", format="mixed")
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_convert(NY).dt.tz_localize(None)
        zona = zona or "con desfase"
    if "tradingview" in path.name.lower() or (tcol == "time" and zona in ("UTC", "con desfase")):
        marca = "inicio"
    if tcol == "ts_event":
        marca = "inicio"          # Databento marca la apertura de la vela
    out = pd.DataFrame({"ts": ts, "o": pd.to_numeric(d[col["o"]], errors="coerce"),
                        "h": pd.to_numeric(d[col["h"]], errors="coerce"), "l": pd.to_numeric(d[col["l"]], errors="coerce"),
                        "c": pd.to_numeric(d[col["c"]], errors="coerce"),
                        "v": pd.to_numeric(d[col["v"]], errors="coerce") if "v" in col else np.nan})
    if "symbol" in d.columns:
        out["symbol"] = d["symbol"].astype(str).values
    info.update(formato=formato, marca=marca, zona=zona if zona in ("UTC", "con desfase") else None)
    return out.dropna(subset=["ts", "o", "h", "l", "c"]), info


# ---------------------------------------------------------------- hora: zona y marca
def a_ny(df, zona, marca, paso):
    """Lleva las horas a Nueva York y a la marca de APERTURA de la vela (como el resto del almacén)."""
    ts = df["ts"]
    if zona not in (None, "UTC-ya-NY"):
        ts = ts.dt.tz_localize(zona, ambiguous="NaT", nonexistent="NaT").dt.tz_convert(NY).dt.tz_localize(None)
    if marca == "cierre":
        ts = ts - pd.Timedelta(minutes=paso)
    out = df.copy(); out["ts"] = ts
    return out.dropna(subset=["ts"])


def _paso(df):
    dif = df["ts"].sort_values().diff().dropna().dt.total_seconds() / 60
    return int(max(1, round(float(dif[dif > 0].mode().iloc[0])))) if len(dif) else 1


def _puntaje_pausa(df):
    """Fracción de velas que caen en la pausa diaria (17:00-17:59 NY) o en fin de semana: lo correcto es ~0."""
    m = df["ts"].dt.hour * 60 + df["ts"].dt.minute
    dow = df["ts"].dt.day_of_week
    malas = ((m >= 1020) & (m < 1080)) | (dow == 5) | ((dow == 6) & (m < 1080)) | ((dow == 4) & (m >= 1020))
    return float(malas.mean())


def _puntaje_solape(df, ref, paso):
    """Correlación de los retornos de cada vela con los de nuestras velas en las mismas horas (None si no
    se solapan lo suficiente)."""
    if ref is None or ref.empty:
        return None
    a = df.set_index("ts")["c"]
    a = a[~a.index.duplicated()]
    r = ref[(ref["ts"] >= a.index.min()) & (ref["ts"] <= a.index.max() + pd.Timedelta(minutes=paso))]
    if len(r) < 200:
        return None
    # cierres de nuestras velas al final de cada vela importada
    b = r.set_index("ts")["c"]
    b = b[~b.index.duplicated()]
    fin = a.index + pd.Timedelta(minutes=paso - 1)
    bb = b.reindex(fin)
    ok = ~np.isnan(bb.values)
    if ok.sum() < 200:
        return None
    ra = np.diff(np.log(a.values[ok])); rb = np.diff(np.log(bb.values[ok]))
    if len(ra) < 100 or np.std(ra) == 0 or np.std(rb) == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def detectar_hora(df, info, ref, zona=None, marca=None):
    """Elige zona horaria y marca. Devuelve (zona, marca, detalle)."""
    paso = _paso(df)
    zonas = [zona] if zona else (["UTC-ya-NY"] if info.get("zona") in ("UTC", "con desfase") else ZONAS)
    marcas = [marca] if marca else ([info["marca"]] if info.get("marca") else ["inicio", "cierre"])
    pruebas = []
    for z in zonas:
        for mk in marcas:
            x = a_ny(df, z, mk, paso)
            pruebas.append(dict(zona=z, marca=mk, pausa=_puntaje_pausa(x), solape=None, _x=x))
    # el solape (caro) solo para las que dejan la pausa diaria casi vacía
    piso = min(p["pausa"] for p in pruebas)
    for p in pruebas:
        if p["pausa"] <= piso + 0.003:
            p["solape"] = _puntaje_solape(p["_x"], ref, paso)
    for p in pruebas:
        p.pop("_x")
    con_solape = [p for p in pruebas if p["solape"] is not None]
    if con_solape:
        mejor = max(con_solape, key=lambda p: (round(p["solape"], 3), -p["pausa"]))
        criterio = "solape"
    else:
        mejor = min(pruebas, key=lambda p: p["pausa"])
        criterio = "pausa diaria"
    return mejor["zona"], mejor["marca"], dict(paso=paso, criterio=criterio, pruebas=pruebas)


# ---------------------------------------------------------------- contratos y rolls
def _fecha_roll(anio, mes):
    return int((_tercer_viernes(anio, mes) - pd.Timedelta(days=8)).strftime("%Y%m%d"))


def frente(partes):
    """partes: lista de (contrato (anio, mes) o None, DataFrame en NY). Devuelve la serie del frente sin
    ajustar con las columnas contrato y roll (proporción del roll en la primera vela del contrato nuevo)."""
    sueltas = [d for k, d in partes if k is None]
    contratos = sorted(((k, d) for k, d in partes if k is not None), key=lambda x: x[0])
    piezas = []
    sin_solape = []
    if contratos:
        datos = []
        for k, d in contratos:
            d = d.copy(); d["tday"] = _tday(d["ts"])
            datos.append((k, limpiar_sesiones(d)))     # sin velas sueltas de fin de semana (el roll no puede caer ahí)
        # fecha de cambio de cada contrato al siguiente: la de CME (8 días antes del vencimiento), corrida una
        # o dos sesiones si el contrato nuevo todavía no trae la sesión entera (los archivos de NinjaTrader
        # empiezan a medianoche del día del roll y les faltan las horas de 18:00 a 0:00)
        cambios = []
        for i, ((anio, mes), d) in enumerate(datos):
            hasta = _fecha_roll(anio, mes)
            if i + 1 < len(datos):
                nd = datos[i + 1][1]
                cv = d.groupby("tday").size(); cn = nd.groupby("tday").size()
                for _ in range(3):
                    sig = cn.index[cn.index >= hasta]
                    if len(sig) == 0:
                        break
                    t = int(sig[0])
                    if cv.get(t, 0) > 0 and cn.get(t, 0) < 0.9 * cv.get(t, 0):
                        hasta = t + 1
                    else:
                        break
            cambios.append(hasta)
        desde = 0; previo = None
        for ((anio, mes), d), hasta in zip(datos, cambios):
            tramo = d[(d["tday"] >= desde) & (d["tday"] < hasta)].copy()
            desde = hasta
            if tramo.empty:
                continue
            tramo["contrato"] = f"{anio}-{mes:02d}"; tramo["roll"] = 1.0
            if previo is not None and piezas:
                # proporción del roll: velas que los dos contratos comparten cerca del cambio (los archivos de
                # NinjaTrader suelen traer el contrato viejo unos días después del roll y el nuevo desde el roll)
                ult = piezas[-1]["tday"].max(); prim = tramo["tday"].min()
                dias = sorted(set(previo["tday"]) & set(d["tday"]))
                cerca = [t for t in dias if t <= ult][-3:] + [t for t in dias if t >= prim][:3]
                a = previo[previo["tday"].isin(cerca)].set_index("ts")["c"]; b = d[d["tday"].isin(cerca)].set_index("ts")["c"]
                a = a[~a.index.duplicated()]; b = b[~b.index.duplicated()]
                comun = a.index.intersection(b.index)
                if len(comun) >= 10 and prim > ult:
                    tramo.iloc[0, tramo.columns.get_loc("roll")] = float(np.median(b[comun] / a[comun]))
                elif prim > ult:
                    # sin velas en común: el salto entre el último cierre del viejo y la primera apertura del
                    # nuevo (incluye el movimiento de la pausa de 1 hora, normalmente mucho menor que el roll)
                    v_ult = piezas[-1].iloc[-1]; n_pri = tramo.iloc[0]
                    pausa = (n_pri["ts"] - v_ult["ts"]).total_seconds() / 60
                    if pausa <= 90:
                        tramo.iloc[0, tramo.columns.get_loc("roll")] = float(n_pri["o"] / v_ult["c"])
                    sin_solape.append(f"{anio}-{mes:02d}")
            piezas.append(tramo); previo = d
    for d in sueltas:
        d = d.copy(); d["tday"] = _tday(d["ts"])
        d = limpiar_sesiones(d)
        if "symbol" in d:
            # varios contratos en un archivo (Databento): el de más volumen de cada sesión, sin spreads
            d = d[~d["symbol"].str.contains("-")]
            vol = d.groupby(["tday", "symbol"])["v"].sum().reset_index()
            mejor = vol.loc[vol.groupby("tday")["v"].idxmax()].set_index("tday")["symbol"]
            d = d[d["symbol"].values == d["tday"].map(mejor).values].drop(columns=["symbol"])
        s, rolls = ajustar_rolls(d[["ts", "o", "h", "l", "c", "v", "tday"]].reset_index(drop=True))
        raw = d.reset_index(drop=True)
        raw["contrato"] = None; raw["roll"] = 1.0
        for rl in rolls:
            raw.loc[raw["ts"] == pd.Timestamp(rl["ts"]), "roll"] = rl["ratio"]
        piezas.append(raw)
    if not piezas:
        return None
    frente.sin_solape = sin_solape
    out = pd.concat(piezas, ignore_index=True).sort_values("ts")
    # un minuto que está en dos piezas: se queda el de la pieza con contrato (o el último)
    out = out.drop_duplicates("ts", keep="first").reset_index(drop=True)
    return out


# ---------------------------------------------------------------- calidad
def informe(d, ref, paso):
    """Resumen de calidad: sesiones, velas imposibles, huecos dentro de la sesión regular y, donde se
    solapa con nuestros datos, cuánto coinciden los cierres."""
    rth = d[(d["ts"].dt.hour * 60 + d["ts"].dt.minute >= 570) & (d["ts"].dt.hour * 60 + d["ts"].dt.minute < 960)]
    por = rth.groupby("tday").size()
    esperadas = 390 // paso
    out = dict(desde=str(d["ts"].min()), hasta=str(d["ts"].max()), velas=int(len(d)), sesiones=int(d["tday"].nunique()),
               minutos_por_vela=paso, sesiones_regulares_completas=int((por >= 0.95 * esperadas).sum()),
               velas_imposibles=int(((d["h"] < d[["o", "c"]].max(axis=1)) | (d["l"] > d[["o", "c"]].min(axis=1))).sum()),
               con_volumen=bool(d["v"].fillna(0).gt(0).mean() > 0.5))
    if ref is not None and len(ref):
        r = ref.set_index("ts")["c"]; r = r[~r.index.duplicated()]
        x = d.set_index("ts")["c"]; x = x[~x.index.duplicated()]
        fin = x.index + pd.Timedelta(minutes=paso - 1)
        rr = r.reindex(fin).values
        ok = ~np.isnan(rr)
        if ok.sum() > 100:
            # niveles: cada fuente puede estar en otro contrato; se compara la variación vela a vela
            ra = np.diff(np.log(x.values[ok])); rb = np.diff(np.log(rr[ok]))
            out["solape_velas"] = int(ok.sum())
            out["correlacion_con_nuestras"] = round(float(np.corrcoef(ra, rb)[0, 1]), 4)
    return out


# ---------------------------------------------------------------- principal
def importar(archivos, simbolo, zona=None, marca=None, guardar=True, log=print, tramos=None):
    """tramos: lista de (desde, hasta) AAAAMMDD; si se da, solo se guardan esas sesiones (por ejemplo los huecos
    con una semana de solape a cada lado), para no subir al repo años que ya tenemos."""
    ref = None
    p = STORE_DIR / f"{simbolo}_M1.parquet"
    if p.exists():
        ref = pd.read_parquet(p, columns=["ts", "c", "raw_c", "seg"])
        # solo velas de 1 minuto como referencia (con las de 3 o 5 minutos la hora de cada vela no calza)
        ref = ref[~ref["seg"].isin([2, 4])].assign(c=lambda x: x["raw_c"])[["ts", "c"]]
    partes = []; detalles = []
    for a in archivos:
        df, info = leer(a)
        z, mk, det = detectar_hora(df, info, ref, zona, marca)
        x = a_ny(df, z, mk, det["paso"])
        k = _contrato_de_nombre(Path(a).name) if "symbol" not in x else None
        partes.append((k, x))
        detalles.append(dict(info, zona_elegida=z, marca_elegida=mk, criterio=det["criterio"], minutos_por_vela=det["paso"],
                             contrato=None if k is None else f"{k[0]}-{k[1]:02d}", velas=int(len(x))))
        log(f"  {Path(a).name}: {info['formato']}, {len(x)} velas, zona {z}, hora de {mk} ({det['criterio']})"
            + (f", contrato {k[0]}-{k[1]:02d}" if k else ""))
    d = frente(partes)
    if d is None or d.empty:
        raise ValueError("no quedó ninguna vela")
    d["tday"] = _tday(d["ts"])
    d = limpiar_sesiones(d)
    if tramos:
        ok = np.zeros(len(d), bool)
        for a, b in tramos:
            ok |= (d["tday"].values >= int(a)) & (d["tday"].values <= int(b))
        d = d[ok].reset_index(drop=True)
    d["h"] = d[["o", "h", "l", "c"]].max(axis=1); d["l"] = d[["o", "h", "l", "c"]].min(axis=1)
    d["v"] = d["v"].fillna(0)
    paso = max(det["minutos_por_vela"] for det in detalles)
    inf = informe(d, ref, paso)
    inf["archivos"] = detalles
    inf["rolls"] = [dict(ts=str(t), contrato=k, proporcion=round(float(r), 6)) for t, k, r in
                    zip(d["ts"][d["roll"] != 1.0], d["contrato"][d["roll"] != 1.0], d["roll"][d["roll"] != 1.0])]
    inf["rolls_sin_solape"] = list(getattr(frente, "sin_solape", []))
    if paso != 1:
        log(f"  Aviso: las velas son de {paso} minutos; el minero ejecuta mejor con velas de 1 minuto.")
    if guardar:
        CARPETA.mkdir(parents=True, exist_ok=True)
        nombre = f"{simbolo}_{int(d['tday'].min())}_{int(d['tday'].max())}"
        d[["ts", "o", "h", "l", "c", "v", "contrato", "roll"]].to_parquet(CARPETA / f"{nombre}.parquet", index=False)
        (CARPETA / f"{nombre}.json").write_text(json.dumps(inf, indent=1, default=str), encoding="utf-8")
        inf["guardado"] = str(CARPETA / f"{nombre}.parquet")
    return d, inf


def main(argv=None):
    ap = argparse.ArgumentParser(description="Importa velas exportadas de tus plataformas")
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--simbolo", required=True, choices=["NQ", "ES", "YM"])
    ap.add_argument("--zona", default=None, help="zona horaria de las horas del archivo (ej. America/New_York, UTC)")
    ap.add_argument("--marca", default=None, choices=["inicio", "cierre"], help="la hora marca el inicio o el cierre de la vela")
    ap.add_argument("--probar", action="store_true", help="solo revisa, no guarda")
    ap.add_argument("--tramo", action="append", default=None, metavar="AAAAMMDD-AAAAMMDD",
                    help="guardar solo estas sesiones (se puede repetir), por ejemplo 20240226-20240628")
    a = ap.parse_args(argv)
    tramos = [tuple(t.split("-")) for t in a.tramo] if a.tramo else None
    d, inf = importar(a.archivos, a.simbolo, a.zona, a.marca, guardar=not a.probar, tramos=tramos)
    print(json.dumps({k: v for k, v in inf.items() if k != "archivos"}, indent=1, ensure_ascii=False))
    if not a.probar:
        print("Listo. Ahora: python -m minero.data.build", a.simbolo, " y ciérralas para subirlas: python -m minero.data.candado_velas cerrar CARPETA_PRIVADA")


if __name__ == "__main__":
    main()
