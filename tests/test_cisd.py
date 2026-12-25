"""Bloque cisd (reel "Fractal + CISD"): barrido de la vela de 1 hora, línea, objetivos y que no mire el futuro."""
import numpy as np
from minero.data.store import barras
from minero.indicators import Indicadores, _cisd
from minero.strategy import espejo

DIA = 20250102


def _llamar(velas, modo=1, vida=1, ret=0.0, uno=0, mecha=0.0, giro=1, dmin=0.0, espejado=False):
    """Velas de 15 minutos desde las 10:00 NY (4 por hora), ATR 1."""
    x = np.array(velas, float); n = len(x)
    if espejado:
        x = 200 - x; x = x[:, [0, 2, 1, 3]]
    return _cisd(x[:, 0], x[:, 1], x[:, 2], x[:, 3], np.ones(n), np.full(n, DIA, np.int64),
                 600 + 15 * np.arange(n, dtype=np.int64), 15, 60, modo, vida, ret, dmin, 0.0, uno, mecha, giro)


C1 = [(100, 101, 99, 100.5), (100.5, 102, 100, 101), (101, 101.5, 98, 99), (99, 100, 98.5, 99.5)]     # rango 98 a 102
C2 = [(99.5, 100, 99, 99.8), (99.8, 100.2, 98.6, 98.8), (98.8, 99, 97, 97.6), (97.6, 100.6, 97.5, 100.4)]
C3 = [(100.4, 100.8, 99.7, 100.6), (100.6, 104, 100.5, 103.8)]


def test_el_orden_del_reel():
    sig, st, og, lv = _llamar(C1 + C2 + C3)
    assert list(np.flatnonzero(sig)) == [7] and sig[7] == 1       # al cierre de C2, no antes
    assert st[7] == 97 and lv[7] == 99.8 and og[7] == 100.2       # mínimo del barrido, apertura y máximo de la racha


def test_corto_es_el_espejo():
    sig, st, og, lv = _llamar(C1 + C2 + C3, espejado=True)
    assert list(np.flatnonzero(sig)) == [7] and sig[7] == -1 and st[7] == 103 and abs(lv[7] - 100.2) < 1e-9


def test_sin_cierre_dentro_no_hay_reel_y_si_hay_ruptura():
    fuera = C2[:3] + [(97.6, 97.9, 96.5, 97)]
    assert not _llamar(C1 + fuera + C3)[0].any()
    sig, st, _, _ = _llamar(C1 + fuera + C3, modo=4)
    assert sig[7] == -1 and st[7] == 100.2


def test_mecha_y_cisd_opcional():
    # mecha de abajo: de 97 a 99,5 en un rango de 97 a 100,6 = 69 %
    assert _llamar(C1 + C2 + C3, mecha=0.6)[0].any() and not _llamar(C1 + C2 + C3, mecha=0.75)[0].any()
    tibio = C2[:3] + [(97.6, 99, 97.5, 98.9)]                     # cierra dentro, pero bajo la línea
    assert not _llamar(C1 + tibio + C3)[0].any() and _llamar(C1 + tibio + C3, giro=0)[0][7] == 1
    assert list(np.flatnonzero(_llamar(C1 + tibio + C3, modo=3)[0])) == [8]      # el CISD llega en C3


def test_no_mira_el_futuro():
    b = barras("NQ", "M5"); corte = 20000

    class Corta:
        pass
    c = Corta(); c.tf, c.sym, c.df = b.tf, b.sym, b.df
    for x in ("o", "h", "l", "c", "v", "dv", "tday", "mod", "dow"):
        setattr(c, x, getattr(b, x)[:corte])
    for modo in range(6):
        for n in ("cisd", "cisd_st", "cisd_tg", "cisd_lv"):
            q = dict(modo=modo, vida=2)
            assert np.array_equal(Indicadores(b).get(n, **q)[:corte], Indicadores(c).get(n, **q), equal_nan=True)
        assert (Indicadores(b).get("cisd", modo=modo)[:corte] != 0).sum() > 20


def test_espejo():
    assert espejo({"gt": [{"i": "cisd", "modo": 1}, {"v": 0.5}]}) == {"lt": [{"i": "cisd", "modo": 1}, {"v": -0.5}]}


def test_el_panel_la_explica_en_palabras():
    from minero.nombres import base
    from minero.panel import describir
    q = dict(hm=60, modo=1, mecha=0.5)
    s = dict(simbolo="NQ", tf="M5", entrada_larga={"y": [{"gt": [{"i": "cisd", **q}, {"v": 0.5}]}]},
             stop={"nivel": {"i": "cisd_st", **q}}, objetivo={"nivel": {"i": "cisd_tg", "k": 2, **q}}, orden={"tipo": "mercado"})
    assert base(s)[0].startswith("Barrido y CISD M5")
    e = describir(s)
    assert "1 hora barre el mínimo" in e["entrada"][0] and "mecha de al menos 50 %" in e["entrada"][1]
    assert not any("{" in x for x in e["entrada"] + e["salida"])
