"""A2: la etapa 'confirmada' necesita evidencia del papel, no del historial ya usado para elegir."""
import numpy as np
from minero.papel import consistencia

CONF = {"min_ops_confirmar": 30, "min_ops_retirar": 10, "alfa": 0.05, "p_rota": 0.01, "p_alerta": 0.05,
        "recorte_consistencia": 1.0, "previo_sesiones_max": 60, "p_papel_min": 0.9}
EXP = {"mu": 25.0, "sd": 290.0, "ops_ses": 1.0, "sesiones": 2000, "mu_fuera": 25.0, "sd_fuera": 290.0, "n_fuera": 1100}


def _dias(n, media, seed=1, sd=290.0):
    rng = np.random.default_rng(seed)
    return [(20260101 + i, float(x), 1) for i, x in enumerate(rng.normal(media, sd, n))]


def test_sin_papel_la_probabilidad_no_supera_el_liston():
    sq = consistencia([], EXP, 16, CONF)
    assert sq["p_positiva"] < 1 - 0.05 / 16      # antes daba 0,998 sin una sola operación
    assert sq["previo_sesiones"] == 60


def test_papel_mediocre_no_confirma_aunque_el_historial_sea_bueno():
    sq = consistencia(_dias(40, 0.0), EXP, 16, CONF)
    assert sq["decision"] != "confirmar"


def test_papel_fuerte_confirma():
    sq = consistencia(_dias(200, 120.0, sd=200.0), dict(EXP, sd_fuera=200.0), 16, CONF)
    assert sq["decision"] == "confirmar" and sq["p_papel"] > 0.99


def test_liston_etapa3_configurable():
    dias = _dias(51, 80.0, seed=3)
    estricto = consistencia(dias, EXP, 16, CONF)
    suave = consistencia(dias, EXP, 16, dict(CONF, liston_etapa3=0.95))
    assert suave["p_positiva"] == estricto["p_positiva"]
    assert suave["liston_etapa3"] == 0.95 and estricto["liston_etapa3"] > 0.996
