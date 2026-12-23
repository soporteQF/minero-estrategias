"""B6: el papel ya guardado no se reescribe cada noche."""
from minero import registro as reg


def test_papel_solo_agrega_sesiones_nuevas(tmp_path):
    c = reg.conectar(tmp_path / "r.db")
    assert reg.guardar_papel(c, 1, [(20260101, 10.0, 1), (20260102, -5.0, 1)]) == 2
    # la noche siguiente el motor (o un roll) daría otros números para los días pasados
    assert reg.guardar_papel(c, 1, [(20260101, 99.0, 1), (20260102, 99.0, 1), (20260105, 3.0, 1)]) == 1
    filas = [(r["tday"], r["pnl"]) for r in reg.papel(c, 1)]
    assert filas == [(20260101, 10.0), (20260102, -5.0), (20260105, 3.0)]
    assert c.execute("SELECT COUNT(*) FROM papel WHERE motor IS NOT NULL").fetchone()[0] == 3
