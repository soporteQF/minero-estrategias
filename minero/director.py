"""Director de carteras: qué estrategias operar juntas para tener más días y semanas positivas.

Qué se probó (informe completo fuera del repo, 2026-12-30):
  * Cobertura: cuántos días opera y gana cada estrategia, cuánto se solapan y qué tan seguido pierden el mismo día.
  * Cartera por cobertura: búsqueda codiciosa que agrega la estrategia que más sube los días (o semanas)
    positivos de la suma, con riesgo igual (1/desviación diaria de entreno). Se elige solo con 2017-2023.
  * Tipo de día antes de la apertura (hueco, rango de la noche, volatilidad, tendencia, día de la semana,
    VIX/GEX/DIX del día anterior) para encender o apagar estrategias. En walk-forward 2019-2026 y en 2024+
    NO mejoró a operar la cartera todos los días, así que queda solo como herramienta de estudio (rasgos_dia).
  * Reglas de una sola cuenta (posiciones a la vez, sin cobertura, corte diario): todas bajaron el pase de
    evaluaciones; queda el simulador para medirlas (cuenta_unica).

Uso: python -m minero.director  ->  estado/resultados/director.json (no toca carteras.json ni etapas).
"""
import json

import numpy as np
import pandas as pd

from .config import RESULTS_DIR

ARCHIVO = RESULTS_DIR / "director.json"
ENTRENO = (20170101, 20231231)
CIEGO = (20240101, 20991231)


# ------------------------------------------------------------------ métricas por día
def racha_negativa(v):
    """Mayor seguidilla de valores negativos; los ceros (días sin operar) no la cortan ni la alargan."""
    best = cur = 0
    for a in v:
        if a < 0:
            cur += 1
            best = max(best, cur)
        elif a > 0:
            cur = 0
    return best


def semana_de(dias):
    t = pd.to_datetime(pd.Index(dias).astype(str)).isocalendar()
    return pd.Series(t.year.values * 100 + t.week.values, index=dias)


def metricas_dias(x):
    """x: Serie de resultado por sesión (índice AAAAMMDD), incluye las sesiones sin operar con 0."""
    x = pd.Series(x).astype(float)
    if len(x) == 0:
        return dict(dias_pos=0.0, semanas_pos=0.0, racha_dias=0, racha_semanas=0, sharpe=0.0, anual=0.0, dd=0.0)
    w = x.groupby(semana_de(x.index).values).sum()
    eq = x.cumsum().values
    dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
    sd = x.std()
    act = x != 0
    return dict(dias_pos=round(100 * float((x > 0).mean()), 1),
                activos_pos=round(100 * float((x[act] > 0).mean()), 1) if act.any() else 0.0,
                dias_op=round(100 * float(act.mean()), 1),
                semanas_pos=round(100 * float((w > 0).mean()), 1),
                racha_dias=racha_negativa(x.values), racha_semanas=racha_negativa(w.values),
                sharpe=round(float(x.mean() / sd * np.sqrt(250)), 2) if sd > 0 else 0.0,
                anual=round(float(x.sum() / (len(x) / 250.0))), dd=round(dd))


def cobertura(P, N=None):
    """P: DataFrame sesiones x estrategias (resultado diario de 1 micro). N: operaciones por día (opcional).
    Por estrategia: % de días que opera, % de esos que gana. Entre pares: correlación diaria, solapamiento de
    días operados (Jaccard) y probabilidad de perder el mismo día."""
    act = (N > 0) if N is not None else (P != 0)
    por = {}
    for c in P:
        a = act[c]
        por[c] = dict(dias_op=round(100 * float(a.mean()), 1),
                      gana_si_opera=round(100 * float((P.loc[a, c] > 0).mean()), 1) if a.any() else 0.0)
    corr = P.corr().fillna(0)
    pierde = P < 0
    pares = []
    cols = list(P.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            u = (act[a] | act[b]).sum()
            ambos = (act[a] & act[b])
            pares.append(dict(a=a, b=b, corr=round(float(corr.loc[a, b]), 2),
                              solape=round(float(ambos.sum() / u), 2) if u else 0.0,
                              pierden_juntas=round(float((pierde[a] & pierde[b]).sum() / max(ambos.sum(), 1)), 2)))
    tot = P.sum(axis=1)
    return dict(por_estrategia=por, pares=pares,
                juntas=dict(dias_con_operacion=round(100 * float(act.any(axis=1).mean()), 1),
                            dias_pos=round(100 * float((tot > 0).mean()), 1)))


# ------------------------------------------------------------------ cartera por cobertura
def pesos_riesgo_igual(P, cols, dias_entreno, objetivo_sd=None):
    """1/desviación diaria de entreno; la suma se escala a objetivo_sd (por defecto, la de la primera)."""
    E = P.loc[dias_entreno, cols]
    w = (1.0 / E.std().replace(0, np.nan)).fillna(0.0)
    sd = (E * w).sum(axis=1).std()
    if objetivo_sd is None:
        objetivo_sd = E.iloc[:, 0].std()
    return w * (objetivo_sd / sd if sd > 0 else 0.0)


OBJETIVOS = ("dias", "semanas", "sharpe")


def puntaje(objetivo, x):
    m = metricas_dias(x)
    if m["anual"] <= 0:
        return -1e9
    if objetivo == "dias":
        return m["dias_pos"] + 0.01 * m["sharpe"]
    if objetivo == "semanas":
        return m["semanas_pos"] + 0.01 * m["sharpe"]
    return m["sharpe"]


def cartera_cobertura(P, objetivo="semanas", dias_entreno=None, maximo=10, objetivo_sd=None):
    """Empieza por la mejor sola y agrega la que más sube el objetivo de la suma (riesgo igual). Para cuando
    ninguna lo mejora. Solo mira dias_entreno."""
    if objetivo not in OBJETIVOS:
        raise ValueError(objetivo)
    dias_entreno = P.index if dias_entreno is None else dias_entreno
    cand = list(P.columns)

    def sc(sel):
        w = pesos_riesgo_igual(P, sel, dias_entreno, objetivo_sd)
        return puntaje(objetivo, (P.loc[dias_entreno, sel] * w).sum(axis=1))
    sel = [max(cand, key=lambda n: sc([n]))]
    mejor = sc(sel)
    while len(sel) < maximo:
        ops = [(sc(sel + [n]), n) for n in cand if n not in sel]
        if not ops:
            break
        v, n = max(ops)
        if v <= mejor + 1e-9:
            break
        sel.append(n)
        mejor = v
    return sel


def pesos_kelly(P, cols, dias_entreno, fraccion=0.25, paso=0.5):
    """Tamaño por estrategia con Kelly prudente sobre el resultado diario de entreno (media / varianza), puesto en
    relación con la mediana del equipo y redondeado a medios micros (mínimo medio). Con el equipo por semanas,
    elegido con 2017-2023, pasó 63-66 % de evaluaciones en 2024+ contra 53 % con 1 micro cada una."""
    E = P.loc[dias_entreno, cols]
    k = (E.mean() / E.var().replace(0, np.nan)).clip(lower=0).fillna(0) * fraccion
    base = k[k > 0].median() if (k > 0).any() else 1.0
    w = (k / base / paso).round() * paso
    return w.clip(lower=paso)


# ------------------------------------------------------------------ una sola cuenta
def cuenta_unica(t, max_pos=99, max_lado=99, sin_cobertura=False, stop_dia=None, meta_dia=None, max_dia=None,
                 parar_tras_ganar=False):
    """t: operaciones de varias estrategias (entrada, salida, tday, dir, pnl), ya ordenadas por entrada y
    prioridad. Devuelve las que la cuenta toma. Lo ya cerrado del día decide stop_dia / meta_dia.
    parar_tras_ganar: en cuanto una operación del día cierra ganando, no se abren más ese día (subió los días y
    semanas positivas del equipo en 2017-2023 y en 2024+, sin cambiar el pase de evaluaciones)."""
    t = t.reset_index(drop=True)
    ent = t["entrada"].values; sal = t["salida"].values; dr = t["dir"].values; pnl = t["pnl"].values
    td = t["tday"].values
    ok = np.zeros(len(t), bool)
    abiertas = []
    dia = None; real = 0.0; nd = 0; gano = False
    for i in range(len(t)):
        if td[i] != dia:
            dia = td[i]; real = 0.0; nd = 0; gano = False
        quedan = []
        for a in abiertas:
            if a[0] <= ent[i]:
                if a[3] == dia:
                    real += a[2]
                    gano = gano or a[2] > 0
            else:
                quedan.append(a)
        abiertas = quedan
        if parar_tras_ganar and gano:
            continue
        if stop_dia is not None and real <= -stop_dia:
            continue
        if meta_dia is not None and real >= meta_dia:
            continue
        if max_dia is not None and nd >= max_dia:
            continue
        if len(abiertas) >= max_pos:
            continue
        if sum(1 for a in abiertas if a[1] == dr[i]) >= max_lado:
            continue
        if sin_cobertura and any(a[1] != dr[i] for a in abiertas):
            continue
        ok[i] = True
        nd += 1
        abiertas.append((sal[i], dr[i], pnl[i], td[i]))
    return t[ok].reset_index(drop=True)


def racha_operaciones(t):
    best = cur = 0
    for p in t.sort_values("salida")["pnl"].values:
        if p < 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


# ------------------------------------------------------------------ tipo de día (solo estudio)
def rasgos_dia(m1df):
    """Rasgos de la sesión T conocidos antes de las 9:30 NY: solo velas de T con hora < 9:30 (la noche empieza a
    las 18:00 del día anterior) y sesiones anteriores. m1df: columnas o, h, l, c, tday, mod (minuto del día)."""
    df = m1df
    rth = df[(df["mod"] >= 570) & (df["mod"] < 960)]
    r = rth.groupby("tday").agg(ro=("o", "first"), rh=("h", "max"), rl=("l", "min"), rc=("c", "last"))
    pre = df[(df["mod"] < 570) | (df["mod"] >= 1080)]
    p = pre.groupby("tday").agg(nh=("h", "max"), nl=("l", "min"), pc=("c", "last"))
    d = r.join(p, how="inner")
    d["rango"] = d.rh - d.rl
    atr = d.rango.shift(1).rolling(20, min_periods=15).mean()
    cprev = d.rc.shift(1)
    f = pd.DataFrame(index=d.index)
    f["hueco"] = (d.pc - cprev) / atr
    f["rango_noche"] = (d.nh - d.nl) / atr
    f["pos_noche"] = (d.pc - d.nl) / (d.nh - d.nl).replace(0, np.nan)
    f["rango_ayer"] = d.rango.shift(1) / atr
    f["dir_ayer"] = np.sign(d.rc - d.ro).shift(1)
    f["ret5"] = (cprev - d.rc.shift(6)) / atr
    f["tend20"] = (cprev - d.rc.shift(1).rolling(20).mean()) / atr
    f["vol_ratio"] = d.rango.shift(1).rolling(5).mean() / atr
    f["eficiencia5"] = (d.rc.shift(1) - d.rc.shift(6)).abs() / d.rc.diff().abs().shift(1).rolling(5).sum()
    f["dia_semana"] = pd.to_datetime(f.index.astype(str)).dayofweek
    return f


# ------------------------------------------------------------------ paso completo
def diario_de(trades, dias):
    i = np.searchsorted(dias, trades["tday"].to_numpy(), "left")
    ok = i < len(dias)
    return pd.Series(trades["pnl"].to_numpy()[ok]).groupby(dias[i[ok]]).sum().reindex(dias, fill_value=0.0)


def micros_enteros(P, cols, dias_entreno):
    """Kelly prudente llevado a micros que se pueden operar: redondeado y nunca menos de 1 (no hay medio MNQ).
    Con el equipo por semanas da 1 micro a cada una y 2 a la más fuerte por riesgo (Continuacion_apertura_M5)."""
    w = pesos_kelly(P, cols, dias_entreno)
    return np.floor(w + 0.5).clip(lower=1).astype(int)


FIRMAS = ("lucid_flex_50k", "topstep_combine_50k", "tradeify_select_flex_50k", "ftmo_2step_50k")


def _historial(trades, pesos, dias, perfil):
    """Operaciones de varias estrategias con su tamaño, juntando las que están abiertas a la vez."""
    from .prop.adaptar import comision_de
    from .prop.simultaneas import juntar
    from .prop.simulador import Historial
    from .data.store import m1
    partes = []
    for n, tr in trades.items():
        tr = tr.copy()
        sym = tr.attrs.get("sym", "NQ")
        q = float(pesos.get(n, 1))
        if "pv_ref" not in tr:
            com = comision_de(sym, perfil)
            den = tr["dir"] * (tr["px_sal"] - tr["px_ent"]) / tr["px_ent"]
            ok = den.abs() > 1e-9
            tr["comm"] = com
            tr["pv_ref"] = float(np.median(((tr["pnl"] + com) / den)[ok])) if ok.any() else 0.0
        tr["pnl"] *= q; tr["pv_ref"] *= q; tr["comm"] *= q
        i = np.searchsorted(dias, tr["tday"].to_numpy(), "left")
        partes.append(tr[i < len(dias)].assign(tday=dias[i[i < len(dias)]], sym=sym))
    t = pd.concat(partes, ignore_index=True)
    t = juntar(t, {s_: m1(s_)[["ts", "h", "l"]] for s_ in t["sym"].unique()})
    return Historial(t, dias)


def _mensual(x, dias):
    """Curva acumulada al cierre de cada mes: [[AAAAMM, USD], ...]."""
    eq = x.cumsum()
    m = pd.Series(eq.values, index=(np.asarray(dias) // 100)).groupby(level=0).last()
    return [[int(k), round(float(v))] for k, v in m.items()]


def seguimiento(serie, desde, z=None):
    """Resultado del equipo en papel: las sesiones desde 'desde' (inclusive), día a día, con su resumen."""
    x = serie[serie.index >= desde]
    out = dict(desde=int(desde), sesiones=int(len(x)), dias=[[int(k), round(float(v))] for k, v in x.items()],
               total=round(float(x.sum())), dias_pos=int((x > 0).sum()), dias_neg=int((x < 0).sum()))
    if z is not None:
        zz = z[z.index >= desde]
        out["zona_A_total"] = round(float(zz.sum())); out["zona_A_dias_pos"] = int((zz > 0).sum())
    return out


def paso_director(c, conf, log=print, firmas=None, caminos=1000):
    """El equipo por semanas positivas (elegido con 2017-2023), sus micros por uso, qué hizo en la última sesión,
    su curva contra Zona A y el pase de evaluaciones por firma, con 2024+ como años no vistos.
    Escribe estado/resultados/director.json; no cambia etapas ni carteras.json."""
    from . import profiles
    from .cartera import candidatas
    from .strategy import backtest
    from .validate import sesiones
    from .prop import reglas as R
    from .biblioteca import _por_firma
    cd = conf.get("director", {})
    firmas = firmas or cd.get("firmas") or FIRMAS
    desde = int(cd.get("papel_desde", 20991231))
    base, _ = candidatas(c, conf)
    por_nombre = {e["nombre"]: e for e in reg_todas(c)}
    perfil = profiles.cargar("dinero_real")
    dias = sesiones("NQ", ENTRENO[0], 20991231)
    P, TR = {}, {}
    for e in base:
        spec = json.loads(e["spec"])
        sym = spec.get("simbolo", "NQ")
        if sym not in ("NQ", "ES", "YM"):
            continue
        try:
            tr = backtest(spec, perfil=perfil)
        except Exception as ex:          # p. ej. un mercado sin datos
            log(f"director: {e['nombre']} sin simular ({ex})")
            continue
        tr.attrs["sym"] = sym
        TR[e["nombre"]] = tr
        P[e["nombre"]] = diario_de(tr, dias)
    P = pd.DataFrame(P)
    if P.shape[1] < 2:
        log("director: hacen falta al menos 2 estrategias")
        return None
    # días en que todos los mercados del equipo tienen datos (el ES puede llegar más atrasado)
    de = P.index[(P.index >= ENTRENO[0]) & (P.index <= ENTRENO[1])]
    sd_ref = P.loc[de].std().median()
    propuesta = cartera_cobertura(P, "semanas", de, objetivo_sd=sd_ref)
    mic_p = micros_enteros(P, propuesta, de)
    # el equipo en papel queda fijo (minero.json, director.equipo) para que su seguimiento sea de verdad; lo que
    # el minero armaría hoy con las estrategias de ahora se muestra aparte como propuesta
    fijo = {n: int(m) for n, m in (cd.get("equipo") or {}).items() if n in P}
    if fijo and len(fijo) == len(cd.get("equipo") or {}):
        equipo = list(fijo); mic = pd.Series(fijo)
    else:
        equipo = propuesta; mic = mic_p
    log(f"  director: equipo {', '.join(f'{n} x{mic[n]}' for n in equipo)}")
    fin = int(min(TR[n]["tday"].max() for n in equipo))
    dd_ = P.index[P.index <= fin]
    dc = dd_[dd_ >= CIEGO[0]]
    serie = (P.loc[dd_, equipo] * mic).sum(axis=1)
    out = dict(calculado=reg_ahora(), elegido_con="2017-2023", medido_desde=CIEGO[0], hasta=fin, estado="papel",
               regla="Equipo: suma estrategias mientras suben las semanas positivas de 2017 a 2023. Tamaño: Kelly "
                     "prudente sobre 2017-2023, en micros enteros (mínimo 1).",
               estrategias=[dict(nombre=n, simbolo=TR[n].attrs["sym"], micros=int(mic[n]),
                                 etapa=(por_nombre.get(n) or {}).get("estado")) for n in equipo])
    za = "zona_de_ruido_A" if "zona_de_ruido_A" in P else None
    out["metricas"] = dict(equipo=dict(entreno=metricas_dias(serie.loc[de]), ciego=metricas_dias(serie.loc[dc])))
    out["curva"] = dict(equipo=_mensual(serie, dd_))
    if za:
        z = P.loc[dd_, za]
        out["metricas"]["zona_A"] = dict(entreno=metricas_dias(z.loc[de]), ciego=metricas_dias(z.loc[dc]))
        out["curva"]["zona_A"] = _mensual(z, dd_)
    # en papel desde el día en que se publicó: lo que va haciendo con días que nadie vio
    out["papel"] = seguimiento(serie, desde, P.loc[dd_, za] if za else None)
    # la última sesión con datos: qué estrategias dieron señal y cómo terminó el día
    hoy = []
    for n in equipo:
        t = TR[n][TR[n]["tday"] == fin]
        for _, o in t.iterrows():
            hoy.append(dict(nombre=n, lado="largo" if o["dir"] > 0 else "corto", entrada=str(o["entrada"])[11:16],
                            salida=str(o["salida"])[11:16], micros=int(mic[n]), usd=round(float(o["pnl"]) * int(mic[n]))))
    out["ultima_sesion"] = dict(tday=fin, operaciones=hoy, total=round(sum(o["usd"] for o in hoy)))
    # pase por firma: el equipo con sus micros, y Zona A sola
    out["firmas"] = []
    tr_eq = {n: TR[n][TR[n]["tday"] <= fin] for n in equipo}
    h_eq = _historial(tr_eq, {n: int(mic[n]) for n in equipo}, dias[dias <= fin], perfil)
    h_za = _historial({za: TR[za][TR[za]["tday"] <= fin]}, {za: 1}, dias[dias <= fin], perfil) if za else None
    for fid in firmas:
        try:
            rg = R.cargar(fid)
        except Exception:
            continue
        fila = dict(id=fid, firma=rg["firma"], programa=rg["programa"])
        for k, h in (("equipo", h_eq), ("zona_A", h_za)):
            if h is None:
                continue
            r = _por_firma(h, rg, caminos)
            ev = r.get("evaluacion") or {}; fo = r.get("fondeada") or {}
            fila[k] = dict(pasa_pct=ev.get("pasa_pct"), ses=ev.get("ses"), entreno_pasa_pct=(ev.get("entreno") or {}).get("pasa_pct"),
                           manejo_evaluacion=ev.get("manejo"), cobrado=fo.get("cobrado"), manejo_fondeada=fo.get("manejo"))
        out["firmas"].append(fila)
        log(f"  director: {fid} equipo {fila.get('equipo', {}).get('pasa_pct')} % / Zona A {fila.get('zona_A', {}).get('pasa_pct')} %")
    out["cobertura"] = cobertura(P.loc[de, equipo])
    if sorted(propuesta) != sorted(equipo) or any(int(mic_p[n]) != int(mic[n]) for n in propuesta if n in mic):
        out["propuesta"] = [dict(nombre=n, micros=int(mic_p[n])) for n in propuesta]
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return out


def reg_todas(c):
    from . import registro as reg
    return [dict(e) for e in reg.todas(c)]


def reg_ahora():
    from . import registro as reg
    return reg.ahora()


if __name__ == "__main__":
    from pathlib import Path
    from . import registro as reg
    conf = json.loads((Path(__file__).resolve().parent.parent / "minero.json").read_text(encoding="utf-8"))
    paso_director(reg.conectar(), conf)
