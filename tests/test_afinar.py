"""B3: el afinado converge y no termina 'estable' sin versión final."""
import json
import random
from pathlib import Path
from minero.afinar import contar_estable, semilla_vecinas, genes_base, vecinas

BASE = json.loads((Path(__file__).resolve().parent.parent / "strategies" / "zona_de_ruido_A.json").read_text(encoding="utf-8"))


def test_sin_final_no_cuenta_como_estable():
    corridas = [dict(final=None, estable=2)]
    assert contar_estable(corridas, {"huella": None}, None) == 0
    assert contar_estable(corridas, None, None) == 0


def test_misma_final_suma():
    assert contar_estable([dict(final="abc", estable=1)], {"huella": "abc"}, "abc") == 2
    assert contar_estable([dict(final="abc", estable=1)], {"huella": "xyz"}, "abc") == 0


def test_vecinas_fijas_por_candidata():
    g = genes_base(BASE)
    a = vecinas(g, 12, random.Random(semilla_vecinas(g, BASE)))
    b = vecinas(g, 12, random.Random(semilla_vecinas(g, BASE)))
    assert a == b
