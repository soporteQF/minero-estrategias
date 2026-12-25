"""Bloque previa: caja de los minutos anteriores a las 9:30, con la dirección de la noche, sin mirar el futuro."""
import json
import numpy as np
from minero.data.store import barras
from minero.indicators import _previa
from minero.strategy import espejo


def _spec():
    return json.load(open("docs/investigacion/caja_previa_apertura_M5.json", encoding="utf-8"))


def _datos():
    """Los datos sintéticos empiezan a las 9:30: se adelantan 90 minutos para que haya caja previa."""
    b = barras("NQ", "M5")
    return [np.asarray(x) for x in (b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                                    b.tday.astype(np.int64), b.mod.astype(np.int64) - 90)]


def test_caja_a_mano():
    o, h, l, c, td, mod = X = _datos()
    sig, hi, lo = _previa(*X, 5, 60, 1.2, 20); k = np.flatnonzero(sig != 0)
    assert len(k) > 500 and (mod[k] == 565).all()
    assert (sig != 0).sum() < (_previa(*X, 5, 60, 0.0, 20)[0] != 0).sum()       # la condición de ancho quita días
    for i in k[::97]:
        dia = np.flatnonzero(td == td[i]); d = dia[(mod[dia] >= 510) & (mod[dia] < 570)]
        assert hi[i] == h[d].max() and lo[i] == l[d].min() and sig[i] == np.sign(c[i] - o[dia[0]])
    assert np.isnan(hi[mod < 565]).all()


def test_no_mira_el_futuro():
    X = _datos(); corte = 20000
    for a, b in zip(_previa(*X, 5, 90, 1.2, 20), _previa(*(x[:corte] for x in X), 5, 90, 1.2, 20)):
        assert np.array_equal(a[:corte], b, equal_nan=True)


def test_espejo():
    assert espejo({"gt": [{"i": "previa"}, {"v": 0.5}]}) == {"lt": [{"i": "previa"}, {"v": -0.5}]}
    assert espejo({"i": "previa_h", "ancho": 90}) == {"i": "previa_l", "ancho": 90}


def test_el_panel_la_explica_en_palabras():
    from minero.nombres import base
    from minero.panel import describir
    x = describir(_spec())
    assert base(_spec())[0].startswith("Caja previa a la apertura M5") and "{" not in json.dumps(x["entrada"])
