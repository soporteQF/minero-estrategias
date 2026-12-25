"""Bloque aper: continuación en los primeros minutos desde las 9:30, sin mirar el futuro."""
import json
import numpy as np
from minero.data.store import barras
from minero.indicators import _aper
from minero.strategy import espejo


def _spec():
    return json.load(open("docs/investigacion/continuacion_apertura_M5.json", encoding="utf-8"))


def _datos():
    """Los datos sintéticos empiezan a las 9:30: se adelantan 90 minutos para que haya caja previa."""
    b = barras("NQ", "M5")
    return [np.asarray(x) for x in (b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                                    b.tday.astype(np.int64), b.mod.astype(np.int64) - 90)]


def test_senal_a_mano():
    o, h, l, c, td, mod = X = _datos()
    sig = _aper(*X, 5, 5, 30, 0.0, 90, 0.0, 20); k = np.flatnonzero(sig)
    assert len(k) > 200 and (mod[k] >= 570).all() and (mod[k] + 5 <= 600).all()
    for i in k[::37]:
        dia = np.flatnonzero(td == td[i]); previa = dia[mod[dia] == 565][0]
        if sig[i] > 0:
            assert c[previa] > o[dia[0]] and c[i] > h[previa] and c[i] > h[i - 1]
        else:
            assert c[previa] < o[dia[0]] and c[i] < l[previa] and c[i] < l[i - 1]
    con = _aper(*X, 5, 5, 30, 1.1, 90, 1.5, 20)          # los filtros solo quitan señales
    assert 0 < (con != 0).sum() < len(k) and (con[con != 0] == sig[con != 0]).all()


def test_no_mira_el_futuro():
    X = _datos(); corte = 20000
    a = _aper(*X, 5, 5, 30, 1.1, 90, 1.5, 20); b = _aper(*(x[:corte] for x in X), 5, 5, 30, 1.1, 90, 1.5, 20)
    assert np.array_equal(a[:corte], b)


def test_espejo():
    assert espejo({"gt": [{"i": "aper"}, {"v": 0.5}]}) == {"lt": [{"i": "aper"}, {"v": -0.5}]}


def test_el_panel_la_explica_en_palabras():
    from minero.nombres import base
    from minero.panel import describir
    x = describir(_spec())
    assert base(_spec())[0].startswith("Continuación de apertura M5") and "{" not in json.dumps(x["entrada"])
