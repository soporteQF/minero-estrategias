"""Importador del DIX.csv que sube Miguel: revisa el formato y une con la historia."""
import pandas as pd
import pytest
from minero.data import opciones


def _csv(p, fechas, dix=0.45, gex=3e9):
    pd.DataFrame({"date": fechas, "price": 5000.0, "dix": dix, "gex": gex}).to_csv(p, index=False)


def test_une_y_gana_lo_nuevo(tmp_path, monkeypatch):
    monkeypatch.setattr(opciones, "CARPETA", tmp_path)
    monkeypatch.setattr(opciones, "HISTORIA", tmp_path / "DIX.csv")
    monkeypatch.setattr(opciones, "ESPEJO", tmp_path / "no_hay.csv")
    _csv(tmp_path / "a.csv", ["2026-11-02", "2026-11-03"])
    opciones.importar(tmp_path / "a.csv", log=lambda m: None)
    _csv(tmp_path / "b.csv", ["2026-11-03", "2026-11-04"], dix=0.5)
    r = opciones.importar(tmp_path / "b.csv", log=lambda m: None)
    h = pd.read_csv(tmp_path / "DIX.csv")
    assert r["dias_nuevos"] == 1 and len(h) == 3
    assert h.set_index("date").loc["2026-11-03", "dix"] == 0.5


def test_rechaza_formato_raro(tmp_path):
    pd.DataFrame({"fecha": ["2026-11-02"], "valor": [1]}).to_csv(tmp_path / "x.csv", index=False)
    with pytest.raises(opciones.ArchivoMalo):
        opciones.leer(tmp_path / "x.csv")
    _csv(tmp_path / "y.csv", ["2026-11-02"], dix=45.0)      # DIX en % en vez de fracción
    with pytest.raises(opciones.ArchivoMalo):
        opciones.leer(tmp_path / "y.csv")
