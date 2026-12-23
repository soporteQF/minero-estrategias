"""C8: una correlación NaN no deja pasar una estrategia muy parecida."""
import numpy as np
from minero.biblioteca import corr_max


def test_nan_no_esconde_una_correlacion_alta():
    d = np.array([1.0, -1.0, 2.0, -2.0, 1.0])
    plana = np.zeros(5)                   # sin varianza: corrcoef da NaN
    igual = d * 3
    with np.errstate(invalid="ignore", divide="ignore"):
        assert np.isnan(max([float(np.corrcoef(d, p)[0, 1]) for p in (plana, igual)]))   # lo que pasaba antes
    assert corr_max(d, [plana, igual]) > 0.99
    assert corr_max(d, []) == 0.0 and corr_max(d, [plana]) == 0.0
