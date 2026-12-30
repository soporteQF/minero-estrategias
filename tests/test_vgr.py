"""Bloque vgr: cuerpo de la vela en rangos típicos de la sesión regular de días ya cerrados, sin mirar el futuro."""
import json
import numpy as np
from minero.data.store import barras
from minero.indicators import _vgr
from minero.strategy import backtest, espejo


def _datos():
    b = barras("NQ", "M15")
    return [np.asarray(x) for x in (b.o.astype(float), b.h.astype(float), b.l.astype(float), b.c.astype(float),
                                    b.tday.astype(np.int64), b.mod.astype(np.int64))]


def test_a_mano():
    o, h, l, c, td, mod = X = _datos()
    v = _vgr(*X, 20)
    dias = np.unique(td)
    rt = {}
    for d in dias:
        k = np.flatnonzero((td == d) & (mod >= 570) & (mod < 960))
        if len(k):
            rt[d] = h[k].max() / l[k].min() - 1
    for i in np.flatnonzero(~np.isnan(v))[::211]:
        prev = [rt[d] for d in dias if d < td[i] and d in rt][-20:]
        assert abs(v[i] - (c[i] - o[i]) / (np.mean(prev) * o[i])) < 1e-9


def test_sin_futuro():
    X = _datos(); v = _vgr(*X, 20); n = len(X[0]) // 2
    w = _vgr(*[x[:n] for x in X], 20)
    assert np.allclose(v[:n], w, equal_nan=True)


def test_estrategia_corre():
    s = json.load(open("docs/investigacion/vela_grande_alcista_M15.json", encoding="utf-8"))
    assert espejo({"gt": [{"i": "vgr"}, {"v": 0.1}]}) == {"lt": [{"i": "vgr"}, {"v": -0.1}]}
    s["entrada_larga"] = {"gt": [{"i": "vgr", "look": 20}, {"v": 0.02}]}     # datos sintéticos: solo el bloque
    t = backtest(s, simbolo="NQ")
    assert len(t) > 0 and (t.dir == 1).all() and (t.entrada.dt.hour * 60 + t.entrada.dt.minute <= 630).all()
