"""B2: sin MINERO_MIN_DUKAS la descarga de Dukascopy no tiene límite de tiempo (antes el límite era 'ya')."""
from datetime import date, timedelta
from minero.data import mercados


def test_dukascopy_sin_variable_no_se_queda_sin_tiempo(monkeypatch, tmp_path):
    monkeypatch.delenv("MINERO_MIN_DUKAS", raising=False)
    monkeypatch.setattr(mercados, "RAW_DIR", tmp_path)
    pedidos = []
    monkeypatch.setattr(mercados, "_bajar", lambda url, **k: pedidos.append(url) or b"x")
    hace = date.today() - timedelta(days=5)
    n = mercados.descargar_dukascopy("EURUSD", log=lambda m: None, desde=hace)
    assert n == len(pedidos) > 0
