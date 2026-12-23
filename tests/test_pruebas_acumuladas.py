"""B7: el Sharpe deflactado cuenta las pruebas de todas las búsquedas, no solo las de la corrida."""
import json
from minero import registro as reg
from minero.metrics import sharpe_deflactado


def test_acumula_y_se_siembra_con_las_busquedas_viejas(tmp_path, monkeypatch):
    res = tmp_path / "resultados"
    for i, n in enumerate((300, 500)):
        d = res / f"busqueda_2026122{i}_s1"; d.mkdir(parents=True)
        (d / "resumen.json").write_text(json.dumps({"evaluadas": n, "examinadas": 5}), encoding="utf-8")
    monkeypatch.setattr("minero.config.RESULTS_DIR", res)
    c = reg.conectar(tmp_path / "r.db")
    assert reg.pruebas_acumuladas(c) == 800 and reg.consultas_ciego(c) == 10
    reg.sumar_pruebas(c, 450, 15)
    assert reg.pruebas_acumuladas(c) == 1250 and reg.consultas_ciego(c) == 25


def test_mas_pruebas_bajan_el_sharpe_deflactado():
    assert sharpe_deflactado(1.6, 1750, 30000) < sharpe_deflactado(1.6, 1750, 500) < sharpe_deflactado(1.6, 1750, 1)
