"""Scripts de TradingView: todo bloque del minero tiene traducción y el script que se entrega da lo mismo que el motor.

Si agregas un indicador, una condición o un tipo de gestión al minero y no a pine.py / pine_bloques.py, estas pruebas
fallan: es a propósito, para que ninguna estrategia aprobada se quede sin su script."""
import inspect
import json
import random
import re

import numpy as np
import pandas as pd
import pytest

from minero import generator, gestion, pine, pine_emulador as em, strategy
from minero.config import STORE_DIR
from minero.data.store import barras, limpiar_caches, m1
from minero.indicators import Indicadores

DUAL = {"i": "dual"}
# parámetros con los que se prueba cada bloque: uno por defecto y los que cambian de rama
CASOS = {
    "sma": [dict(n=20), dict(n=5, src="high")], "ema": [dict(n=50)], "rsi": [dict(n=5)], "atr": [dict(n=14), dict(n=5)],
    "bb_up": [dict(n=20, k=2.0)], "bb_dn": [dict(n=20, k=2.0)], "donch_hi": [dict(n=10)], "donch_lo": [dict(n=10)], "roc": [dict(n=6)],
    "stoch": [dict(n=14)], "or_high": [dict(min=30)], "or_low": [dict(min=15)], "noise_up": [dict(k=1.2, look=20)], "noise_dn": [dict(k=0.8, look=10)],
    "dual": [dict(tipo=a, filt=f, maxc=2) for a in (1, 2, 3) for f in (0, 1)],
    "aper": [dict(), dict(caja=15, fin=60, ruido=0.5, k=1.5, ancho=60)], "vgr": [dict(), dict(look=5)],
    "previa": [dict(), dict(ancho=90, k=1.2)], "previa_h": [dict(ancho=90)], "previa_l": [dict(ancho=90)],
    "emv": [dict(modo=m, ancla=a, esp=5, maxr=2, tol=0.2, prev=2) for m in (0, 1, 2) for a in (0, 1)], "emv_st": [dict(modo=m, prev=2) for m in (0, 1, 2)],
    "cisd": [dict(modo=m, vida=2, ret=0.3) for m in range(6)] + [dict(modo=1, giro=0, mecha=0.2, uno=1, dmin=1.0, dmax=4.0), dict(modo=3, hm=240, uno=1)],
    "cisd_st": [dict(modo=m) for m in range(6)], "cisd_tg": [dict(modo=m, k=1.5) for m in (0, 1, 2, 5)],
    "orv": [dict(modo=m, prev=1, conf=c, rota=q, tol=0.3) for m, c, q in ((0, 1, 0), (1, 0, 1), (2, 0, 2), (2, 1, 0))],
    "orv_st": [dict(prev=2)], "orv_tg": [dict(prev=2, ext=0.2)],
    "vww": [dict(tol=0.2), dict(ancla=1, setups=5, dmin=0.1, vmin=0.8), dict(setups=10, k=0.7, maxr=1)], "vww_st": [dict(tol=0.2)], "vww_tg": [dict(tol=0.2)],
    "vw_med": [dict(ancla=0)], "vw_sd": [dict(ancla=1)], "vwb_up": [dict(k=1.5, ancla=0)], "vwb_dn": [dict(k=1.5, ancla=1)], "vrel": [dict(n=20)],
    "rango_pct": [dict(look=20)], "ext_up": [dict(look=20)], "ext_dn": [dict(look=20)],
    "p_max": [dict(look=120)], "p_min": [dict(look=120)], "rev_up": [dict(look=120, nivel="pdh")], "rev_dn": [dict(look=120, nivel="pdl")],
}
SIN_PINE = {"cisd_lv": "solo la usa la orden límite del reel original, que no aprobó",
            "vw_med": None, "vw_sd": None,
            # filones (2027-01-01): piden el otro mercado (request.security); se traducen si una llega a papel
            "rel": "NQ contra ES: necesita el otro mercado", "rel_ap": "NQ contra ES: necesita el otro mercado",
            "div": "NQ contra ES: necesita el otro mercado"}


@pytest.fixture(scope="module", autouse=True)
def mercados_24h():
    """Velas de 23 horas (YM, futuros) y de 24 horas todos los días (BTC), para probar la noche y los cortes de sesión."""
    hechos = []
    for sym, precio, diario in (("YM", 40000.0, False), ("BTC", 60000.0, True)):
        rng = np.random.default_rng(7)
        t = pd.date_range("2024-01-01 18:00", "2025-06-30 17:00", freq="1min")
        tday = (t + pd.Timedelta(hours=6)).normalize()
        q = np.ones(len(t), bool) if diario else (t.hour != 17) & (tday.dayofweek < 5)
        t, tday = t[q], tday[q]; n = len(t)
        c = precio * np.exp(np.cumsum(rng.normal(0, 0.0003, n) + np.repeat(rng.normal(0, 0.00003, n // 120 + 1), 120)[:n]))
        c = np.round(c); o = np.r_[c[0], c[:-1]]
        h = np.maximum(o, c) + rng.integers(0, 9, n); l = np.minimum(o, c) - rng.integers(0, 9, n)
        df = pd.DataFrame({"ts": t, "o": o, "h": h, "l": l, "c": c, "v": rng.integers(1, 900, n).astype(float), "raw_c": c,
                           "tday": tday.strftime("%Y%m%d").astype(int), "mod": (t.hour * 60 + t.minute).astype(np.int16), "seg": 0})
        p = STORE_DIR / f"{sym}_M1.parquet"
        assert not p.exists()
        df.to_parquet(p, index=False); hechos.append(p)
    limpiar_caches()
    yield
    for p in hechos:
        p.unlink()
    limpiar_caches()


def nombres_del_minero():
    cod = inspect.getsource(Indicadores._calc)
    out = set()
    for m in re.finditer(r"if nombre (?:== \"(\w+)\"|in \(([^)]*)\))", cod):
        out |= {m.group(1)} if m.group(1) else set(re.findall(r'"(\w+)"', m.group(2)))
    return out


def test_todo_indicador_tiene_traduccion():
    nombres = nombres_del_minero()
    assert len(nombres) > 40
    for n in sorted(nombres - {k for k, v in SIN_PINE.items() if v}):
        t = pine.Traductor({"simbolo": "YM", "tf": "M30"})
        for p in CASOS.get(n, [{}]):
            t.expr({"i": n, **p})
        assert not t.faltantes, f"falta traducir a TradingView: {t.faltantes}"


def test_gestion_sin_traduccion_se_dice():
    """Si aparece un tipo de gestión nuevo, hay que traducirlo o anotarlo aquí a sabiendas."""
    permitidas = set(re.search(r"set\(g\) - \{([^}]*)\}", inspect.getsource(gestion.revisar)).group(1).replace('"', "").split(", "))
    assert permitidas == {"parcial", "proteger", "acercar", "sumar", "pausa"}
    for g in permitidas - {"parcial"}:
        r = pine.traducir({"simbolo": "YM", "tf": "M30", "entrada_larga": {"gt": [{"i": "close"}, {"i": "vwap"}]}, "stop": {"atr": 1.0}, "gestion": {g: {"x": 1}}}, {}, 1.0) \
            if g != "sumar" else {"codigo": None, "faltantes": ["sumar"]}
        assert r["codigo"] is None and g in " ".join(r["faltantes"])


def _valores(sym, tf, exprs):
    """Las series que da el emulador para esas expresiones, y la primera vela que se puede comparar."""
    t = pine.Traductor({"simbolo": sym, "tf": tf}); t.ses_visibles = 120
    cods = [t.expr(e) for e in exprs]
    assert not t.faltantes, t.faltantes
    r = pine.traducir({"simbolo": sym, "tf": tf, "entrada_larga": {"gt": [{"i": "close"}, {"i": "open"}]}, "stop": {"atr": 1.0}}, {}, 1.0, titulo="x", id_estrategia="x")
    cab = r["codigo"].split("// ---------------------------------------------------------------- indicadores")[0]
    cod = cab + "\n".join(t.bloques) + "\n" + "\n".join(f"float salida{k} = {c}" for k, c in enumerate(cods)) + "\n"
    b = barras(sym, tf); d, m = em.datos(b, m1(sym))
    obs, _ = em.correr(cod, d, 1.0, pine.TF_MIN[tf], 1, m, [f"salida{k}" for k in range(len(cods))])
    return [np.array(obs[f"salida{k}"], float) for k in range(len(cods))], int(np.searchsorted(b.tday, t.desde))


@pytest.mark.parametrize("sym,tf", [("YM", "M15"), ("YM", "M30"), ("BTC", "M30")])
def test_cada_bloque_da_lo_mismo_que_el_minero(sym, tf):
    casos = [(n, p) for n in sorted(nombres_del_minero()) if not SIN_PINE.get(n) for p in CASOS.get(n, [{}])]
    ind = Indicadores(barras(sym, tf))
    vals, desde = _valores(sym, tf, [{"i": n, **p} for n, p in casos])
    mudos = []
    for (n, p), v in zip(casos, vals):
        x = np.array(ind.get(n, **dict(p)), float)
        k = desde if n in ("p_max", "p_min", "rev_up", "rev_dn") else 500
        if n in ("emv_st", "vww_st", "cisd_st", "cisd_tg", "orv_st", "orv_tg", "vww_tg"):      # solo valen en la vela de la señal
            q = np.isfinite(x)
            assert np.allclose(v[k:][q[k:]], x[k:][q[k:]], rtol=1e-9), (sym, tf, n, p)
            continue
        mal = ~np.isclose(v[k:], x[k:], rtol=1e-7, atol=1e-7, equal_nan=True)
        assert not mal.any(), (sym, tf, n, p, int(mal.sum()), int(np.flatnonzero(mal)[0]) + k)
        if n in strategy.OSC_0 and not np.nansum(np.abs(x[k:])):
            mudos.append((n, p))
    assert len(mudos) <= 2, f"casos sin una sola señal: no prueban nada {mudos}"


ESPEJO_NIVEL = {"i": "cisd", "modo": 1, "giro": 0}
ESPECIALES = [
    {"entrada_larga": {"gt": [DUAL, {"v": 0.5}]}, "stop": {"pct": 0.3}, "salida_larga": {"lt": [{"i": "vwap"}, {"i": "vwap_eth"}]}, "max_ops_dia": 5},
    {"entrada_larga": {"gt": [ESPEJO_NIVEL, {"v": 0.5}]}, "stop": {"nivel": {**ESPEJO_NIVEL, "i": "cisd_st"}, "atr": 0.1},
     "objetivo": {"nivel": {**ESPEJO_NIVEL, "i": "cisd_tg", "k": 1.0}, "r_min": 0.5}, "max_ops_dia": 3},
    {"entrada_larga": {"gt": [{"i": "previa", "ancho": 60}, {"v": 0.5}]}, "orden": {"tipo": "stop", "nivel": {"i": "previa_h", "ancho": 60}, "validez": 18},
     "stop": {"pct": 0.4}, "objetivo": {"r": 2.0}, "sesion": {"inicio": "09:25", "ultima_entrada": "11:00", "cierre": "15:55"}},
    {"entrada_larga": {"gt": [{"i": "close"}, {"i": "ema", "n": 50}]}, "orden": {"tipo": "limite", "nivel": {"i": "ema", "n": 20}, "atr": 0.2, "validez": 4},
     "stop": {"atr": 1.5}, "objetivo": {"r": 1.5}, "max_ops_dia": 4},
    {"entrada_larga": {"gt": [{"i": "close"}, {"i": "vwap"}]}, "stop": {"atr": 1.0}, "trailing": {"act_r": 1.0, "dist_r": 1.0}, "max_ops_dia": 3},
    {"entrada_larga": {"xa": [{"i": "close"}, {"i": "vwap"}]}, "stop": {"atr": 1.0}, "gestion": {"parcial": [{"r": 1.0, "frac": 0.5}]}, "max_ops_dia": 3},
    {"entrada_larga": {"y": [{"no": {"dia": [4]}}, {"hora": ["10:00", "13:00"]}, {"xa": [{"i": "close"}, {"i": "donch_hi", "n": 5}]}]}, "stop": {"pts": 40},
     "max_barras": 6, "max_ops_dia": 3},
]


def _comprobar(s, sym, tf):
    s = {"simbolo": sym, "tf": tf, "lados": "ambos", "sesion": {"inicio": "09:30", "ultima_entrada": "15:30", "cierre": "15:58"},
         "orden": {"tipo": "mercado"}, **s}
    r = pine.traducir(s, {}, float(m1(sym)["c"].values[-1]), titulo="Prueba", id_estrategia="prueba")
    assert not r["faltantes"], r["faltantes"]
    assert pine.revisar_sintaxis(r["codigo"]) in (None, "sin revisar") and pine.revisar_sintaxis(r["codigo_indicador"]) in (None, "sin revisar")
    return pine.comprobar(s, {}, r, comparar=150)


@pytest.mark.parametrize("k", range(len(ESPECIALES)))
@pytest.mark.parametrize("sym", ["YM", "BTC"])
def test_script_entero_contra_el_motor(k, sym):
    c = _comprobar(ESPECIALES[k], sym, "M15")
    assert c["distintas"] == 0 and c["ops_minero"] > 5, c
    assert c["pct_entradas"] >= 90 and c["pct_entradas_ind"] >= 90, c


def test_lo_que_inventa_el_generador():
    r = random.Random(5); hechas = 0
    while hechas < 25:
        s = json.loads(json.dumps(generator.aleatoria(r)))
        if s["tf"] not in pine.TF_MIN or s["tf"] == "M1":
            continue
        s["simbolo"] = "YM"
        q = pine.traducir(s, {}, float(m1("YM")["c"].values[-1]), titulo="Prueba", id_estrategia="prueba")
        assert not q["faltantes"], (q["faltantes"], s)
        c = pine.comprobar(s, {}, q, comparar=100)
        assert c["distintas"] == 0, (c, s)
        hechas += 1


def test_un_script_equivocado_no_se_entrega():
    s = {"simbolo": "YM", "tf": "M15", "lados": "ambos", "entrada_larga": {"xa": [{"i": "close"}, {"i": "vwap"}]}, "stop": {"atr": 1.0}, "max_ops_dia": 3}
    r = pine.traducir(s, {}, 1.0, titulo="x", id_estrategia="x")
    assert pine.comprobar(s, {}, r, 100)["ok"]
    malo = dict(r, codigo_indicador=r["codigo_indicador"].replace("mIni >= 570 and mIni < 960\n    float vwap_rthW", "mIni >= 575 and mIni < 960\n    float vwap_rthW"))
    assert malo["codigo_indicador"] != r["codigo_indicador"]
    assert not pine.comprobar(s, {}, malo, 100)["ok"]


def test_ta_en_una_condicion_se_rechaza():
    cod = "float x = close > open and ta.highest(high, 5) > close ? 1.0 : 0.0"
    with pytest.raises(em.PineError):
        em.Transpilador(cod)
