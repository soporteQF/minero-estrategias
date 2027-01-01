"""C5 y C6: horas en UTC; dos búsquedas del mismo día y modo no se repiten."""
import time
from minero import registro as reg


def test_ahora_en_utc():
    assert reg.ahora()[:13] == time.strftime("%Y-%m-%d %H", time.gmtime())


def test_segunda_busqueda_del_dia_cambia_mercado_y_semilla(tmp_path, monkeypatch):
    import minero.trabajador as t
    monkeypatch.setattr(t, "RESULTS_DIR", tmp_path)
    vistos = []
    def correr(perfil, islas, pob, gen, semilla, procesos, max_examen, sym, inicial, tfs, pruebas_previas, **kw):
        vistos.append((sym, semilla))
        d = tmp_path / f"busqueda_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}{len(vistos)}_s{semilla}"
        d.mkdir()
        return dict(evaluadas=0, examinadas=0, aprobadas=0, pbo=None), [], d
    monkeypatch.setattr("minero.pipeline.correr", correr)
    monkeypatch.setattr("minero.aprendizaje.aplicar", lambda log, c: None)
    conf = t.cfg(); conf["busqueda"]["simbolos"] = ["NQ", "ES"]
    c = reg.conectar(tmp_path / "r.db")
    for _ in range(2):
        t.paso_busqueda(c, conf, lambda m: None, False, "nocturno")
    assert vistos[0][0] != vistos[1][0] and vistos[0][1] != vistos[1][1]
    assert vistos[0][1] % 10 == 0 and vistos[1][1] % 10 == 0
