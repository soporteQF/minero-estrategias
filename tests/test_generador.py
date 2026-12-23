"""A3: una estrategia que no opera recibe el peor puntaje, nunca NaN."""
import numpy as np
from minero import generator


def _sin_operaciones():
    return {"nombre": "nunca", "simbolo": "NQ", "tf": "M5",
            "sesion": {"inicio": "09:30", "ultima_entrada": "11:00", "cierre": "15:55"},
            "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"v": 1e12}]}]}, "lados": "largo",
            "stop": {"atr": 1.5}, "max_ops_dia": 1}


def test_puntaje_sin_operaciones_no_es_nan():
    sc, st = generator.puntaje(_sin_operaciones())
    assert st["ops"] == 0
    assert np.isfinite(sc) and sc <= -1.0 + 1e-9


def test_orden_con_nan_no_lo_pone_primero():
    sc = np.nan_to_num(np.array([0.5, 1.2, np.nan, 0.1]), nan=-1e9)
    assert int(np.argsort(sc)[::-1][0]) == 1


def test_mutar_respeta_las_temporalidades():
    import random
    r = random.Random(3)
    s = generator.aleatoria(r, "NQ", ("M15",))
    tfs = {generator.mutar(s, r, ("M15", "H1"))["tf"] for _ in range(400)}
    assert tfs <= {"M15", "H1"} and "H1" in tfs
