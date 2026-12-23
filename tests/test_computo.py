"""B9 y B10: menos cómputo repetido sin cambiar resultados."""
import pandas as pd
from minero import profiles
from minero.strategy import backtest, _MEMO_BT, _CACHE_IND
from minero.data.store import limpiar_caches, barras
from minero.validate import sesiones, recorte

S = {"nombre": "prueba", "simbolo": "NQ", "tf": "M15", "lados": "ambos",
     "sesion": {"inicio": "09:45", "ultima_entrada": "11:00", "cierre": "15:55"},
     "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "ema", "n": 20}]}]},
     "stop": {"atr": 1.5}, "objetivo": {"r": 1.5}, "max_ops_dia": 1}


def test_backtest_hasta_da_lo_mismo_que_toda_la_historia():
    p = profiles.cargar("dinero_real")
    todo = recorte(backtest(S, perfil=p), 20170101, 20211231).reset_index(drop=True)
    corto = recorte(backtest(S, perfil=p, hasta=20211231), 20170101, 20211231).reset_index(drop=True)
    pd.testing.assert_frame_equal(todo, corto)


def test_memo_devuelve_copia_y_se_vacia_con_los_datos():
    p = profiles.cargar("dinero_real")
    a = backtest(S, perfil=p)
    a["pnl"] = 0.0                                 # quien recibe el resultado puede modificarlo
    b = backtest(S, perfil=p)
    assert (b["pnl"] != 0).any()
    assert _MEMO_BT and _CACHE_IND
    limpiar_caches()
    assert not _MEMO_BT and not _CACHE_IND


def test_cache_de_indicadores_no_mezcla_barras():
    from minero.strategy import Evaluador
    b1 = barras("NQ", "M15")
    e1 = Evaluador(b1)
    limpiar_caches()
    b2 = barras("NQ", "M15")
    assert b2 is not b1 and Evaluador(b2).ind is not e1.ind


def test_sesiones_cacheadas_no_se_contaminan():
    d = sesiones("NQ")
    d[:] = 0
    assert sesiones("NQ")[0] != 0
