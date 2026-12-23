"""A5: un fallo puntual no tumba la corrida."""
import json
import pandas as pd
import pytest
from minero import registro as reg
from minero import trabajador
from minero.data import mercados


def test_papel_sigue_con_las_demas_si_una_falla(tmp_path, monkeypatch):
    c = reg.conectar(tmp_path / "r.db")
    buena = {"nombre": "buena", "simbolo": "NQ", "tf": "M15", "lados": "ambos",
             "sesion": {"inicio": "09:45", "ultima_entrada": "11:00", "cierre": "15:55"},
             "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "ema", "n": 20}]}]},
             "stop": {"atr": 1.5}, "objetivo": {"r": 1.5}, "max_ops_dia": 1}
    rota = dict(buena, nombre="rota", simbolo="NO_EXISTE")
    banda = {"p1": [0] * 250, "p5": [0] * 250, "p25": [0] * 250, "p50": [0] * 250, "dd_p95": [0] * 250, "dd_p99": [0] * 250,
             "esperado": {"mu": 5.0, "sd": 100.0, "ops_ses": 0.5, "sesiones": 1000, "mu_fuera": 5.0, "sd_fuera": 100.0, "n_fuera": 500}}
    reg.alta(c, rota, "prueba", "dinero_real", 20250101, banda=banda)
    reg.alta(c, buena, "prueba", "dinero_real", 20250101, banda=banda)
    errores = []
    filas = trabajador.paso_papel(c, trabajador.cfg(), lambda m: None, errores)
    assert [f["nombre"] for f in filas] == ["buena"]
    assert len(errores) == 1 and "rota" in errores[0]


def test_mercado_se_arma_aunque_la_descarga_falle(monkeypatch, tmp_path):
    def falla(*a, **k):
        raise RuntimeError("Binance caído")
    monkeypatch.setattr(mercados, "descargar_binance", falla)
    monkeypatch.setattr(mercados, "construir", lambda sym, log=print: dict(filas=10, hasta="2025-06-30 15:59:00", fuente="binance"))
    monkeypatch.setattr(mercados, "STORE_DIR", tmp_path)
    pd.DataFrame({"ts": pd.to_datetime(["2025-06-30 15:59"])}).to_parquet(tmp_path / "BTC_M1.parquet")
    r = mercados.actualizar("BTC", log=lambda m: None)
    assert r["error"] and "Binance" in r["error"]
