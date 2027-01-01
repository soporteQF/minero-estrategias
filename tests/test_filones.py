"""Filones: reparto del tiempo, premio a lo distinto, familias nuevas, reglas libres y cuenta de fracasos."""
import random

import numpy as np
import pandas as pd
import pytest

from minero import filones as FL
from minero import generator as g
from minero.calendario import marca_por_barra
from minero.strategy import espejo


@pytest.fixture(autouse=True)
def filones_apagados():
    yield
    g.usar_filones(False)


def test_calendario_vencimiento_fed_y_fin_de_mes():
    d = np.array([20261214, 20261215, 20261216, 20261217, 20261218, 20261221, 20261229, 20261230, 20261231,
                  20270104, 20270105])
    assert marca_por_barra(d, "opex").tolist() == [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]
    assert marca_por_barra(d, "opex_trimestral")[4]
    assert marca_por_barra(d, "semana_opex")[:5].all() and not marca_por_barra(d, "semana_opex")[5]
    assert marca_por_barra(d, "fin_mes").tolist()[6:9] == [0, 1, 1]
    assert marca_por_barra(d, "inicio_mes").tolist()[9:] == [1, 1]
    f = np.array([20261208, 20261209, 20261210])
    assert marca_por_barra(f, "fed").tolist() == [0, 1, 0]
    assert marca_por_barra(f, "antes_fed").tolist() == [1, 0, 0]
    assert marca_por_barra(f, "despues_fed").tolist() == [0, 0, 1]
    # varias barras por sesión: todas llevan la marca de su sesión
    assert marca_por_barra(np.array([20261218, 20261218, 20261221]), "opex").tolist() == [1, 1, 0]


def test_espejo_de_reglas_libres_y_nq_es():
    c = {"gt": [{"i": "dif", "a": {"i": "pdh"}, "b": {"i": "ema", "n": 20}}, {"v": 1.0}]}
    assert espejo(c) == {"lt": [{"i": "dif", "a": {"i": "pdl"}, "b": {"i": "ema", "n": 20}}, {"v": -1.0}]}
    d = {"gt": [{"i": "div", "otro": "ES", "look": 20}, {"v": 0.5}]}
    assert espejo(d) == {"lt": [{"i": "div", "otro": "ES", "look": 20}, {"v": -0.5}]}
    assert espejo({"gt": [{"i": "rsi", "n": 5}, {"i": "rsi", "n": 14}]}) == {"lt": [{"i": "rsi", "n": 5}, {"i": "rsi", "n": 14}]}
    # el calendario no tiene lado
    assert espejo({"cal": {"tipo": "opex", "si": 1}}) == {"cal": {"tipo": "opex", "si": 1}}


def test_filon_de_cada_pieza():
    assert FL.filon_cond({"cal": {"tipo": "fed"}}) == "calendario"
    assert FL.filon_cond({"no": {"dia": [0]}}) == "calendario"
    assert FL.filon_cond({"gt": [{"i": "rel_ap", "otro": "ES"}, {"v": 0}]}) == "nq_es"
    assert FL.filon_cond({"gt": [{"i": "dif", "a": {"i": "vwap"}, "b": {"i": "pdc"}}, {"v": 0}]}) == "libre"
    assert FL.filon_cond({"gt": [{"i": "close"}, {"i": "vwap"}]}) == "precio"
    s = {"simbolo": "NQ", "tf": "H4", "dias": 3, "sesion": {"inicio": "09:30"}, "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "pdh"}]}]}}
    assert FL.filones_de(s) == {"precio", "varios_dias"}
    n = {"simbolo": "NQ", "tf": "M15", "sesion": {"inicio": "02:00"}, "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "pdh"}]}]}}
    assert "noche" in FL.filones_de(n) and "sesion:noche" in FL.piezas_de(n)


def test_cada_filon_genera_lo_suyo():
    g.usar_filones(True, "NQ")
    r = random.Random(1)
    for f in ("calendario", "nq_es", "libre", "noche", "varios_dias", "precio", "osc"):
        for _ in range(20):
            s = g.aleatoria(r, "NQ", ("M5", "M15", "M30"), f)
            assert f in FL.filones_de(s), (f, s)
            if f == "noche":
                assert all(g._apto_noche(c) for c in s["entrada_larga"]["y"])
            if f == "varios_dias":
                assert s["tf"] in ("H1", "H4", "D") and s["dias"] >= 2 and "gestion" not in s


def test_apagados_no_aparecen_piezas_nuevas():
    g.usar_filones(False)
    r = random.Random(2)
    for _ in range(300):
        s = g.aleatoria(r, "NQ")
        assert not (FL.filones_de(s) & {"calendario", "nq_es", "libre", "noche", "varios_dias"})


def test_bandido_favorece_el_filon_que_rinde_y_respeta_el_piso():
    est = {"indices": {"bandido": {"nq_es": {"R": 20.0, "E": 2.0}, "precio": {"R": 0.1, "E": 20.0}}, "piezas": {}, "corridas": []}}
    conf = {"busqueda": {"filones": {"piso": 0.0}}}
    islas = FL.elegir_islas(200, "NQ", 1, est, conf)
    assert islas.count("nq_es") > 150
    conf = {"busqueda": {"filones": {"piso": 1.0}}}
    islas = FL.elegir_islas(300, "NQ", 1, est, conf)
    assert len(set(islas)) >= 8          # todo al azar: aparecen casi todos
    assert FL.elegir_islas(4, "NQ", 5, est) == FL.elegir_islas(4, "NQ", 5, est)    # misma semilla, mismas islas
    assert "nq_es" not in FL.disponibles("BTC") and "regimen" not in FL.disponibles("NQ")


def test_registrar_cuenta_esfuerzo_premio_y_piezas(tmp_path, monkeypatch):
    monkeypatch.setattr(FL, "ARCHIVO", tmp_path / "filones.json")
    a = {"simbolo": "NQ", "tf": "M5", "entrada_larga": {"y": [{"cal": {"tipo": "opex", "si": 1}}]}}
    b = {"simbolo": "NQ", "tf": "M5", "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "pdh"}]}]}}
    vistos = {"a": (1, {}, a), "b": (1, {}, b), "b2": (1, {}, b)}
    rev = [dict(spec=a, etapa="nueva")] + [dict(spec=b, etapa="embudo")] * 30
    est = FL.registrar("NQ", vistos, rev)
    B = est["indices"]["bandido"]
    assert B["calendario"]["R"] == pytest.approx(1.0) and B["precio"]["E"] == pytest.approx(0.002)
    w = FL.pesos_piezas(est, "NQ")
    assert w["calendario:opex:1"] > 1.0 and w["precio:pdh"] == pytest.approx(FL.DEFAULT["piso_pieza"])
    # la siguiente búsqueda decae lo anterior
    est = FL.registrar("NQ", {}, [], est=est)
    assert est["indices"]["bandido"]["calendario"]["R"] == pytest.approx(0.85)
    assert FL.cargar()["indices"]["corridas"][-1]["evaluadas"] == 0


def test_premio_a_lo_distinto():
    rng = np.random.default_rng(3)
    T = rng.normal(0, 100, 1000)
    ref = dict(dias=np.arange(1000), equipo=T, activas=np.zeros((0, 1000)))
    igual, _ = FL.multiplicador_distinto(T + rng.normal(0, 10, 1000), ref)
    contra = -T + rng.normal(0, 50, 1000)
    opuesto, det = FL.multiplicador_distinto(contra, ref)
    suelto, _ = FL.multiplicador_distinto(rng.normal(0, 100, 1000), ref)
    assert igual < 0.8 < 1.0 < suelto < opuesto
    assert det["parecido"] < 0 and det["dias_malos"] > 0
    assert FL.multiplicador_distinto(T, ref, peso=0)[0] == 1.0


def test_motor_de_varios_dias_sostiene_y_cierra_a_tiempo():
    from minero.strategy import backtest
    s = {"simbolo": "NQ", "tf": "D", "dias": 3, "lados": "largo",
         "sesion": {"inicio": "09:30", "ultima_entrada": "16:59", "cierre": "15:58"},
         "entrada_larga": {"y": [{"gt": [{"i": "close"}, {"i": "ema", "n": 20}]}]},
         "orden": {"tipo": "mercado"}, "stop": {"atr": 50.0}, "max_ops_dia": 1}
    t = backtest(s, hasta=20191231)
    assert len(t) > 50
    dur = (pd.to_datetime(t["salida"]) - pd.to_datetime(t["entrada"])).dt.total_seconds() / 86400
    assert dur.max() > 1.5 and dur.max() < 6          # cruza sesiones, y como mucho 3 sesiones (con fin de semana)
    assert (t["razon"] == 5).mean() > 0.9             # sin stop alcanzable: casi todas salen por tiempo
    # la misma idea intradía (sin "dias") nunca cruza la noche
    s2 = dict(s); s2.pop("dias"); s2["tf"] = "H1"; s2["sesion"] = {"inicio": "09:30", "ultima_entrada": "15:00", "cierre": "15:58"}
    t2 = backtest(s2, hasta=20191231)
    assert (pd.to_datetime(t2["salida"]) - pd.to_datetime(t2["entrada"])).dt.total_seconds().max() < 86400 / 2


def test_varios_dias_solo_en_firmas_que_dejan_mantener_de_noche():
    from minero.prop.nocturno import reglas_aplicables, permite_noche
    from minero.prop import reglas as R
    todas = reglas_aplicables({}, "NQ")
    noche = reglas_aplicables({}, "NQ", {"dias": 3})
    assert noche and set(noche) < set(todas)
    assert all(permite_noche(R.cargar(i)) for i in noche)
    assert reglas_aplicables({}, "NQ", {"tf": "M5"}) == todas
