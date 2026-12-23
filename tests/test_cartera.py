"""C19: una cartera con mercados distintos usa la comisión y el valor del punto de cada uno."""
import numpy as np
import pandas as pd
from minero.prop.simulador import Historial


def test_historial_por_operacion():
    tr = pd.DataFrame({"entrada": pd.to_datetime(["2025-01-02 10:00", "2025-01-02 11:00"]), "tday": [20250102, 20250102],
                       "dir": [1, 1], "px_ent": [100.0, 100.0], "px_sal": [101.0, 101.0], "pnl": [18.5, 92.0],
                       "mae": [-0.01, -0.01], "mfe": [0.02, 0.02], "comm": [1.5, 8.0], "pv_ref": [2000.0, 10000.0]})
    h = Historial(tr, np.array([20250102]))
    assert np.allclose(h.mae, [-0.01 * 2000 - 1.5, -0.01 * 10000 - 8.0])
    assert np.allclose(h.mfe, [max(0.02 * 2000 - 1.5, 18.5), max(0.02 * 10000 - 8.0, 92.0)])


def test_historial_de_un_mercado_igual_que_antes():
    tr = pd.DataFrame({"entrada": pd.to_datetime(["2025-01-02 10:00"]), "tday": [20250102], "dir": [1], "px_ent": [100.0],
                       "px_sal": [101.0], "pnl": [18.5], "mae": [-0.01], "mfe": [0.02]})
    h = Historial(tr, np.array([20250102]), comm=1.5)
    assert abs(h.pv_ref - 2000.0) < 1e-6
