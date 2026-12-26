"""Examen de 2014 a jul-2016: reglas, una sola vez, y nada de precios en el repositorio."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from minero import examen_limpio as ex

RAIZ = Path(__file__).resolve().parent.parent


def test_reglas_del_veredicto():
    bien = dict(ops=100, pf=1.3, p_gana=0.95, media_op=20, media_siempre=None, neto_epoca=500, p_si_igual=0.5)
    assert ex.veredicto(**bien) == "pasa"
    for cambio in (dict(ops=29), dict(pf=1.04), dict(p_gana=0.89), dict(media_siempre=20), dict(neto_epoca=-1)):
        assert ex.veredicto(**{**bien, **cambio}) == "duda"
    assert ex.veredicto(**{**bien, "pf": 0.9, "p_gana": 0.2, "p_si_igual": 0.01}) == "falla"
    assert ex.veredicto(**{**bien, "pf": 0.9, "p_gana": 0.2, "p_si_igual": 0.2}) == "duda"


def test_confianza():
    si = dict(a=True, b=None); no = dict(a=True, b=False)
    assert [ex.confianza(v, e) for v, e in (("pasa", si), ("pasa", no), ("duda", si), ("duda", no), ("falla", si))] == \
        ["alto", "medio", "medio", "bajo", "alerta"]


class _Base:
    def __init__(self, filas):
        self.filas = filas

    def execute(self, *_):
        return self

    def fetchall(self):
        return self.filas


def test_una_sola_vez_y_contado(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "ESTADO_DIR", tmp_path)
    (tmp_path / "validacion_limpia").mkdir()
    (tmp_path / "validacion_limpia" / "vieja.json").write_text("{}")
    c = _Base([("h0", "vieja", "NQ", "{}"), ("h1", "nueva", "NQ", "{}"), ("h1", "copia", "ES", "{}"), ("h2", "eth", "ETH", "{}")])
    assert [n for n, _, _ in ex.pendientes(c)] == ["nueva"]
    ex.guardar("nueva", "h1", dict(veredicto="pasa"))
    assert ex.pendientes(c) == []                         # la copia exacta no lo repite
    k = ex.cuenta()
    assert k["total"] == 2 and {x["nombre"] for x in k["dadas"]} == {"vieja", "nueva"}
    ex.guardar("nueva", "h1", dict(veredicto="pasa"))
    assert ex.cuenta()["total"] == 2


def test_no_acepta_los_anios_de_reserva(tmp_path, monkeypatch):
    ts = pd.date_range("2013-05-06 09:30", periods=50, freq="min")
    pd.DataFrame(dict(ts=ts, o=1.0, h=1.0, l=1.0, c=1.0, v=1, ajuste=1.0)).to_parquet(tmp_path / "NQ_examen.parquet")
    monkeypatch.setenv("MINERO_EXAMEN", str(tmp_path)); ex.velas.cache_clear()
    with pytest.raises(ValueError, match="reserva"):
        ex.velas("NQ")


def test_remuestreo_centrado():
    m = ex._remuestreo(np.random.default_rng(0).normal(1, 1, 600), k=2000)
    assert abs(m.mean() - 1) < 0.15 and (m > 0).all()


def test_los_resultados_no_llevan_precios():
    claves = {"estado", "veredicto", "periodo", "texto", "ops", "pf", "neto", "dd", "confianza", "extras", "p_gana", "sharpe", "sharpe_2022"}
    for p in (RAIZ / "estado" / "validacion_limpia").glob("*.json"):
        v = json.loads(p.read_text(encoding="utf-8"))
        assert set(v) <= claves, p.name
        assert not any(isinstance(x, list) for x in v.values()) and not re.search(r"\d{4}-\d{2}-\d{2}", json.dumps(v))
