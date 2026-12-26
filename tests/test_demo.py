"""Camino corto: años nuevos con confianza alta + demo que cuadra -> etapa 3. Las demás siguen como antes."""
import json

import pandas as pd
import pytest

from minero import demo

ESP = dict(mu=20.0, sd=200.0, mu_fuera=20.0, sd_fuera=200.0, n_fuera=1000, ops_ses=0.5)     # 40 USD por operación
SPEC = {"nombre": "x", "simbolo": "NQ", "tf": "M5"}
DIAS = [20270104, 20270105, 20270106, 20270107, 20270108, 20270111, 20270112, 20270113, 20270114, 20270115]


def eng(n=6):
    return pd.DataFrame([dict(tday=d, dir=1 if i % 2 else -1, entrada=pd.Timestamp(f"{d} 10:00"), salida=pd.Timestamp(f"{d} 11:00"),
                              px_ent=28000.0, px_sal=28050.0) for i, d in enumerate(DIAS[:n])])


def ops(n=6, peor=0.5, minutos=1):
    f = []
    for i, d in enumerate(DIAS[:n]):
        largo = bool(i % 2)
        s = 1 if largo else -1
        f.append(demo.fila("x", str(d), "largo" if largo else "corto", f"10:{minutos:02d}", 28000 + s * peor, "11:00", 28050 - s * peor))
    return pd.DataFrame(f, columns=demo.COLS)


def evaluar(o, e, dias=DIAS, seg=None):
    seg = {"desde": "2027-01-04", "hasta": "2027-01-15"} if seg is None else seg
    return demo.evaluar("x", SPEC, {}, ESP, ops=o, seg=seg, eng=e, dias=dias)


def test_cumple():
    r = evaluar(ops(), eng())
    assert r["estado"] == "cumple" and r["ops"] == 6 and r["sesiones"] == 10
    assert r["sobrecosto"] == 2.0            # medio punto peor al entrar y al salir, 2 USD por punto
    assert r["sobrecosto_max"] == 20.0


def test_faltan_operaciones_o_sesiones():
    assert evaluar(ops(4), eng(4))["estado"] == "en_curso"
    assert evaluar(ops(), eng(), dias=DIAS[:8])["estado"] == "en_curso"


def test_no_cuadra():
    assert "costó" in evaluar(ops(peor=8), eng())["fallos"][0]                      # 32 USD por operación
    r = evaluar(ops(5), eng(9))
    assert r["estado"] == "no_cuadra" and "5 de las 9" in r["fallos"][0]
    assert evaluar(ops(minutos=40), eng())["ops"] == 0                               # 40 minutos tarde no es la misma


def test_sin_empezar():
    assert evaluar(ops(0), eng(0), seg={})["estado"] == "por_empezar"


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ESTADO_DIR", tmp_path)
    (tmp_path / "validacion_limpia").mkdir()
    def poner(**k):
        (tmp_path / "validacion_limpia" / "x.json").write_text(json.dumps(k), encoding="utf-8")
    return poner


def sq(**k):
    return dict(dict(etapa=2, decision=None, alerta=False, ops_por_sesion=0.5, sesiones_para_etapa3=60), **k)


def test_solo_las_que_pasan_con_confianza_alta(carpeta):
    for v in (dict(veredicto="duda", confianza="medio"), dict(veredicto="pasa", confianza="medio")):
        carpeta(**v)
        assert "demo" not in demo.aplicar(sq(), "x", SPEC, {}, ESP, None)
    carpeta(veredicto="pasa", confianza="alto")
    r = demo.aplicar(sq(), "x", SPEC, {}, ESP, None)
    assert r["ruta"] == "corta" and r["etapa"] == 2 and r["sesiones_para_etapa3"] == 10 and r["sesiones_camino_largo"] == 60


def test_no_toca_retirada_alerta_ni_lo_ya_confirmado(carpeta):
    carpeta(veredicto="pasa", confianza="alto")
    for x in (sq(etapa=0, decision="retirar"), sq(etapa=3, decision="confirmar"), sq(etapa=4, decision="confirmar")):
        assert demo.aplicar(dict(x), "x", SPEC, {}, ESP, None) == x
    assert demo.aplicar(sq(alerta=True), "x", SPEC, {}, ESP, None)["demo"]["estado"] == "en_alerta"
    assert demo.aplicar(sq(), "x", SPEC, {}, ESP, None, en_alerta=True)["etapa"] == 2


def test_cumplir_sube_a_etapa_3(carpeta, monkeypatch):
    carpeta(veredicto="pasa", confianza="alto")
    monkeypatch.setattr(demo, "evaluar", lambda *a, **k: evaluar_real(ops(), eng()))
    r = demo.aplicar(sq(), "x", SPEC, {}, ESP, None)
    assert r["etapa"] == 3 and r["decision"] == "confirmar" and "Etapa 3" in demo.texto(r)


def evaluar_real(o, e, _f=demo.evaluar):
    return _f("x", SPEC, {}, ESP, ops=o, seg={"desde": "2027-01-04", "hasta": "2027-01-15"}, eng=e, dias=DIAS)


def test_guardar_sin_repetir_y_sin_cuenta(carpeta, tmp_path):
    nt = tmp_path / "nt.csv"
    nt.write_text("Trade number,Instrument,Account,Strategy,Market pos.,Qty,Entry price,Exit price,Entry time,Exit time\n"
                  '1,MNQ 03-27,SECRETA1,,Long,1,"28,250.25","28,310.50",1/4/2027 10:35:02 AM,1/4/2027 11:20:00 AM\n', encoding="utf-8")
    f = demo.leer_archivo(nt, "x")
    assert demo.guardar(f) == 1 and demo.guardar(f) == 0
    t = (tmp_path / "demo" / "operaciones.csv").read_text(encoding="utf-8")
    assert "SECRETA1" not in t and "28250.25" in t and "2027-01-04" in t and "largo" in t
    assert demo.operaciones("x").precio_salida[0] == 28310.5


def test_precios_y_nombres():
    assert [demo._precio(x) for x in ("28.250,25", "28,250.25", "28250,25", "28250.25", "28,250")] == [28250.25] * 4 + [28250.0]
    assert demo.resolver("vwap dual m5", ["VWAP_Dual_M5", "VWAP_Dual_M15"]) == "VWAP_Dual_M5"
    with pytest.raises(ValueError):
        demo.resolver("vwap dual", ["VWAP_Dual_M5", "VWAP_Dual_M15"])
