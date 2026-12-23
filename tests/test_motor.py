"""B8: llenados optimistas del motor (stop del día con hueco; límite y objetivo en el mismo minuto)."""
import numpy as np
from minero.engine import correr


def _correr(O, H, L, C, sig, etype=0, lvl=None, sd=np.nan, td=np.nan, day_stop=0.0):
    n = len(C)
    mod = np.array([570 + i for i in range(n)], np.int64)
    tday = np.full(n, 20250102, np.int64)
    s = np.zeros(n, np.int8); s[:len(sig)] = sig
    lv = np.full(n, np.nan) if lvl is None else np.asarray(lvl, float)
    return correr(np.asarray(O, float), np.asarray(H, float), np.asarray(L, float), np.asarray(C, float), mod, tday,
                  s, lv, etype, 5, np.zeros(n, np.int8), np.full(n, sd), np.full(n, td), np.full(n, np.nan),
                  np.full(n, np.nan), 0, (570 - 1080) % 1440, (700 - 1080) % 1440, (958 - 1080) % 1440, 1,
                  0.0, 0.25, 100.0, 0.0, day_stop, 0.0, np.ones(n))


def test_stop_del_dia_con_hueco_se_llena_a_la_apertura():
    # compra a 100; stop del día de 5 USD con pv 100 => nivel 95. El minuto 2 abre en 90.
    O = [100, 100, 90, 90]; H = [100, 100, 91, 91]; L = [100, 99, 89, 89]; C = [100, 100, 90, 90]
    e_i, x_i, dr, e_px, x_px, pnl, why, *_ = _correr(O, H, L, C, [1], sd=50.0, day_stop=5.0)
    assert why[0] == 6 and x_px[0] == 90.0          # antes: 95


def test_limite_y_objetivo_en_el_mismo_minuto_no_cuenta_ganancia():
    # señal en 0; límite de compra en 99; minuto 1 baja a 98.5 (llena) y sube a 103 (objetivo 102)
    O = [100, 100, 100, 100]; H = [100, 103, 102.5, 100.5]; L = [100, 98.5, 99.5, 99.5]; C = [100, 100, 100, 100]
    lvl = [99, np.nan, np.nan, np.nan]
    e_i, x_i, dr, e_px, x_px, pnl, why, *_ = _correr(O, H, L, C, [1], etype=2, lvl=lvl, sd=5.0, td=3.0)
    assert e_i[0] == 1 and why[0] == 2
    assert x_i[0] == 2                              # antes salía en el mismo minuto del llenado (1)


def test_razones_tiempo_y_giro():
    n = 12
    O = [100.0] * n; H = [100.5] * n; L = [99.5] * n; C = [100.0] * n
    mod = np.array([570 + i for i in range(n)], np.int64); tday = np.full(n, 20250102, np.int64)
    base = dict(lvl=np.full(n, np.nan), xsig=np.zeros(n, np.int8), sd=np.full(n, 50.0), td=np.full(n, np.nan),
                ta=np.full(n, np.nan), tdist=np.full(n, np.nan))
    def correr_con(sig, maxbars):
        return correr(np.array(O), np.array(H), np.array(L), np.array(C), mod, tday, sig, base["lvl"], 0, 5, base["xsig"],
                      base["sd"], base["td"], base["ta"], base["tdist"], maxbars, (570 - 1080) % 1440, (700 - 1080) % 1440,
                      (958 - 1080) % 1440, 3, 0.0, 0.25, 100.0, 0.0, 0.0, 0.0, np.ones(n))
    sig = np.zeros(n, np.int8); sig[0] = 1
    why = correr_con(sig, 3)[6]
    assert why[0] == 4                                   # tiempo (antes 3)
    sig = np.zeros(n, np.int8); sig[0] = 1; sig[3] = -1
    why = correr_con(sig, 0)[6]
    assert why[0] == 9                                   # giro (antes 3)
