"""Una cartera con operaciones abiertas a la vez: el simulador de cuentas ve el flotante de todas juntas."""
import numpy as np
import pandas as pd

from minero.prop.simultaneas import juntar, grupos
from minero.prop.simulador import Historial


def _velas(precios, t0="2025-01-02 10:00"):
    ts = pd.date_range(t0, periods=len(precios), freq="min")
    p = np.asarray(precios, float)
    return pd.DataFrame({"ts": ts, "h": p + 1, "l": p - 1})


def _op(ent, sal, d, px, pnl, mae, mfe, sym="NQ"):
    return dict(entrada=pd.Timestamp(ent), salida=pd.Timestamp(sal), tday=20250102, dir=d, px_ent=px, px_sal=px,
                pnl=pnl, mae=mae, mfe=mfe, comm=0.0, pv_ref=1000.0, sym=sym)


def test_sin_pisarse_queda_igual():
    v = _velas([100] * 30)
    tr = pd.DataFrame([_op("2025-01-02 10:00", "2025-01-02 10:05", 1, 100, 5.0, -0.01, 0.02),
                       _op("2025-01-02 10:10", "2025-01-02 10:15", 1, 100, -3.0, -0.005, 0.0)])
    j = juntar(tr, {"NQ": v})
    assert len(j) == 2
    assert np.allclose(j["mae_usd"], [-10.0, -5.0]) and np.allclose(j["pnl"], [5.0, -3.0])


def test_dos_largas_a_la_vez_suman_su_caida():
    # precio baja de 100 a 90 entre 10:03 y 10:05 y vuelve: dos largas abiertas en ese momento pierden juntas
    p = [100, 100, 100, 95, 90, 95, 100, 100, 100, 100]
    v = _velas(p)
    tr = pd.DataFrame([_op("2025-01-02 10:00", "2025-01-02 10:08", 1, 100, 0.0, -0.11, 0.01),
                       _op("2025-01-02 10:01", "2025-01-02 10:09", 1, 100, 0.0, -0.11, 0.01)])
    j = juntar(tr, {"NQ": v})
    assert len(j) == 1 and j["n"].iat[0] == 2
    # cada una: (89 - 100) / 100 * 1000 = -110; juntas -220
    assert np.isclose(j["mae_usd"].iat[0], -220.0)
    h_viejo = Historial(tr.drop(columns="sym"), np.array([20250102]))
    h_nuevo = Historial(j, np.array([20250102]))
    assert h_nuevo.mae.min() < h_viejo.mae.min()        # antes cada una veía solo su propia caída


def test_larga_y_corta_se_compensan():
    p = [100, 100, 100, 95, 90, 95, 100, 100, 100, 100]
    v = _velas(p)
    tr = pd.DataFrame([_op("2025-01-02 10:00", "2025-01-02 10:08", 1, 100, 0.0, -0.11, 0.01),
                       _op("2025-01-02 10:01", "2025-01-02 10:09", -1, 100, 0.0, -0.11, 0.11)])
    j = juntar(tr, {"NQ": v})
    # la corta gana lo que la larga pierde (salvo el ancho de la vela): mucho menos que la suma de las dos caídas
    assert j["mae_usd"].iat[0] > -60.0


def test_lo_cerrado_cuenta_despues_de_salir():
    p = [100, 100, 100, 100, 90, 90, 90, 90, 90, 90]
    v = _velas(p)
    tr = pd.DataFrame([_op("2025-01-02 10:00", "2025-01-02 10:02", 1, 100, -50.0, -0.01, 0.01),
                       _op("2025-01-02 10:01", "2025-01-02 10:06", 1, 100, -110.0, -0.11, 0.01)])
    j = juntar(tr, {"NQ": v})
    assert np.isclose(j["pnl"].iat[0], -160.0)
    assert j["mae_usd"].iat[0] <= -160.0


def test_grupos():
    tr = pd.DataFrame([_op("2025-01-02 10:00", "2025-01-02 10:05", 1, 100, 0, 0, 0),
                       _op("2025-01-02 10:04", "2025-01-02 10:20", 1, 100, 0, 0, 0),
                       _op("2025-01-02 10:15", "2025-01-02 10:16", 1, 100, 0, 0, 0),
                       _op("2025-01-02 10:30", "2025-01-02 10:40", 1, 100, 0, 0, 0)])
    assert list(grupos(tr)) == [0, 0, 0, 1]
