"""A4: la prueba 'ventaja sobre entrar siempre' funciona con estrategias de solo cortos y mide los dos lados."""
import pandas as pd
from minero import profiles
from minero.metrics import stats
from minero.strategy import backtest
from minero.validate import base_siempre, sesiones, recorte, PERIODOS


def _spec(lados):
    return {"nombre": f"prueba_{lados}", "simbolo": "NQ", "tf": "M15", "lados": lados,
            "sesion": {"inicio": "09:45", "ultima_entrada": "11:00", "cierre": "15:55"},
            "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "ema", "n": 20}]}]},
            "stop": {"atr": 1.5}, "objetivo": {"r": 1.5}, "max_ops_dia": 1}


def _correr(lados):
    perfil = profiles.cargar("dinero_real")
    a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    dias = sesiones("NQ", a, b)
    s = _spec(lados)
    tr = recorte(backtest(s, perfil=perfil), a, b)
    return base_siempre(s, perfil, tr, a, b, dias), tr


def test_solo_cortos_no_rompe():
    stb, tr = _correr("corto")
    assert len(tr) > 0 and (tr["dir"] < 0).all()
    assert stb["cortos"] == len(tr) and stb["largos"] == 0
    assert isinstance(stb["media_op"], float)


def test_ambos_mide_los_dos_lados():
    stb, tr = _correr("ambos")
    assert stb["largos"] > 0 and stb["cortos"] > 0


def test_stats_sin_operaciones_trae_todas_las_claves():
    st = stats(pd.DataFrame({"tday": [], "pnl": []}), sesiones("NQ", 20170101, 20171231))
    assert st["ops"] == 0 and st["media_op"] == 0.0 and "anios_pos" in st
