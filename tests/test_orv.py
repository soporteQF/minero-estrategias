"""Bloque orv (rango de apertura y retroceso al VWAP): reglas del video, espejo y que no mire el futuro."""
import numpy as np
from minero.data.store import barras
from minero.indicators import Indicadores, _orv
from minero.strategy import espejo

BASE = dict(orb=15, modo=2, tol=0.0, esp=5, prev=2, conf=0, rota=0, sk=0.5, frc=0.7, ext=0.0, dmin=0.0)


def _llamar(velas, espejado=False, **k):
    """Velas de 5 minutos desde las 9:30, con el VWAP fijo en 100 y ATR 1."""
    x = np.array(velas, float); n = len(x)
    if espejado:
        x = 200 - x; x = x[:, [0, 2, 1, 3]]
    q = dict(BASE, **k)
    return _orv(x[:, 0], x[:, 1], x[:, 2], x[:, 3], np.full(n, 100.0), np.ones(n), np.full(n, 20250102, np.int64),
                570 + 5 * np.arange(n, dtype=np.int64), *[q[a] for a in BASE])


RANGO = [(104, 106, 98, 99), (99, 99.5, 95, 96), (96, 98, 94, 97)]        # 94 a 106
TOQUE = [(97, 100.2, 96, 96.5)]                                           # toca el VWAP y se da la vuelta


def test_rebote_objetivo_extremo_del_rango():
    sig, st, tg = _llamar(RANGO + TOQUE)
    assert list(np.flatnonzero(sig)) == [3] and sig[3] == -1 and tg[3] == 94 and st[3] == 96.5 + 6
    sig, st, tg = _llamar(RANGO + TOQUE, espejado=True)
    assert sig[3] == 1 and tg[3] == 106 and st[3] == 103.5 - 6


def test_segundo_rebote_busca_el_extremo_del_dia():
    v = RANGO + TOQUE + [(96.5, 97, 92, 95), (95, 100, 94.5, 98), (98, 98.5, 95, 95.5)]
    sig, _, tg = _llamar(v)
    assert list(np.flatnonzero(sig)) == [3, 6] and tg[6] == 92
    assert list(np.flatnonzero(_llamar(v, rota=1)[0])) == [6] and list(np.flatnonzero(_llamar(v, rota=2)[0])) == [3]


def test_cruce_pide_todo_el_cuerpo():
    v = RANGO + [(97, 101, 96, 100.5), (100.5, 102, 100.2, 101.5)]
    sig, _, tg = _llamar(v)
    assert list(np.flatnonzero(sig)) == [4] and sig[4] == 1 and abs(tg[4] - (101.5 + 0.7 * 4.5)) < 1e-9
    assert not _llamar(v, modo=0)[0].any()


def test_no_mira_el_futuro():
    b = barras("NQ", "M5"); corte = 40000

    class Corta:
        pass
    c = Corta(); c.tf, c.sym, c.df = b.tf, b.sym, b.df
    for x in ("o", "h", "l", "c", "v", "dv", "tday", "mod", "dow"):
        setattr(c, x, getattr(b, x)[:corte])
    for modo in range(3):
        for n in ("orv", "orv_st", "orv_tg"):
            q = dict(modo=modo, prev=2)
            assert np.array_equal(Indicadores(b).get(n, **q)[:corte], Indicadores(c).get(n, **q), equal_nan=True)
        assert (Indicadores(b).get("orv", modo=modo, prev=2)[:corte] != 0).sum() > 20


def test_espejo():
    assert espejo({"gt": [{"i": "orv", "modo": 1}, {"v": 0.5}]}) == {"lt": [{"i": "orv", "modo": 1}, {"v": -0.5}]}


def test_el_panel_la_explica_en_palabras():
    from minero.nombres import base
    from minero.panel import describir
    for modo in range(3):
        q = dict(BASE, modo=modo, rota=1, dmin=2.0, tol=0.25)
        s = dict(simbolo="NQ", tf="M5", entrada_larga={"y": [{"gt": [{"i": "orv", **q}, {"v": 0.5}]}]},
                 stop={"nivel": {"i": "orv_st", **q}}, objetivo={"nivel": {"i": "orv_tg", **q}, "r_min": 1.0}, orden={"tipo": "mercado"})
        assert base(s)[0].startswith("Rango de apertura y VWAP M5")
        e = describir(s)
        assert "primeros 15 minutos" in e["entrada"][0] and "Stop a 0,5 veces" in " ".join(e["salida"])
        assert not any("{" in x for x in e["entrada"] + e["salida"])
