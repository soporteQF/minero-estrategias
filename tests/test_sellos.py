"""B4: no se marca como hecho lo que falló."""
import json
import pandas as pd
from minero import biblioteca, registro as reg
from minero.data import actualizar as act


def test_nq_sin_fuentes_es_error_pero_dia_sin_barras_no(monkeypatch, tmp_path):
    monkeypatch.setattr(act, "STORE_DIR", tmp_path)
    monkeypatch.setattr(act, "EXTRA_DIR", tmp_path / "extra")
    pd.DataFrame({"ts": pd.to_datetime(["2025-06-30 15:59"]), "o": [1.0], "h": [1.0], "l": [1.0], "c": [1.0],
                  "v": [0.0], "raw_c": [1.0], "tday": [20250630], "mod": [959], "seg": [0]}).to_parquet(tmp_path / "NQ_M1.parquet")
    def cae(*a, **k):
        raise ConnectionError("sin red")
    monkeypatch.setattr(act, "_desde_nqdata", cae)
    r = act.actualizar("NQ", ["github_nqdata"], log=lambda m: None)
    assert r["error"] and "sin red" in r["error"]
    monkeypatch.setattr(act, "_desde_nqdata", lambda desde: None)
    r = act.actualizar("NQ", ["github_nqdata"], log=lambda m: None)
    assert r["error"] is None and r["nuevas_barras"] == 0


def test_biblioteca_no_sella_con_errores_y_deja_de_reintentar(monkeypatch, tmp_path):
    c = biblioteca.conectar(reg.conectar(tmp_path / "r.db"))
    c.execute("INSERT INTO biblioteca (huella, nombre, simbolo, tf, origen, fecha, spec) VALUES ('h1','x','NQ','M5','t','2026-01-01',?)",
              (json.dumps({"simbolo": "NQ"}),))
    c.commit()
    monkeypatch.setattr("minero.prop.nocturno.reglas_aplicables", lambda conf, sym, spec=None: ["r1"])
    monkeypatch.setattr(biblioteca, "_firma_usos", lambda spec, ids, conf: "F1")
    monkeypatch.setattr(biblioteca, "agrupar", lambda c, conf, log=None: {})
    llamadas = []
    def puntuar(spec, conf, K, log):
        llamadas.append(1)
        return {"firmas": [], "firmas_con_error": ["r1"]}, ["r1"]
    monkeypatch.setattr(biblioteca, "puntuar", puntuar)
    conf = {"biblioteca": {"por_noche": 5}}
    for _ in range(5):
        biblioteca.puntuar_pendientes(c, conf, log=lambda m: None)
    firma, fallos = c.execute("SELECT firma_usos, fallos FROM biblioteca").fetchone()
    assert len(llamadas) == 3            # 2 intentos sin sellar y el tercero deja sellado
    assert firma == "F1" and fallos == 0


def test_actualizar_escribe_una_vez_con_varias_fuentes(monkeypatch, tmp_path):
    monkeypatch.setattr(act, "STORE_DIR", tmp_path)
    monkeypatch.setattr(act, "EXTRA_DIR", tmp_path / "extra")
    ts = pd.date_range("2025-06-30 09:30", periods=5, freq="min")
    base = pd.DataFrame({"ts": ts, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.0, "v": 1.0, "raw_c": 100.0,
                         "tday": 20250630, "mod": (ts.hour * 60 + ts.minute).astype("int16"), "seg": 0})
    base.to_parquet(tmp_path / "NQ_M1.parquet", index=False)
    (tmp_path / "NQ_meta.json").write_text("{}", encoding="utf-8")
    def fuente(minutos):
        t = pd.date_range("2025-06-30 09:35", periods=minutos, freq="min")
        return pd.DataFrame({"ts": t, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.0, "v": 1.0, "seg": 3})
    monkeypatch.setattr(act, "_desde_nqdata", lambda desde: fuente(3))
    monkeypatch.setattr(act, "_desde_yfinance", lambda sym, desde: fuente(6))
    escrituras = []
    original = pd.DataFrame.to_parquet
    monkeypatch.setattr(pd.DataFrame, "to_parquet", lambda self, p, **k: (escrituras.append(str(p)), original(self, p, **k))[1])
    r = act.actualizar("NQ", ["github_nqdata", "yfinance"], log=lambda m: None)
    assert r["nuevas_barras"] == 6
    assert sum(1 for p in escrituras if "NQ_M1.parquet" in p) == 1
    assert len(pd.read_parquet(tmp_path / "NQ_M1.parquet")) == 11


def test_extra_por_mes_y_lee_el_archivo_viejo(monkeypatch, tmp_path):
    monkeypatch.setattr(act, "EXTRA_DIR", tmp_path)
    viejo = pd.DataFrame({"ts": pd.to_datetime(["2026-11-30 10:00"]), "o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0, "v": 0.0, "seg": 3})
    viejo.to_parquet(tmp_path / "NQ_extra.parquet", index=False)
    antes = (tmp_path / "NQ_extra.parquet").read_bytes()
    nuevo = pd.DataFrame({"ts": pd.to_datetime(["2026-11-30 10:01", "2026-12-01 10:00"]), "o": 2.0, "h": 2.0, "l": 2.0,
                          "c": 2.0, "v": 0.0, "seg": 3})
    act._guardar_extra("NQ", nuevo)
    assert (tmp_path / "NQ_extra.parquet").read_bytes() == antes          # el viejo no se reescribe
    assert {p.name for p in tmp_path.glob("NQ_extra_*.parquet")} == {"NQ_extra_202611.parquet", "NQ_extra_202612.parquet"}
    assert len(act._extra("NQ")) == 3
