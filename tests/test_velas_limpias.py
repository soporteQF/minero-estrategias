"""Las velas limpias reemplazan sesión por sesión sin mover niveles, y sin archivo no cambia nada."""
import numpy as np
import pandas as pd
import pytest
from minero.data import build
from test_datos_calidad import _velas


def _almacen():
    s = _velas("2024-01-02", 6, precio=100.0, seed=3)
    s["raw_c"] = s["c"]
    for col in ("o", "h", "l", "c"):      # ajuste por roll: el nivel del almacén es 1,1 veces el del contrato
        s[col] *= 1.1
    return s


def _limpia():
    n = _velas("2024-01-02", 6, precio=100.0, seed=3)
    n["c"] = n["c"] * (1 + np.where(np.arange(len(n)) % 10 == 0, 1e-4, 0.0))      # cierres mejor medidos
    n["v"] = 777.0
    return n[["ts", "o", "h", "l", "c", "v", "tday"]]


def test_cambia_velas_y_conserva_niveles():
    s, n = _almacen(), _limpia()
    x, k = build.cambiar_velas(s, n)
    assert k == 6 and len(x) == len(s) and (x["v"] == 777).all() and (x["seg"] == build.SEG["limpia"]).all()
    assert np.allclose(x["c"] / x["raw_c"], 1.1) and np.array_equal(x["ts"], s["ts"])


def test_sesion_incompleta_no_reemplaza():
    s, n = _almacen(), _limpia()
    t = int(s["tday"].iloc[-1])
    n = n[(n["tday"] != t) | (n["ts"].dt.hour < 12)]
    x, k = build.cambiar_velas(s, n)
    assert k == 5 and (x.loc[x["tday"] == t, "v"] == 100).all() and len(x) == len(s)


def test_sin_archivo_no_cambia_nada(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "RAW_DIR", tmp_path); monkeypatch.setattr("minero.config.EXTRA_DIR", tmp_path)
    s = _almacen()
    x, k = build.cambiar_velas(s, build.velas_limpias("NQ"))
    assert k == 0 and x is s


def test_los_anios_del_examen_no_entran(tmp_path, monkeypatch):
    from minero.data import limpias
    monkeypatch.setattr(limpias, "RAW_DIR", tmp_path)
    d = pd.concat([_velas("2015-03-02", 3), _velas("2019-03-04", 3)])
    p = pd.DataFrame({"Date": d["ts"].dt.strftime("%Y-%m-%d"), "Time": d["ts"].dt.strftime("%H:%M:%S"), "Open": d["o"],
                      "High": d["h"], "Low": d["l"], "Close": d["c"], "Volume": d["v"]})
    p.to_parquet(tmp_path / "nq_1min_2019.parquet")
    _, x = limpias.reunir("NQ", parquet=tmp_path)
    assert x["tday"].min() == 20190304 and x["tday"].nunique() == 3


def test_solo_van_al_repositorio_si_es_privado(monkeypatch, tmp_path):
    import importlib.util
    from pathlib import Path
    e = importlib.util.spec_from_file_location("velas_al_repo", Path(__file__).resolve().parents[1] / "scripts" / "velas_al_repo.py")
    m = importlib.util.module_from_spec(e); e.loader.exec_module(m)
    for visto in ("public", "internal", None):
        monkeypatch.setattr(m, "visibilidad", lambda v=visto: v)
        with pytest.raises(SystemExit):
            m.main([str(tmp_path)])
    n = _limpia().drop(columns="tday")
    n["ts"] = n["ts"] - pd.Timedelta(days=3650)            # 2014: los años del examen no entran ni en privado
    n.to_parquet(tmp_path / "NQ_limpias.parquet")
    monkeypatch.setattr(m, "visibilidad", lambda: "private"); monkeypatch.setattr(m, "DESTINO", tmp_path / "destino")
    with pytest.raises(SystemExit):
        m.main([str(tmp_path)])
    assert not (tmp_path / "destino").exists()
