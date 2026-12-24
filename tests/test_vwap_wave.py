"""Bloque vww (reel "VWAP Wave System"): estados, setups, delta aproximado y que no mire el futuro."""
import numpy as np
import pandas as pd
from minero.data.store import barras, delta_velas
from minero.indicators import Indicadores, _vww
from minero.strategy import espejo


def _llamar(velas, setups, k=1.0, acc=2, bal=3, maxr=9, dmin=0.0, dfr=None):
    """velas: (o, h, l, c) con VWAP fijo en 100 y desviación 1 (bandas en 101 y 99)."""
    x = np.array(velas, float); n = len(x)
    return _vww(x[:, 0], x[:, 1], x[:, 2], x[:, 3], np.full(n, 100.0), np.ones(n), np.full(n, 20250102, np.int64),
                np.ones(n), np.zeros(n) if dfr is None else np.array(dfr, float), np.ones(n), k, acc, bal, setups, maxr, 2,
                0.0, dmin, 0.0, 3.0)


FUERA = [(101.5, 102, 101.4, 101.8), (101.8, 102.5, 101.7, 102.2), (102.2, 102.6, 101.9, 102.0)]
DENTRO = [(100, 100.3, 99.8, 100.1)] * 4


def test_continuacion_en_el_retesteo_de_la_banda():
    velas = FUERA + [(101.9, 102.0, 100.8, 101.6), (101.5, 102.0, 101.4, 101.9)]   # toca 101 y cierra roja; luego verde
    sig, st, tg = _llamar(velas, 1)
    assert list(np.flatnonzero(sig)) == [4] and sig[4] == 1
    assert st[4] == 100.8                                       # extremo de la prueba, no de la vela de entrada
    assert np.isclose(tg[4], 101.9 + 3 * (101.9 - 100.8))


def test_rechazo_del_extremo_en_balance_va_al_vwap():
    velas = DENTRO + [(100.8, 101.3, 100.7, 100.75), (100.7, 100.8, 100.4, 100.5)]
    sig, st, tg = _llamar(velas, 2)
    assert list(np.flatnonzero(sig)) == [4] and sig[4] == -1 and st[4] == 101.3 and tg[4] == 100.0
    assert not _llamar(velas, 1)[0].any()                       # sin aceptación fuera no hay continuación


def test_delta_en_contra_no_confirma_y_solo_la_primera_prueba():
    velas = FUERA + [(101.2, 101.9, 100.9, 101.8)]
    assert _llamar(velas, 1, dmin=0.2, dfr=[0, 0, 0, -0.5])[0][3] == 0
    assert _llamar(velas, 1, dmin=0.2, dfr=[0, 0, 0, 0.5])[0][3] == 1
    dos = velas + [(101.8, 102.4, 101.6, 102.2), (101.2, 101.9, 100.9, 101.8)]
    assert _llamar(dos, 1, maxr=9)[0][5] == 1 and _llamar(dos, 1, maxr=1)[0][5] == 0


def test_no_mira_el_futuro():
    b = barras("NQ", "M5")
    q = dict(k=1.0, acc=2, bal=3, setups=15)
    todo = Indicadores(b).get("vww", **q)
    corte = 5000

    class Corta:
        pass
    c = Corta(); c.tf, c.sym, c.df = b.tf, b.sym, b.df
    for x in ("o", "h", "l", "c", "v", "dv", "tday", "mod", "dow"):
        setattr(c, x, getattr(b, x)[:corte])
    assert (todo[:corte] != 0).sum() > 20
    assert np.array_equal(todo[:corte], Indicadores(c).get("vww", **q))


def test_espejo_y_delta():
    c = espejo({"gt": [{"i": "vww", "k": 1.0}, {"v": 0.5}]})
    assert c == {"lt": [{"i": "vww", "k": 1.0}, {"v": -0.5}]}
    d = pd.DataFrame(dict(o=[1.0, 2.0, 3.0], c=[2.0, 1.5, 3.0], v=[10, 20, 30]))
    assert list(delta_velas(d)) == [10.0, -20.0, 30.0]          # el doji hereda el signo contra el cierre previo


def test_la_cache_no_pasa_del_tope():
    ind = Indicadores(barras("NQ", "M30"))
    ind.MAX_CACHE = 10
    for k in np.linspace(0.5, 2, 20):
        ind.get("vww", k=float(k))
    assert len(ind._c) <= 10
