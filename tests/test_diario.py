"""B5: la serie diaria no ignora operaciones de medias sesiones."""
import numpy as np
import pandas as pd
from minero.metrics import diario, stats


def test_media_sesion_cuenta_en_caida():
    dias = np.array([20250101, 20250102, 20250104])            # 20250103: media sesión, no es sesión válida
    tr = pd.DataFrame({"tday": [20250101, 20250103, 20250104], "pnl": [100.0, -500.0, 100.0]})
    d = diario(tr, dias)
    assert d.sum() == tr["pnl"].sum()                         # antes: suma 200 contra neto -300
    st = stats(tr, dias)
    assert st["neto"] == -300 and st["dd"] == -500             # antes: dd 0


def test_no_agrega_dias_fuera_del_rango():
    dias = np.array([20250102, 20250103])
    tr = pd.DataFrame({"tday": [20241231, 20250102], "pnl": [5.0, 7.0]})
    assert list(diario(tr, dias).index) == [20250102, 20250103]
