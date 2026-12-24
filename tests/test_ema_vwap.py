"""Bloque emv (reel "EMA x VWAP"): cruce, confirmación, retesteo de la EMA y que no mire el futuro."""
import numpy as np
from minero.data.store import barras
from minero.indicators import Indicadores, _emv
from minero.strategy import espejo


def _llamar(velas, ema, modo, prev=1, esp=3, maxr=1, tol=0.0, vivo=1):
    """velas: (o, h, l, c) con VWAP fijo en 100 y ATR 1."""
    x = np.array(velas, float); n = len(x)
    return _emv(x[:, 0], x[:, 1], x[:, 2], x[:, 3], np.full(n, 100.0), np.array(ema, float), np.ones(n),
                np.full(n, 20250102, np.int64), np.arange(n, dtype=np.int64) + 600, modo, prev, esp, maxr, tol, vivo,
                570, 960, 6)


BASE = [(99, 99.2, 98.8, 99.0), (99, 99.4, 98.9, 99.3), (99.3, 101.5, 99.2, 101.2)]   # la EMA cruza en la tercera
EMA = [99.0, 99.1, 100.1]


def test_entra_en_la_confirmacion_o_deja_la_orden_en_la_ema():
    sig, st = _llamar(BASE, EMA, 0)
    assert list(np.flatnonzero(sig)) == [2] and sig[2] == 1 and st[2] == 98.8
    velas = BASE + [(101.2, 101.6, 100.9, 101.4), (101.4, 101.5, 100.3, 101.0), (101.0, 101.3, 100.9, 101.2)]
    ema = EMA + [100.4, 100.5, 100.6]
    sig, _ = _llamar(velas, ema, 1, esp=9)
    assert list(np.flatnonzero(sig)) == [2, 3]           # la vela 4 toca la EMA de la 3: orden llena, no se repite


def test_retesteo_a_mercado_y_cruce_muerto():
    velas = BASE + [(101.2, 101.6, 100.9, 101.4), (100.6, 101.5, 100.3, 101.0)]
    sig, st = _llamar(velas, EMA + [100.4, 100.5], 2)
    assert list(np.flatnonzero(sig)) == [4] and st[4] == 100.3
    malas = BASE + [(101.2, 101.3, 99.8, 99.9), (99.9, 101.5, 99.8, 101.4)]      # cierra al otro lado de la EMA
    assert not _llamar(malas, EMA + [100.4, 100.5], 2)[0].any()


def test_prev_exige_velas_del_otro_lado():
    assert _llamar(BASE, EMA, 0, prev=2)[0].any() and not _llamar(BASE, EMA, 0, prev=3)[0].any()


def test_no_mira_el_futuro():
    b = barras("NQ", "M5"); corte = 20000

    class Corta:
        pass
    c = Corta(); c.tf, c.sym, c.df = b.tf, b.sym, b.df
    for x in ("o", "h", "l", "c", "v", "dv", "tday", "mod", "dow"):
        setattr(c, x, getattr(b, x)[:corte])
    for modo in (0, 1, 2):
        q = dict(n=9, ancla=1, modo=modo, maxr=3)
        todo = Indicadores(b).get("emv", **q)
        assert (todo[:corte] != 0).sum() > 20
        assert np.array_equal(todo[:corte], Indicadores(c).get("emv", **q))


def test_espejo():
    assert espejo({"gt": [{"i": "emv", "n": 9}, {"v": 0.5}]}) == {"lt": [{"i": "emv", "n": 9}, {"v": -0.5}]}


def test_el_panel_la_explica_en_palabras():
    from minero.nombres import base
    from minero.panel import describir
    s = dict(simbolo="NQ", tf="M15", entrada_larga={"y": [{"gt": [{"i": "emv", "n": 9, "ancla": 1, "modo": 0, "prev": 4}, {"v": 0.5}]}]},
             stop={"atr": 2.0}, objetivo={"r": 3}, orden={"tipo": "mercado"})
    assert base(s)[0].startswith("Cruce EMA y VWAP M15")
    e = describir(s)["entrada"]
    assert len(e) == 2 and "desde las 9:30, tras 4 velas" in e[0] and not any("{" in x for x in e)
