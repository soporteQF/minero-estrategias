"""Construye las series continuas de 1 minuto (NQ, ES, YM) a partir de los datos públicos.

Fuentes (gratis, ver README), de mejor a peor calidad:
  * raw/usidx: contratos individuales 2017 - mar 2024 (formato MT5, hora UTC).
  * raw/bars:  serie continua sin ajustar 2024-06 - 2026-10 (hora de Nueva York).
  * estado/datos/importados: lo que exportes de NinjaTrader, TradingView u otra plataforma
    (python -m minero.data.importar). Rellena huecos y reemplaza a las de 3 minutos.
  * raw/bars ES de 3 minutos (TradingView, 2024-01 - 2025-12): rellena el hueco de ES de mar 2024 a jun 2025.
    Volumen: el típico de cada hora (TradingView no lo trae), para que el VWAP tenga sentido.

Para cada sesión se usa la mejor fuente que la tenga. Donde cambia la fuente, los niveles se empalman
con la proporción medida en las velas que ambas comparten (si no comparten ninguna, con el último cierre).
Se quitan las velas sueltas con el mercado cerrado (sábado, domingo antes de las 18:00 y feriados con
menos de 10 velas): antes quedaban como sesiones propias y cambiaban el "día anterior" de los lunes.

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
from ..config import RAW_DIR, STORE_DIR, PRIVADO_DIR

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


def _leer_continua(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    ts = pd.to_datetime(df["datetime"], utc=True)
    vol = pd.to_numeric(df["volume"], errors="coerce") if "volume" in df else np.nan
    s = pd.DataFrame({"ts": ts, "o": df["open"].astype(float), "h": df["high"].astype(float),
                      "l": df["low"].astype(float), "c": df["close"].astype(float), "v": vol})
    s = s.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)   # en UTC (ver _leer_contrato)
    s["ts"] = s["ts"].dt.tz_convert(NY).dt.tz_localize(None)
    s["tday"] = _tday(s["ts"])
    return s


def ajustar_rolls(s: pd.DataFrame):
    """Serie continua sin ajustar: detecta los saltos de roll cerca del vencimiento trimestral y ajusta
    por proporción todo lo anterior a cada salto. Devuelve (serie, rolls)."""
    s = s.reset_index(drop=True)
    ret = np.log(s["o"].values[1:] / s["c"].values[:-1])
    rolls = []
    for anio in range(s.ts.dt.year.min(), s.ts.dt.year.max() + 1):
        for mes in (3, 6, 9, 12):
            tv = _tercer_viernes(anio, mes)
            # hasta el viernes del vencimiento a las 17:00: las series que cambian de contrato al vencer
            # (TradingView ES1!) saltan en la sesión del viernes, que abre el jueves a las 18:00
            ventana = (s["ts"].values[1:] >= np.datetime64(tv - pd.Timedelta(days=12))) & \
                      (s["ts"].values[1:] <= np.datetime64(tv + pd.Timedelta(hours=17)))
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


def serie_bars(path: Path):
    """Serie continua sin ajustar (2024-2026). Detecta los saltos de roll cerca del vencimiento trimestral."""
    return ajustar_rolls(_leer_continua(path))


def volumen_tipico(ref: pd.DataFrame, paso: int) -> pd.Series:
    """Volumen mediano de cada tramo de 'paso' minutos del día (índice: minuto de inicio del tramo)."""
    r = ref[ref["v"] > 0]
    if r.empty:
        return pd.Series(dtype=float)
    tramo = (r["mod"].astype(int) // paso) * paso
    por_tramo = r.groupby([r["tday"], tramo])["v"].sum()
    return por_tramo.groupby(level=1).median()


def serie_tv3(path: Path, ref: pd.DataFrame = None):
    """ES de 3 minutos de TradingView (sin ajustar, sin volumen). El volumen se toma del perfil típico de
    'ref' (la misma hora del día en los datos de 1 minuto), así el VWAP pesa cada hora como corresponde."""
    s = _leer_continua(path)
    s["mod"] = (s["ts"].dt.hour * 60 + s["ts"].dt.minute).astype(np.int16)
    s, rolls = ajustar_rolls(s)
    perfil = volumen_tipico(ref, 3) if ref is not None else pd.Series(dtype=float)
    s["v"] = s["mod"].astype(int).map(perfil).fillna(1.0).values if len(perfil) else 1.0
    return s.drop(columns=["mod"]), rolls


FUENTES_BARS = {"NQ": "NQ_1min_continuous.csv.gz", "ES": "ES_1min_2025-06-20_2026-10-09_stitched.csv"}
FUENTES_TV3 = {"ES": "ES_3min_2024-01-01_2025-12-19_tradingview.csv"}

# Código de fuente en la columna 'seg' y minutos por vela de cada una. Orden de preferencia: mejor primero.
SEG = {"usidx": 0, "bars": 1, "yahoo5": 2, "yahoo1": 3, "tv3": 4, "importado": 5, "limpia": 6}
MIN_VELA = {0: 1, 1: 1, 2: 5, 3: 1, 4: 3, 5: 1, 6: 1}
PREFERENCIA = ["usidx", "bars", "importado", "tv3"]
MIN_VELAS_SESION = 10


def limpiar_sesiones(s: pd.DataFrame, conservar_ultima=False) -> pd.DataFrame:
    """Quita lo que no es una sesión real de futuros de índices: velas con la sesión en sábado o domingo
    (el mercado cierra del viernes 17:00 al domingo 18:00, así que son impresiones sueltas) y sesiones con
    menos de MIN_VELAS_SESION velas (feriados con el mercado cerrado). conservar_ultima: no tocar la última
    sesión (puede estar recién empezando)."""
    if s.empty:
        return s
    td = s["tday"].values.astype(np.int64)
    u, inv, cnt = np.unique(td, return_inverse=True, return_counts=True)
    dow = pd.to_datetime(pd.Series(u).astype(str), format="%Y%m%d").dt.day_of_week.values
    chica = cnt < MIN_VELAS_SESION
    if conservar_ultima:
        chica[u == td[-1]] = False
    malo = (dow >= 5) | chica
    ok = ~malo[inv]
    return s if ok.all() else s[ok].reset_index(drop=True)


def _fin_vela(df):
    """Hora de cierre de cada vela (para comparar velas de 1 y de 3 minutos)."""
    paso = df["seg"].map(MIN_VELA).fillna(1).astype(int).values
    return df["ts"].values + (paso - 1).astype("timedelta64[m]")


def _proporcion(a: pd.DataFrame, b: pd.DataFrame, dias_a, dias_b):
    """Nivel de b respecto de a cerca del empalme: mediana de cierre_b / cierre_a en las velas que terminan a
    la misma hora en las sesiones dias_a + dias_b. None si comparten menos de 10."""
    dias = set(dias_a) | set(dias_b)
    xa = a[a["tday"].isin(dias)]; xb = b[b["tday"].isin(dias)]
    if xa.empty or xb.empty:
        return None
    ca = pd.Series(xa["c"].values, index=_fin_vela(xa))
    cb = pd.Series(xb["c"].values, index=_fin_vela(xb))
    ca = ca[~ca.index.duplicated()]; cb = cb[~cb.index.duplicated()]
    comun = ca.index.intersection(cb.index)
    if len(comun) < 10:
        return None
    return float(np.median(cb[comun].values / ca[comun].values)), int(len(comun))


def unir(fuentes: dict):
    """Une las fuentes ({nombre: serie con ts, o, h, l, c, v, raw_c, tday, seg}, cada una ya ajustada por sus
    propios rolls) sesión por sesión con la mejor que tenga cada sesión, y empalma los niveles donde cambia
    la fuente. Devuelve (serie, empalmes)."""
    fuentes = {k: limpiar_sesiones(v) for k, v in fuentes.items() if v is not None and len(v)}
    orden = [k for k in PREFERENCIA if k in fuentes] + [k for k in fuentes if k not in PREFERENCIA]
    # minutos cubiertos por sesión en cada fuente; se elige la de más preferencia que tenga la sesión casi
    # entera (90 % de la más completa): una sesión cortada en el borde de un archivo no pisa a otra completa
    cubre = {k: (f.groupby("tday").size() * MIN_VELA.get(int(f["seg"].iloc[0]), 1)) for k, f in fuentes.items()}
    tabla = pd.DataFrame(cubre).fillna(0)
    maximo = tabla.max(axis=1)
    elegida = {}
    for t, fila in tabla.iterrows():
        for k in orden:
            if fila[k] > 0 and fila[k] >= 0.9 * maximo[t]:
                elegida[int(t)] = k
                break
    dias = sorted(elegida)
    # tramos seguidos de la misma fuente
    tramos = []
    for t in dias:
        if tramos and tramos[-1][0] == elegida[t]:
            tramos[-1][1].append(t)
        else:
            tramos.append((elegida[t], [t]))
    piezas = []
    for k, ds in tramos:
        f = fuentes[k]
        piezas.append(f[f["tday"].isin(ds)].copy())
    empalmes = []
    factor = 1.0
    for i in range(len(tramos) - 1, -1, -1):
        for col in ("o", "h", "l", "c"):
            piezas[i][col] = piezas[i][col] * factor
        if i == 0:
            break
        (ka, da), (kb, db) = tramos[i - 1], tramos[i]
        pa, pb = fuentes[ka], fuentes[kb]
        # sesiones vecinas al empalme en las dos fuentes (hasta 5 de cada lado)
        r = _proporcion(pa, pb, da[-5:], db[:5])
        if r is not None:
            k_ab, comunes = r
        else:
            # sin velas en común (hueco entre fuentes): primer cierre de la nueva / último de la vieja
            k_ab = float(piezas[i]["c"].iloc[0] / factor / piezas[i - 1]["c"].iloc[-1]); comunes = 0
        empalmes.append(dict(de=ka, a=kb, ultimo_viejo=str(piezas[i - 1]["ts"].iloc[-1]), primero_nuevo=str(piezas[i]["ts"].iloc[0]),
                             proporcion=k_ab, velas_comunes=comunes))
        factor *= k_ab
    s = pd.concat(piezas, ignore_index=True)
    return s, list(reversed(empalmes))


def importados(sym):
    """Lo que el usuario importó con minero.data.importar (estado/datos/importados/{SYM}_*.parquet)."""
    from ..config import EXTRA_DIR
    partes = [pd.read_parquet(p) for c in (PRIVADO_DIR, EXTRA_DIR) for p in sorted((c / "importados").glob(f"{sym}_*.parquet"))]
    if not partes:
        return None, []
    d = pd.concat(partes, ignore_index=True).drop_duplicates("ts", keep="last").sort_values("ts").reset_index(drop=True)
    d["tday"] = _tday(d["ts"])
    # vienen sin ajustar (precio del contrato de cada día) y con la proporción de cada roll en la primera vela
    # del contrato nuevo (importar.py la mide): todo lo anterior a un roll se multiplica por su proporción
    r = d["roll"].fillna(1.0).values.astype(float) if "roll" in d else np.ones(len(d))
    factor = np.r_[np.cumprod(r[::-1])[::-1][1:], 1.0]
    d["raw_c"] = d["c"]
    for col in ("o", "h", "l", "c"):
        d[col] = d[col] * factor
    rolls = [dict(ts=str(t), ratio=float(x)) for t, x in zip(d["ts"][r != 1.0], r[r != 1.0])]
    return d[["ts", "o", "h", "l", "c", "v", "raw_c", "tday"]], rolls


INICIO_BUSQUEDA = 20160801     # antes de eso son los años del examen y la reserva: nunca entran al almacén


def velas_limpias(sym):
    """Tus velas de 1 minuto ya abiertas: MINERO_PRIVADO/busqueda/{SYM}_limpias.parquet (ts NY, o, h, l, c sin ajustar, v).
    None si no están (sin clave, el almacén se arma solo con las fuentes públicas)."""
    p = PRIVADO_DIR / "busqueda" / f"{sym}_limpias.parquet"
    if not p.exists():
        return None
    d = pd.read_parquet(p)
    d["tday"] = _tday(d["ts"])
    if int(d["tday"].min()) < INICIO_BUSQUEDA:
        raise ValueError(f"{p.name} trae años del examen o de la reserva (antes de {INICIO_BUSQUEDA}): no se usa")
    return limpiar_sesiones(d)


def cambiar_velas(s: pd.DataFrame, n: pd.DataFrame, cobertura=0.9, comunes=50):
    """Cambia las velas de cada sesión por las de la fuente limpia, sin tocar niveles, rolls ni sesiones: la
    proporción de cada sesión es la mediana entre los cierres ajustados que ya había y los de la fuente limpia.
    Una sesión solo cambia si la limpia cubre al menos 'cobertura' de los minutos que había y comparte 'comunes'
    velas. Devuelve (serie, sesiones cambiadas)."""
    if n is None or n.empty:
        return s, 0
    j = n[["ts", "tday", "c"]].merge(s[["ts", "tday", "c"]].drop_duplicates("ts"), on=["ts", "tday"], suffixes=("", "_a"))
    g = (j["c_a"] / j["c"]).groupby(j["tday"])
    k = g.median()[g.size() >= comunes]
    paso = s.groupby("tday")["seg"].max().map(MIN_VELA).fillna(1)
    antes = s.groupby("tday").size() * paso
    ahora = n.groupby("tday").size()
    k = k[(ahora.reindex(k.index) >= cobertura * antes.reindex(k.index)).values]
    if k.empty:
        return s, 0
    b = n[n["tday"].isin(k.index)].copy()
    f = k.reindex(b["tday"]).values
    b["raw_c"] = b["c"]
    for col in ("o", "h", "l", "c"):
        b[col] = b[col] * f
    b["seg"] = SEG["limpia"]
    columnas = [c for c in s.columns if c in b.columns]
    out = pd.concat([s[~s["tday"].isin(k.index)][columnas], b[columnas]], ignore_index=True)
    # por sesión y, dentro de ella, en el orden en que venían (la hora repetida de noviembre no se mezcla)
    return out.sort_values("tday", kind="stable").reset_index(drop=True), int(len(k))


def construir(sym: str):
    s1, r1 = serie_usidx(sym)
    s1["seg"] = SEG["usidx"]
    fuentes = {"usidx": s1}
    meta = dict(sym=sym, rolls_2017_2024=r1)
    if sym in FUENTES_BARS and (RAW_DIR / "bars" / FUENTES_BARS[sym]).exists():
        s2, r2 = serie_bars(RAW_DIR / "bars" / FUENTES_BARS[sym])
        s2["seg"] = SEG["bars"]
        fuentes["bars"] = s2
        meta["rolls_2024_2026"] = r2
    if sym in FUENTES_TV3 and (RAW_DIR / "bars" / FUENTES_TV3[sym]).exists():
        ref = fuentes.get("bars", s1)
        ref = ref.assign(mod=(ref["ts"].dt.hour * 60 + ref["ts"].dt.minute))
        s3, r3 = serie_tv3(RAW_DIR / "bars" / FUENTES_TV3[sym], ref)
        s3["seg"] = SEG["tv3"]
        fuentes["tv3"] = s3
        meta["rolls_tv3"] = r3
    s5, r5 = importados(sym)
    if s5 is not None:
        s5["seg"] = SEG["importado"]
        fuentes["importado"] = s5
        meta["rolls_importados"] = r5
    s, empalmes = unir(fuentes)
    meta["empalmes"] = empalmes
    s, meta["sesiones_limpias"] = cambiar_velas(s, velas_limpias(sym))
    meta["fuentes"] = {k: int((s["seg"] == SEG[k]).groupby(s["tday"]).any().sum()) for k in fuentes}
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
        print(sym, m["filas"], m["desde"], m["hasta"], m["sesiones"], "sesiones por fuente:", m["fuentes"],
              "empalmes:", [(e["de"], e["a"], round(e["proporcion"], 4), e["velas_comunes"]) for e in m["empalmes"]])
