"""El régimen de opciones de la sesión T solo puede usar datos publicados antes de T."""
import pandas as pd
import numpy as np
from minero import regimen


def test_sin_mirar_el_futuro(tmp_path, monkeypatch):
    fechas = pd.bdate_range("2020-01-01", periods=400)
    d = pd.DataFrame({"date": fechas.strftime("%Y-%m-%d"), "price": np.arange(400.0),
                      "dix": np.linspace(0.3, 0.5, 400), "gex": np.arange(400.0) * 1e6})
    d.to_csv(tmp_path / "DIX.csv", index=False)
    monkeypatch.setattr(regimen, "CARPETA", tmp_path)
    monkeypatch.setattr(regimen, "HISTORIA", tmp_path / "DIX.csv")
    regimen.diario.cache_clear()
    t = [int(x.strftime("%Y%m%d")) for x in fechas[300:310]]
    r = regimen.por_sesion(t)
    # cada sesión toma el dato del día hábil anterior, nunca el suyo
    assert (r["fecha_dato"].values < np.array(t)).all()
    assert (r["gex"].values == (np.arange(299, 309) * 1e6)).all()
    regimen.diario.cache_clear()
