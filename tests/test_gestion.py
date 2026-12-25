"""Motor con gestión: sin usarla todo queda igual; con ella, costos por parte y siempre el peor orden del minuto."""
import json
from pathlib import Path
import numpy as np
import pytest
from minero import gestion, profiles
from minero.engine import correr_gestion
from minero.metrics import rachas, racha_mala_rapida
from minero.rapido import operaciones
from minero.strategy import backtest

RAIZ = Path(__file__).resolve().parent.parent
PERFIL = profiles.cargar("dinero_real")
PV, COMM = 1000.0, 1.0            # precio 100: 1 punto = 10 USD por unidad


def _uno(O, H, L, C, g=None, sd=4.0, td=np.nan, etype=0, sig0=1, dias=None, **k):
    n = len(C)
    mod = np.array([570 + i for i in range(n)], np.int64) if dias is None else np.array(k.pop("mod"), np.int64)
    tday = np.full(n, 20250102, np.int64) if dias is None else np.array(dias, np.int64)
    s = np.zeros(n, np.int8); s[0] = sig0
    for i in k.pop("sig", []):
        s[i] = 1
    a = gestion.argumentos({"stop": {"pts": 1}, "gestion": g or {}}, 1)
    nan = np.full(n, np.nan)
    r = correr_gestion(np.asarray(O, float), np.asarray(H, float), np.asarray(L, float), np.asarray(C, float), mod, tday, s, nan,
                       etype, 1, np.zeros(n, np.int8), np.full(n, float(sd)), np.full(n, float(td)), nan, nan, 0,
                       (570 - 1080) % 1440, (900 - 1080) % 1440, (958 - 1080) % 1440, 9, 0.0, 0.25, PV, COMM, 0.0, 0.0, np.ones(n),
                       np.ones(n, bool), a["par_r"], a["par_f"], a["pro_r"], a["pro_a"], a["ac_min"], a["ac_r"], a["s_modo"], a["s_f"],
                       a["s_q"], a["s_q0"], a["s_stop"], a["pau_n"], a["pau_ses"], a["pau_tam"])
    return dict(pnl=r[5], why=r[6], x=r[1], mae=r[7])


def test_sin_gestion_da_lo_mismo_operacion_por_operacion():
    for p in sorted((RAIZ / "strategies").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        a = backtest(s, perfil=PERFIL)
        o = operaciones(s, PERFIL)
        assert np.array_equal(a["pnl"].values, o["pnl"]) and np.array_equal(a["tday"].values, o["tday"])      # compacto = completo
        b = backtest(dict(s, gestion={"pausa": {"n": 10 ** 6, "ses": 0}}), perfil=PERFIL)                     # motor de gestión en neutro
        assert len(a) == len(b)
        if len(a):
            assert np.allclose(a["pnl"], b["pnl"], atol=1e-6) and (a["razon"].values == b["razon"].values).all()


def test_compacto_igual_con_gestion():
    s = json.loads((RAIZ / "strategies" / "zona_de_ruido_A.json").read_text(encoding="utf-8"))
    for g in ({"parcial": [{"r": 1, "frac": 0.5}], "proteger": {"r": 1, "a": 0}}, {"pausa": {"n": 2, "ses": 2}},
              {"sumar": {"modo": "contra", "en": [0.5], "pesos": [1]}}):
        e = dict(s, gestion=g)
        assert np.allclose(backtest(e, perfil=PERFIL)["pnl"].values, operaciones(e, PERFIL)["pnl"])


def test_parcial_y_objetivo_con_comision_por_parte():
    # compra a 100, stop 96; parcial de la mitad en 104 y objetivo en 108
    r = _uno([100, 100, 103, 106], [100, 101, 105, 109], [100, 99, 103, 105], [100, 100, 104, 108],
             {"parcial": [{"r": 1, "frac": 0.5}]}, td=8)
    assert r["pnl"][0] == pytest.approx(0.5 * (40 - COMM) + 0.5 * (80 - COMM))


def test_stop_y_parcial_en_el_mismo_minuto_gana_el_stop():
    r = _uno([100, 100, 100], [100, 101, 105], [100, 99, 95], [100, 100, 100], {"parcial": [{"r": 1, "frac": 0.5}]})
    assert r["pnl"][0] == pytest.approx(-40 - COMM) and r["why"][0] == 1


def test_parcial_mas_lejos_que_el_objetivo_no_existe():
    r = _uno([100, 100, 101], [100, 101, 110], [100, 99.5, 101], [100, 101, 110], {"parcial": [{"r": 2, "frac": 0.5}]}, td=4)
    assert r["pnl"][0] == pytest.approx(40 - COMM)


def test_proteger_en_el_mismo_minuto_cuenta_como_tocado():
    r = _uno([100, 100, 102, 104], [100, 101, 104.5, 110], [100, 99, 99.5, 104], [100, 100, 104, 110], {"proteger": {"r": 1, "a": 0}})
    assert r["pnl"][0] == pytest.approx(-COMM) and r["why"][0] == 10


def test_sumar_en_contra_pierde_lo_mismo_que_una_entrada():
    for q in ({"en": [0.4, 0.6], "pesos": [1, 1]}, {"en": [0.5], "pesos": [0.5]}):
        r = _uno([100, 100, 100, 98], [100, 100, 100, 98], [100, 100, 97, 95], [100, 100, 97, 95], {"sumar": {"modo": "contra", **q}})
        assert -41.8 <= r["pnl"][0] + (sum(q["pesos"]) * COMM) <= -39           # 4 puntos de riesgo total, más comisiones


def test_suma_en_contra_y_objetivo_en_el_mismo_minuto_no_infla_la_ganancia():
    g = {"sumar": {"modo": "contra", "en": [0.5], "pesos": [1]}}
    r = _uno([100, 100, 100], [100, 100, 109], [100, 100, 97], [100, 100, 108], g, td=8)
    assert r["pnl"][0] == pytest.approx(gestion.peso_inicial(g) * (80 - COMM))


def test_sumar_a_favor_no_pasa_de_la_perdida_inicial():
    r = _uno([100, 100, 102, 104, 101], [100, 101, 104, 104, 101], [100, 100, 102, 101, 95], [100, 101, 104, 101, 95],
             {"sumar": {"modo": "favor", "en": [1.0], "pesos": [1], "stop": "riesgo"}})
    assert r["pnl"][0] > -42.5 and r["why"][0] == 10


def test_nunca_sumar_sin_stop_ni_mover_el_stop_en_contra():
    q = {"modo": "contra", "en": [0.5], "pesos": [1]}
    with pytest.raises(ValueError):
        gestion.revisar({"gestion": {"sumar": q}})
    with pytest.raises(ValueError):
        gestion.revisar({"stop": {"pts": 1}, "gestion": {"sumar": {**q, "en": [1.2]}}})
    with pytest.raises(ValueError):
        gestion.revisar({"stop": {"pts": 1}, "gestion": {"sumar": {**q, "pesos": [2]}}})
    with pytest.raises(ValueError):
        gestion.revisar({"stop": {"pts": 1}, "gestion": {"sumar": {**q, "modo": "favor", "stop": "fijo"}}})


def test_pausa_por_sesiones():
    # tres sesiones de 3 velas; cada una pierde. Con pausa tras 1 pérdida y 1 sesión, la segunda se salta.
    pre = [100, 100, 95]
    d = [20250102] * 3 + [20250103] * 3 + [20250106] * 3
    k = dict(dias=d, mod=[570, 571, 572] * 3, sig=[3, 6])
    O = [100, 100, 100] * 3; H = O; L = pre * 3; C = pre * 3
    assert len(_uno(O, H, L, C, None, **dict(k))["pnl"]) == 3
    assert len(_uno(O, H, L, C, {"pausa": {"n": 1, "ses": 1}}, **dict(k))["pnl"]) == 2
    m = _uno(O, H, L, C, {"pausa": {"n": 1, "tam": 0.5}}, **dict(k))["pnl"]
    assert m[1] == pytest.approx(m[0] / 2)


def test_lote_real():
    assert gestion.lote({}) == dict(micros=1, micros_max=1, unidades=1.0)
    assert gestion.lote({"gestion": {"parcial": [{"r": 1, "frac": 0.5}]}})["micros"] == 2
    assert gestion.lote({"gestion": {"sumar": {"modo": "contra", "en": [0.4, 0.6], "pesos": [1, 1]}}}) == dict(micros=1, micros_max=3, unidades=2.0)
    assert gestion.lote({"gestion": {"parcial": [{"r": 1, "frac": 0.3333}]}})["micros"] == 3


def test_rachas():
    g = np.array([-100.0] * 65 + [200.0] * 35)
    r = rachas(g, 200)
    assert r["tipica"] < r["mala"] and r["usd_mala"] == -100 * r["mala"] or abs(r["usd_mala"] + 100 * r["mala"]) <= 100
    assert abs(racha_mala_rapida(g, 200) - r["mala"]) <= 2
    assert rachas([1.0] * 5, 200) is None


def test_version_paralela_no_cuenta_como_otra():
    from minero.gestion import paralelas
    a = {"nombre": "a", "tf": "M5", "stop": {"pts": 10}}
    b = dict(a, nombre="b", descripcion="x", gestion={"parcial": [{"r": 1.5, "frac": 0.5}]})
    otra = dict(b, nombre="c", stop={"pts": 20})
    assert paralelas([a, b, otra]) == {"b": "a"}
    assert paralelas([b]) == {} and paralelas([a]) == {}
