"""Ajuste general: sirve para cualquier estrategia, no mira 2024+ para elegir y el listón sube con las pruebas."""
import json
from pathlib import Path
import numpy as np
from minero import ajustar as A, profiles, gestion
from minero.rapido import operaciones
from minero.variables import VARIABLES, Variable, construir, de_la_estrategia, describir, variable

RAIZ = Path(__file__).resolve().parent.parent
PERFIL = profiles.cargar("dinero_real")
S = json.loads((RAIZ / "strategies" / "VWAP_Dual_M15.json").read_text(encoding="utf-8"))
ZONA = json.loads((RAIZ / "strategies" / "zona_de_ruido_A.json").read_text(encoding="utf-8"))


def test_toda_variable_se_puede_aplicar_y_describir():
    for base in (S, ZONA):
        V = de_la_estrategia(base)
        for k, v in V.items():
            for x in (v.valores()[0], v.valores()[-1]):
                try:
                    s = construir(base, {k: x}, V)
                except ValueError:
                    continue                      # horario sin sentido para esta estrategia
                gestion.revisar(s)
                assert describir({k: x}, V)[0]
                assert "_larga_original" not in s
        assert construir(base, {}, V) == base     # sin cambios, la misma


def test_agregar_una_variable_es_solo_declararla():
    variable("prueba_x", "gestion", {"r": [1, 2, 3]}, lambda s, r: s.update(objetivo={"r": r}), lambda r: f"prueba {r}")
    try:
        V = de_la_estrategia(ZONA)
        assert construir(ZONA, {"prueba_x": {"r": 2}}, V)["objetivo"] == {"r": 2}
        assert V["prueba_x"].vecinas({"r": 2}) == [{"r": 1}, {"r": 3}]
    finally:
        VARIABLES.pop("prueba_x")


def test_filtro_no_direccional_no_se_voltea_en_el_corto():
    s = construir(ZONA, {"f_dia": {"d": "0"}}, de_la_estrategia(ZONA))
    assert s["entrada_corta"]["y"][-1] == {"no": {"dia": [0]}}
    assert s["entrada_corta"]["y"][0]["lt"][1]["i"] == "noise_dn"


def test_ajuste_completo_y_la_eleccion_no_mira_2024():
    r = A.ajustar(ZONA, PERFIL, semilla=3, presupuesto={"gestion": 60, "filtro": 30, "propio": 20}, examen=False)
    assert r["estado"] == "listo" and r["original"]["2024+"] is not None
    M = A.Medidor(ZONA, PERFIL)
    assert M.dias.max() <= A.OOS[1] and M.medir({})["t"].max() <= A.OOS[1]       # quien elige no tiene los datos
    d = r["decision"]
    assert r["veredicto"] in ("original", "suerte", "mejora")
    assert (r["veredicto"] == "original") == (r["elegida"] is None)
    assert d["pruebas"] >= 100
    assert {x["forma"] for x in r["sensibilidad"]} <= {"meseta", "irregular", "pico", "fragil"}


def test_el_liston_sube_con_las_pruebas():
    ts = np.random.default_rng(1).normal(size=500)
    assert A.liston(ts, 100) < A.liston(ts, 2000) < A.liston(ts, 50000)
    assert A.liston(ts * 5, 2000) <= A.liston(ts, 2000) * 1.1       # variantes muy malas no lo inflan


def test_con_ruido_puro_casi_nunca_pasa():
    rng = np.random.default_rng(2); pasan = 0
    for _ in range(40):
        d0 = rng.normal(size=1500); D = rng.normal(size=(300, 1500))
        t = A.t_mejora(D, d0)
        pasan += t.max() > A.liston(t, 300)
    assert pasan <= 28          # el listón es el máximo ESPERADO por azar: alrededor de la mitad de las veces


def test_podar_quita_lo_que_no_hace_nada():
    M = A.Medidor(ZONA, PERFIL)
    r = M.medir({"objetivo": {"r": 0.5}, "parcial": {"r": 2.0, "frac": 0.5}})
    q = A.podar(M, r)                         # el parcial a 2R nunca llega con objetivo en 0.5R
    assert "parcial" not in q["g"] and A.puntaje_is(M, q, 100) >= A.puntaje_is(M, r, 100)


def test_lo_aprendido_solo_ordena():
    res = [dict(estado="listo", familia="indices/larga/noise_up", solos=[["parcial", {}, 0.1], ["acercar", {}, -2.0]]) for _ in range(6)]
    ap = A.aprender(res)
    w = A.pesos_de(ap, ZONA)
    assert w["parcial"] > 1 > w["acercar"] >= A.EXPLORAR          # nada queda en cero
    assert A.familia(ZONA) == "indices/larga/noise_up"


def test_paso_apagado_no_hace_nada_y_encendido_no_toca_lo_que_corre(tmp_path, monkeypatch):
    from minero import registro as reg
    c = reg.conectar(tmp_path / "r.db")
    assert A.paso_ajustar(c, {"ajustar": {"activo": False}}) is None
    reg.alta(c, ZONA, "prueba", "dinero_real", 20250101)
    monkeypatch.setattr(A, "CARPETA", tmp_path / "aj")
    monkeypatch.setattr(A, "PRESUPUESTO", {"gestion": 20, "filtro": 10, "propio": 5})
    antes = [tuple(x) for x in c.execute("SELECT nombre, spec, estado, alta_tday FROM estrategias")]
    r = A.paso_ajustar(c, {"ajustar": {"activo": True}, "perfil": "dinero_real", "busqueda": {"procesos": 1}}, log=lambda m: None)
    assert r["hechas"] == 1 and r["quedan"] == 0
    assert antes == [tuple(x) for x in c.execute("SELECT nombre, spec, estado, alta_tday FROM estrategias")]
    assert reg.pruebas_acumuladas(c) > 0                           # los intentos cuentan
    assert A.paso_ajustar(c, {"ajustar": {"activo": True}, "perfil": "dinero_real", "busqueda": {"procesos": 1}}, log=lambda m: None)["hechas"] == 0


def test_generador_con_gestion_produce_estrategias_validas():
    import random
    from minero import generator as G
    G.usar_gestion(1.0)
    try:
        r = random.Random(4); con = 0
        for _ in range(60):
            s = G.mutar(G.aleatoria(r), r)
            gestion.revisar(s); operaciones(s, PERFIL) if con < 8 else None
            con += bool(s.get("gestion"))
        assert con > 15
    finally:
        G.usar_gestion(0)


def test_evaluacion_compara_a_la_misma_velocidad():
    e = A.evaluacion(ZONA, K=120)
    for per in ("2017-23", "2024+"):
        x = e[per]["original"]
        for q in e[per]["mitad"]:
            assert q["micros"] % 2 == 0                      # medio cierre necesita pares
            if "original" in q:
                assert min(v["pasa"] for v in x) <= q["original"] <= max(v["pasa"] for v in x)
    assert A.evaluacion(dict(ZONA, simbolo="BTC")) is None


def test_validacion_limpia_distingue_duda_de_no_pasa(tmp_path, monkeypatch):
    from minero import config, panel
    monkeypatch.setattr(config, "ESTADO_DIR", tmp_path)
    d = tmp_path / "validacion_limpia"; d.mkdir()
    (d / "a.json").write_text('{"estado": "no_pasa", "veredicto": "duda"}', encoding="utf-8")
    (d / "b.json").write_text('{"estado": "no_pasa"}', encoding="utf-8")
    (d / "c.json").write_text('{"estado": "otra cosa"}', encoding="utf-8")
    assert panel._validacion_limpia("a")["veredicto"] == "duda"
    assert panel._validacion_limpia("b")["veredicto"] == "no_pasa"
    assert panel._validacion_limpia("c") is None and panel._validacion_limpia("zz") is None
