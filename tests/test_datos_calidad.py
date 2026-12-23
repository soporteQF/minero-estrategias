"""Calidad de datos: velas sueltas con el mercado cerrado, empalme de fuentes, tick real en precios ajustados,
relleno de 5 minutos de Yahoo e importador de exportaciones (NinjaTrader, TradingView)."""
import numpy as np
import pandas as pd
import pytest
from minero.data import build, importar as imp, actualizar as act
from minero.engine import correr


def _velas(desde, dias, precio=100.0, paso=1, deriva=0.0, seed=0, seg=0, desde_min=570, hasta_min=960):
    """Sesiones regulares (9:30-16:00 por defecto) de días hábiles, paseo aleatorio."""
    rng = np.random.default_rng(seed)
    fechas = pd.bdate_range(desde, periods=dias)
    mins = np.arange(desde_min, hasta_min, paso)
    ts = (pd.to_datetime(np.repeat(fechas.values, len(mins))) + pd.to_timedelta(np.tile(mins, len(fechas)), unit="m"))
    r = rng.normal(deriva, 0.0005, len(ts))
    c = precio * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]]
    d = pd.DataFrame({"ts": ts, "o": o, "h": np.maximum(o, c) * 1.0002, "l": np.minimum(o, c) * 0.9998, "c": c,
                      "v": 100.0, "seg": seg})
    d["tday"] = build._tday(d["ts"])
    d["raw_c"] = d["c"]
    return d


def test_quita_velas_de_fin_de_semana_y_feriados_sueltos():
    d = _velas("2019-03-04", 5)                                   # lunes a viernes
    sueltas = pd.DataFrame({"ts": pd.to_datetime(["2019-03-09 10:00", "2019-03-10 15:00", "2019-03-10 15:13"]),
                            "o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0, "v": 3.0, "seg": 0})
    sueltas["tday"] = build._tday(sueltas["ts"]); sueltas["raw_c"] = 1.0
    feriado = sueltas.iloc[:1].assign(ts=pd.Timestamp("2019-03-12 10:00"), tday=20190312)   # 1 vela un martes
    lunes = _velas("2019-03-11", 1, seed=1)
    x = pd.concat([d, sueltas, lunes, feriado, _velas("2019-03-13", 1, seed=2)], ignore_index=True)
    y = build.limpiar_sesiones(x)
    assert set(y["tday"]) == set(d["tday"]) | {20190311, 20190313}
    # antes el "día anterior" del lunes era la vela suelta del domingo (máximo = mínimo = 1.0)
    from minero.indicators import _sesion
    pdh = _sesion(y.o.values, y.h.values, y.l.values, y.c.values, y.tday.values.astype(np.int64),
                  (y.ts.dt.hour * 60 + y.ts.dt.minute).values.astype(np.int64), 1, 15)[1]
    assert np.nanmin(pdh[y["tday"].values == 20190311]) > 50
    # la última sesión se conserva aunque recién empiece
    corta = pd.concat([d, _velas("2019-03-11", 1).iloc[:3]], ignore_index=True)
    assert build.limpiar_sesiones(corta, conservar_ultima=True)["tday"].max() == 20190311
    assert build.limpiar_sesiones(corta)["tday"].max() == 20190308


def test_unir_elige_la_mejor_fuente_y_empalma_por_el_solape():
    vieja = _velas("2024-01-02", 40, precio=100.0, seed=3)             # 1 minuto, "usidx"
    vieja = vieja[vieja["tday"] <= 20240212]
    # la de 3 minutos cubre todo, en otro nivel (otro contrato: x1,1)
    m1 = _velas("2024-01-02", 60, precio=100.0, seed=3)
    tres = m1.copy()
    tres["blk"] = (tres["ts"] - pd.Timestamp("2024-01-01")).dt.total_seconds() // 180
    t3 = tres.groupby("blk").agg(ts=("ts", "first"), o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"),
                                 v=("v", "sum"), tday=("tday", "first")).reset_index(drop=True)
    for col in ("o", "h", "l", "c"):
        t3[col] *= 1.1
    t3["raw_c"] = t3["c"]; t3["seg"] = build.SEG["tv3"]
    vieja["seg"] = build.SEG["usidx"]
    s, emp = build.unir({"usidx": vieja, "tv3": t3})
    assert (s[s["tday"] <= 20240212]["seg"] == 0).all() and (s[s["tday"] > 20240212]["seg"] == 4).all()
    assert len(emp) == 1 and emp[0]["velas_comunes"] > 100
    assert emp[0]["proporcion"] == pytest.approx(1.1, rel=1e-6)
    # sin salto en el empalme: la vieja queda en el nivel de la nueva
    ult = s[s["tday"] == 20240212]["c"].iloc[-1]
    ref = m1[m1["tday"] == 20240212]["c"].iloc[-1] * 1.1
    assert ult == pytest.approx(ref, rel=1e-9)


def test_unir_sin_solape_usa_el_ultimo_cierre():
    a = _velas("2024-01-02", 10, precio=100.0, seed=4); a["seg"] = 0
    b = _velas("2024-03-04", 10, precio=150.0, seed=5); b["seg"] = 1
    s, emp = build.unir({"usidx": a, "bars": b})
    assert emp[0]["velas_comunes"] == 0
    assert emp[0]["proporcion"] == pytest.approx(b["c"].iloc[0] / a["c"].iloc[-1])


def _corre(esc):
    n = 6
    O = np.full(n, 100.0); H = np.full(n, 100.5); L = np.full(n, 99.5); C = np.full(n, 100.0)
    mod = np.array([570 + i for i in range(n)], np.int64); tday = np.full(n, 20250102, np.int64)
    sig = np.zeros(n, np.int8); sig[0] = 1
    return correr(O, H, L, C, mod, tday, sig, np.full(n, np.nan), 0, 5, np.zeros(n, np.int8), np.full(n, 50.0),
                  np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), 0, (570 - 1080) % 1440,
                  (700 - 1080) % 1440, (573 - 1080) % 1440, 1, 0.25, 0.25, 100.0, 0.0, 0.0, 0.0, np.full(n, esc))


def test_deslizamiento_en_ticks_reales_con_precios_ajustados():
    # precio ajustado = 1,3 x el real: un tick real vale 1,3 ticks ajustados
    e1 = _corre(1.0); e2 = _corre(1.3)
    assert e1[3][0] == pytest.approx(100.25) and e2[3][0] == pytest.approx(100.325)
    assert e2[5][0] < e1[5][0]


def test_extra_no_mezcla_5_minutos_con_1_minuto_de_la_misma_sesion(monkeypatch, tmp_path):
    monkeypatch.setattr(act, "EXTRA_DIR", tmp_path)
    cinco = _velas("2026-11-02", 2, paso=5, seg=2)[act.COLS_EXTRA]
    uno = _velas("2026-11-03", 1, paso=1, seg=3, seed=9)[act.COLS_EXTRA]
    act._guardar_extra("ES", pd.concat([cinco, uno], ignore_index=True))
    x = act._extra("ES")
    t = build._tday(x["ts"])
    assert set(x[t == 20261103]["seg"]) == {3}
    assert set(x[t == 20261102]["seg"]) == {2}


def test_sesiones_completas_cuentan_las_de_3_minutos(monkeypatch):
    from minero import validate
    d = pd.concat([_velas("2024-03-04", 2, paso=3, seg=4), _velas("2024-03-06", 1, paso=1, seg=0)], ignore_index=True)
    d["mod"] = (d["ts"].dt.hour * 60 + d["ts"].dt.minute).astype(np.int16)
    monkeypatch.setattr(validate, "m1", lambda sym: d)
    validate._sesiones_todas.cache_clear()
    try:
        assert list(validate.sesiones("XX")) == [20240304, 20240305, 20240306]
    finally:
        validate._sesiones_todas.cache_clear()


def _a_ninjatrader(d, carpeta, nombre, zona="America/Chicago"):
    t = (d["ts"].dt.tz_localize("America/New_York").dt.tz_convert(zona).dt.tz_localize(None) + pd.Timedelta(minutes=1))
    with open(carpeta / nombre, "w") as f:
        for ts, r in zip(t, d.itertuples()):
            f.write(f"{ts:%Y%m%d %H%M%S};{r.o:.2f};{r.h:.2f};{r.l:.2f};{r.c:.2f};{int(r.v)}\n")


def test_importa_ninjatrader_detecta_zona_marca_y_roll(monkeypatch, tmp_path):
    # sesión completa de futuros (18:00 a 17:00) para que la pausa diaria sirva de pista
    base = _velas("2024-06-03", 12, precio=19000.0, seed=11, desde_min=0, hasta_min=1440)
    base = base[(base["ts"].dt.hour != 17)].reset_index(drop=True)
    base["tday"] = build._tday(base["ts"])
    base = build.limpiar_sesiones(base)
    nuevo = base.copy()
    for col in ("o", "h", "l", "c"):
        nuevo[col] *= 1.01                                          # el contrato siguiente cotiza 1 % más caro
    roll = build._tercer_viernes(2024, 6) - pd.Timedelta(days=8)    # 6 de junio
    _a_ninjatrader(base, tmp_path, "NQ 06-24.Last.txt")
    _a_ninjatrader(nuevo, tmp_path, "NQ 09-24.Last.txt")
    monkeypatch.setattr(imp, "STORE_DIR", tmp_path / "sin_store")
    monkeypatch.setattr(imp, "CARPETA", tmp_path / "importados")
    d, inf = imp.importar([tmp_path / "NQ 06-24.Last.txt", tmp_path / "NQ 09-24.Last.txt"], "NQ", log=lambda m: None)
    a0 = inf["archivos"][0]
    assert a0["zona_elegida"] == "America/Chicago" and a0["marca_elegida"] == "cierre"
    assert a0["contrato"] == "2024-06"
    # las horas vuelven a NY y a la apertura de la vela
    assert set(d["ts"]).issubset(set(base["ts"]))
    r = d[d["roll"] != 1.0]
    assert len(r) == 1 and r["roll"].iloc[0] == pytest.approx(1.01, rel=1e-3)
    assert int(r["tday"].iloc[0]) == int(roll.strftime("%Y%m%d"))
    assert (tmp_path / "importados").exists()


def test_importa_tradingview_unix_con_solape(monkeypatch, tmp_path):
    ref = _velas("2023-03-01", 5, precio=12000.0, seed=12)
    ref["mod"] = (ref["ts"].dt.hour * 60 + ref["ts"].dt.minute).astype(np.int16)
    store = tmp_path / "store"; store.mkdir()
    ref.to_parquet(store / "NQ_M1.parquet", index=False)
    tv = pd.DataFrame({"time": ref["ts"].dt.tz_localize("America/New_York").dt.as_unit("s").astype("int64"),
                       "open": ref["o"], "high": ref["h"], "low": ref["l"], "close": ref["c"], "Volume": ref["v"]})
    tv.to_csv(tmp_path / "CME_MINI_NQ1!, 1.csv", index=False)
    monkeypatch.setattr(imp, "STORE_DIR", store)
    d, inf = imp.importar([tmp_path / "CME_MINI_NQ1!, 1.csv"], "NQ", guardar=False, log=lambda m: None)
    assert inf["archivos"][0]["marca_elegida"] == "inicio" and inf["archivos"][0]["contrato"] is None
    assert inf["correlacion_con_nuestras"] > 0.999
    assert (d["ts"].values == ref["ts"].values).all()


def test_build_usa_los_importados_con_su_roll(monkeypatch, tmp_path):
    monkeypatch.setattr("minero.config.EXTRA_DIR", tmp_path)
    (tmp_path / "importados").mkdir()
    d = _velas("2024-03-04", 6, precio=100.0, seed=13)
    d["contrato"] = "2024-03"; d["roll"] = 1.0
    i = d.index[d["tday"] == 20240307][0]
    d.loc[i:, ["o", "h", "l", "c"]] *= 1.02
    d.loc[i, "roll"] = 1.02
    d[["ts", "o", "h", "l", "c", "v", "contrato", "roll"]].to_parquet(tmp_path / "importados" / "NQ_x.parquet", index=False)
    s, rolls = build.importados("NQ")
    assert len(rolls) == 1
    salto = s["o"].iloc[i] / s["c"].iloc[i - 1]
    assert abs(salto - 1) < 0.01                    # ajustado: sin el salto del 2 % del roll
    assert s["raw_c"].iloc[0] == pytest.approx(d["c"].iloc[0])
