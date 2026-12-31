"""Director de carteras: métricas por día, cartera por cobertura, cuenta única y rasgos sin futuro."""
import numpy as np
import pandas as pd

from minero import director as D


def _dias(n):
    return pd.bdate_range("2018-01-01", periods=n).strftime("%Y%m%d").astype(int)


def test_racha_ignora_ceros():
    assert D.racha_negativa([-1, 0, -2, 3, -1, -1, -1]) == 3
    assert D.racha_negativa([1, 2, 0]) == 0


def test_metricas_basicas():
    x = pd.Series([10.0, -5.0, 0.0, 10.0, -5.0], index=_dias(5))
    m = D.metricas_dias(x)
    assert m["dias_pos"] == 40.0 and m["dias_op"] == 80.0 and m["activos_pos"] == 50.0


def test_cobertura_elige_la_que_gana_cuando_la_otra_pierde():
    rng = np.random.default_rng(0)
    n = 400
    a = rng.choice([30.0, -10.0], n, p=[0.4, 0.6])            # gana poco seguido
    complemento = np.where(a < 0, 12.0, -8.0)                 # gana justo los días que A pierde
    gemela = a * 0.9 + rng.normal(0, 1, n)                    # gana los mismos días que A
    P = pd.DataFrame({"A": a, "complemento": complemento, "gemela": gemela}, index=_dias(n))
    sel = D.cartera_cobertura(P, "dias")
    assert "complemento" in sel and not {"A", "gemela"} <= set(sel)    # nunca las dos que ganan los mismos días


def test_cobertura_solo_mira_entreno():
    n = 300
    d = _dias(n)
    x = np.r_[np.full(150, 5.0), np.full(150, -50.0)]          # buena en entreno, mala después
    y = np.r_[np.full(150, -1.0), np.full(150, 50.0)]
    P = pd.DataFrame({"x": x, "y": y}, index=d)
    sel = D.cartera_cobertura(P, "dias", dias_entreno=d[:150])
    assert sel[0] == "x"


def _ops(filas):
    t = pd.DataFrame(filas, columns=["entrada", "salida", "dir", "pnl"])
    t["entrada"] = pd.to_datetime(t["entrada"]); t["salida"] = pd.to_datetime(t["salida"])
    t["tday"] = t["entrada"].dt.strftime("%Y%m%d").astype(int)
    return t


def test_cuenta_unica_reglas():
    t = _ops([("2025-01-02 10:00", "2025-01-02 11:00", 1, -400.0),
              ("2025-01-02 10:30", "2025-01-02 12:00", -1, 50.0),    # en contra de la abierta
              ("2025-01-02 10:45", "2025-01-02 12:00", 1, 20.0),     # mismo lado, tercera a la vez no
              ("2025-01-02 11:30", "2025-01-02 13:00", 1, 30.0)])    # después de perder 400 en el día
    assert len(D.cuenta_unica(t)) == 4
    assert list(D.cuenta_unica(t, sin_cobertura=True)["pnl"]) == [-400.0, 20.0, 30.0]
    assert list(D.cuenta_unica(t, max_pos=1)["pnl"]) == [-400.0, 30.0]
    assert list(D.cuenta_unica(t, stop_dia=300)["pnl"]) == [-400.0, 50.0, 20.0]
    assert D.racha_operaciones(D.cuenta_unica(t, max_pos=1)) == 1


def test_rasgos_no_ven_el_futuro():
    """Cambiar las velas de las 9:30 en adelante del día T no cambia los rasgos de T."""
    filas = []
    for k, dia in enumerate(pd.bdate_range("2024-01-01", periods=30)):
        td = int(dia.strftime("%Y%m%d"))
        for mod in (1080, 300, 569, 570, 600, 959):
            base = 100 + k + mod / 1000
            filas.append(dict(o=base, h=base + 1, l=base - 1, c=base + 0.5, tday=td, mod=mod))
    df = pd.DataFrame(filas)
    f1 = D.rasgos_dia(df)
    ult = df["tday"].max()
    df2 = df.copy()
    m = (df2.tday == ult) & (df2["mod"] >= 570) & (df2["mod"] < 1080)
    df2.loc[m, ["o", "h", "l", "c"]] *= 3
    f2 = D.rasgos_dia(df2)
    pd.testing.assert_series_equal(f1.loc[ult], f2.loc[ult])


def test_parar_tras_ganar():
    t = _ops([("2025-01-02 10:00", "2025-01-02 10:30", 1, 50.0),
              ("2025-01-02 10:15", "2025-01-02 11:00", 1, -20.0),   # entra antes de que la primera cierre
              ("2025-01-02 11:30", "2025-01-02 12:00", 1, -30.0)])  # la primera ya ganó: no entra
    assert list(D.cuenta_unica(t, parar_tras_ganar=True)["pnl"]) == [50.0, -20.0]


def test_pesos_kelly():
    d = _dias(300)
    rng = np.random.default_rng(1)
    P = pd.DataFrame({"buena": rng.normal(10, 50, 300), "floja": rng.normal(2, 50, 300), "mala": rng.normal(-5, 50, 300)}, index=d)
    w = D.pesos_kelly(P, list(P.columns), d)
    assert w["buena"] > w["floja"] and w["mala"] == 0.5


def test_seguimiento_en_papel():
    d = _dias(10)
    x = pd.Series([5.0, -3, 0, 8, -1, 2, 0, -4, 6, 1], index=d)
    r = D.seguimiento(x, int(d[6]))
    assert r["sesiones"] == 4 and r["total"] == 3 and r["dias_pos"] == 2 and r["dias_neg"] == 1
    assert r["dias"][0][0] == int(d[6])
