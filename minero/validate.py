"""Validador: el examen completo de una estrategia, al estilo de las pruebas de robustez de SQX.

Periodos (fijos para todo el sistema):
  IS     2017-2021  -> donde se construye o ajusta la estrategia
  OOS    2022-2023  -> fuera de muestra para elegir
  CIEGO  2024-hoy   -> nunca se usa para elegir; solo para el veredicto final

Pruebas: estadísticas por periodo y año, Monte Carlo de precios (OHLC alterado y recalculado),
Monte Carlo de orden de días y de saltar operaciones, costos x2, multi-mercado (ES y YM),
parámetros vecinos (estabilidad, estilo SPP), temporalidades vecinas (la misma lógica en velas más
cortas y más largas), walk-forward anual y Sharpe deflactado.
"""
import copy
import json
import numpy as np
import pandas as pd
from .strategy import backtest
from .data.store import m1, al_limpiar
from functools import lru_cache
from .metrics import stats, por_anio, diario, sharpe_deflactado, sesiones_anio
from . import profiles

PERIODOS = {"IS": (20170101, 20211231), "OOS": (20220101, 20231231), "CIEGO": (20240101, 20991231)}
CLAVES_NUM = {"x", "act_r", "dist_r", "frac", "barras", "mecha", "dmax", "prev", "acc", "bal", "dmin", "vmin", "rc", "r_min", "thr", "n", "k", "look", "min", "atr", "pts", "pct", "r", "act_atr", "dist_atr", "v", "validez", "max_barras"}


@lru_cache(maxsize=16)
def _sesiones_todas(sym):
    d = m1(sym)
    rth = d[(d["mod"] >= 570) & (d["mod"] < 960)]
    g = rth.groupby("tday")
    cnt = g.size()
    # sesiones completas: 300+ minutos cubiertos (300 velas de 1 minuto, 100 de 3 minutos en el relleno de
    # TradingView o 60 de 5 minutos en los tramos de Yahoo); antes las de 3 minutos no contaban
    if "seg" in rth:
        from .data.build import MIN_VELA
        paso = g["seg"].max().map(MIN_VELA).fillna(1)
    else:
        paso = 1
    return cnt.index[cnt * paso >= 300].values


al_limpiar(_sesiones_todas.cache_clear)


def sesiones(sym, a=None, b=None):
    """Sesiones completas del mercado (calculadas una vez por proceso; antes costaban más que el backtest)."""
    dias = _sesiones_todas(sym)
    if a is not None:
        return dias[(dias >= a) & (dias <= b)]
    return dias.copy()


def recorte(tr, a, b):
    return tr[(tr.tday >= a) & (tr.tday <= b)]


def st_periodo(tr, sym, nombre):
    a, b = PERIODOS[nombre]
    return stats(recorte(tr, a, b), sesiones(sym, a, b))


# ---------------------------------------------------------------- parámetros
def parametros(s):
    """Lista de (ruta, valor) de los números ajustables de la estrategia."""
    out = []
    def rec(x, ruta):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("hora", "dia", "sesion"):
                    continue
                if k in CLAVES_NUM and isinstance(v, (int, float)) and not isinstance(v, bool):
                    out.append((ruta + [k], v))
                else:
                    rec(v, ruta + [k])
        elif isinstance(x, list):
            for i, v in enumerate(x):
                rec(v, ruta + [i])
    for k in ("entrada_larga", "entrada_corta", "salida_larga", "salida_corta", "orden", "stop", "objetivo", "trailing", "gestion"):
        if k in s:
            rec(s[k], [k])
    if "max_barras" in s and s["max_barras"]:
        out.append((["max_barras"], s["max_barras"]))
    return out


def poner(s, ruta, valor):
    x = s
    for k in ruta[:-1]:
        x = x[k]
    x[ruta[-1]] = valor


def vecinos(s, n=24, salto=0.2, seed=1):
    """Estrategias con cada parámetro movido al azar hasta ±salto (enteros redondeados)."""
    rng = np.random.default_rng(seed)
    ps = parametros(s)
    out = []
    for _ in range(n):
        v = copy.deepcopy(s)
        for ruta, val in ps:
            if ruta[-1] == "v" and abs(val) < 1e-9:
                continue
            f = 1 + rng.uniform(-salto, salto)
            nv = val * f
            if isinstance(val, int) and not isinstance(val, bool):
                nv = max(1, int(round(nv)))
            poner(v, ruta, nv)
        out.append(v)
    return out


# ---------------------------------------------------------------- temporalidades vecinas
ORDEN_TF = ["M5", "M15", "M30", "H1"]          # M1 queda fuera: el mínimo para señales es M5
MIN_TF = {"M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D": 1440}
BARRAS = {"barras", "n", "max_barras", "validez", "acc", "bal", "esp", "prev"}          # parámetros que cuentan velas
ATR_MULT = {"atr", "act_atr", "dist_atr"}         # múltiplos del ATR(14) de la vela


def escala_usd(sym):
    """Tamaño en USD de 1 unidad del mercado frente a 1 micro de NQ (1 para índices)."""
    from .config import SPECS
    sp = SPECS.get(sym, {})
    if "nocional" not in sp:
        return 1.0
    try:
        nq = float(m1("NQ")["c"].values[-1]) * SPECS["NQ"]["pv"]
        return float(sp["nocional"]) / nq if nq > 0 else 1.0
    except Exception as e:   # sin NQ no se puede escalar: se usa 1 y se avisa (antes en silencio)
        from .avisos import aviso
        aviso("escala_usd", e)
        return 1.0


VECINAS_LARGAS = {"H4": ["H1", "D"], "D": ["H4"]}   # varios días (aparte de ORDEN_TF: no cambia las vecinas de las que ya hay)


def tfs_vecinas(tf):
    if tf in VECINAS_LARGAS:
        return list(VECINAS_LARGAS[tf])
    if tf not in ORDEN_TF:
        return []
    i = ORDEN_TF.index(tf)
    return [ORDEN_TF[j] for j in (i - 1, i + 1) if 0 <= j < len(ORDEN_TF)]


_ATR_TIPICO = {}


def atr_tipico(sym, tf):
    """ATR(14) mediano de una vela en horario regular (10:00-15:00), 2017-2023."""
    if (sym, tf) not in _ATR_TIPICO:
        from .data.store import barras
        from .indicators import Indicadores
        b = barras(sym, tf)
        a = Indicadores(b).get("atr", n=14)
        m = (b.mod >= 600) & (b.mod < 900) & (b.tday >= PERIODOS["IS"][0]) & (b.tday <= PERIODOS["OOS"][1])
        _ATR_TIPICO[(sym, tf)] = float(np.nanmedian(a[m]))
    return _ATR_TIPICO[(sym, tf)]


def a_tf(s, tf_nuevo):
    """La misma estrategia en otra temporalidad, con la misma lógica en tiempo de reloj y en precio:
    - lo que cuenta velas (n, max_barras, validez) se multiplica por min_viejo/min_nuevo,
      para mirar el mismo tramo de horas;
    - los múltiplos de ATR se ajustan por cuánto cambia el ATR(14) de una vela entre las dos temporalidades
      (medido en el propio mercado, 2017-2023, en horario regular); así un stop de '3 ATR' en M15 sigue
      siendo la misma distancia en puntos en M5 o en M30;
    - lo que ya está en minutos, días, puntos, % o R (rango de apertura, zona de ruido, pts, r) no cambia."""
    f = MIN_TF[s.get("tf", "M5")] / MIN_TF[tf_nuevo]
    sym = s.get("simbolo", "NQ")
    raiz = atr_tipico(sym, s.get("tf", "M5")) / atr_tipico(sym, tf_nuevo)
    v = copy.deepcopy(s)

    def rec(x, en_ind=False):
        if isinstance(x, dict):
            es_ind = "i" in x
            for k, val in list(x.items()):
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    rec(val)
                    continue
                if k in BARRAS and (es_ind or k != "n"):
                    x[k] = max(1, int(round(val * f)))
                elif k in ATR_MULT and not es_ind:
                    x[k] = round(val * raiz, 3)
        elif isinstance(x, list):
            for y in x:
                rec(y)

    for k in ("entrada_larga", "entrada_corta", "salida_larga", "salida_corta", "orden", "stop", "objetivo", "trailing", "gestion"):
        if k in v:
            rec(v[k])
    if v.get("max_barras"):
        v["max_barras"] = max(1, int(round(v["max_barras"] * f)))
    v["tf"] = tf_nuevo
    v["nombre"] = f"{s.get('nombre', 'estrategia')}@{tf_nuevo}"
    return v


def temporalidades(s, perfil, tr_original=None):
    """Corre la estrategia en su temporalidad y en las vecinas. Devuelve una fila por temporalidad con
    IS+OOS (2017-2023, lo que se usa para juzgar) y el periodo ciego (solo informativo)."""
    sym = s.get("simbolo", "NQ")
    a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    ca, cb = PERIODOS["CIEGO"]
    dias_io, dias_cg = sesiones(sym, a, b), sesiones(sym, ca, cb)
    filas = []
    for tf in sorted([s.get("tf", "M5")] + tfs_vecinas(s.get("tf", "M5")), key=(ORDEN_TF + ["H4", "D"]).index):
        original = tf == s.get("tf", "M5")
        t = tr_original if original and tr_original is not None else backtest(s if original else a_tf(s, tf), perfil=perfil)
        io = stats(recorte(t, a, b), dias_io)
        cg = stats(recorte(t, ca, cb), dias_cg)
        rdd = round(io["neto"] / abs(io["dd"]), 2) if io.get("dd") else 0.0
        filas.append(dict(tf=tf, original=original, ops=io["ops"], pf=io["pf"], neto=io["neto"], dd=io["dd"],
                          sharpe=io.get("sharpe"), ret_dd=rdd, ciego_pf=cg.get("pf"), ciego_neto=cg.get("neto"),
                          ciego_ops=cg.get("ops")))
    return filas


def juzgar_tf(filas, pf_min=1.05, ops_min=30):
    """Una temporalidad 'aguanta' si en 2017-2023 tiene PF >= pf_min, neto positivo y operaciones suficientes."""
    for f in filas:
        # sin ninguna operación la temporalidad no aplica (por ejemplo, una ventana de entrada más corta
        # que una vela de 1 hora): no cuenta ni a favor ni en contra
        f["aplica"] = bool(f["ops"] > 0)
        pf = f["pf"] if f["pf"] == f["pf"] else 0
        f["aguanta"] = bool(f["ops"] >= ops_min and (pf or 0) >= pf_min and f["neto"] > 0)
    vec = [f for f in filas if not f["original"] and f["aplica"]]
    pct = round(100 * np.mean([f["aguanta"] for f in vec])) if vec else 0
    mejor = max(filas, key=lambda f: (f["aguanta"], f["ret_dd"]))
    return dict(filas=filas, vecinas_pct=pct, aguantan=sum(f["aguanta"] for f in filas), total=sum(f["aplica"] for f in filas),
                mejor_tf=mejor["tf"], original=next(f["tf"] for f in filas if f["original"]))


# ---------------------------------------------------------------- Monte Carlo
def mc_precios(s, perfil, runs=8, prob=0.3, amp=0.25, seed=7):
    """Altera OHLC de 1 minuto (prob. de alterar cada barra y amplitud en fracción del rango medio)
    y vuelve a calcular TODO: barras, indicadores, señales y ejecución."""
    sym = s.get("simbolo", "NQ")
    a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
    # solo hace falta hasta el fin del OOS (y solo las columnas que usa el motor): antes se copiaba todo el M1
    base = m1(sym)
    base = base.loc[base["tday"] <= b, ["ts", "o", "h", "l", "c", "v", "tday", "mod", "dow"]].reset_index(drop=True)
    rango = pd.Series(base["h"].values - base["l"].values).rolling(60, min_periods=1).mean().values
    rng = np.random.default_rng(seed)
    dias = sesiones(sym, a, b)
    pfs, netos = [], []
    for _ in range(runs):
        d = base.copy()
        sel = rng.random(len(d)) < prob
        for c in ("o", "h", "l", "c"):
            ruido = rng.uniform(-amp, amp, len(d)) * rango * sel
            d[c] = d[c].values + ruido
        d["h"] = d[["o", "h", "l", "c"]].max(axis=1); d["l"] = d[["o", "h", "l", "c"]].min(axis=1)
        tr = recorte(backtest(s, perfil=perfil, m1df=d), a, b)
        st = stats(tr, dias)
        pfs.append(st["pf"]); netos.append(st["neto"])
    pfs = np.array(pfs, float)
    return dict(pf_med=round(float(np.median(pfs)), 3), pf_min=round(float(pfs.min()), 3),
                pf1_pct=round(100 * float((pfs > 1).mean()), 0), neto_med=round(float(np.median(netos))))


def mc_dias(d: pd.Series, caminos=2000, bloque=5, seed=11):
    """Remuestreo por bloques de días: distribución de la caída máxima y del resultado anual."""
    rng = np.random.default_rng(seed)
    v = d.values; n = len(v)
    L = 252
    dds, anual = [], []
    for _ in range(caminos):
        st = rng.integers(0, n - bloque, size=L // bloque + 1)
        x = np.concatenate([v[i:i + bloque] for i in st])[:L]
        eq = np.cumsum(x)
        dds.append((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
        anual.append(eq[-1])
    dds = np.array(dds); anual = np.array(anual)
    return dict(dd_p50=round(float(np.percentile(dds, 50))), dd_p95=round(float(np.percentile(dds, 5))),
                anual_p05=round(float(np.percentile(anual, 5))), anual_p50=round(float(np.percentile(anual, 50))),
                prob_anio_perdedor=round(100 * float((anual < 0).mean()), 1))


def mc_saltar(tr, dias, prob=0.1, caminos=500, seed=13):
    rng = np.random.default_rng(seed)
    pfs = []
    g = tr["pnl"].values
    for _ in range(caminos):
        m = rng.random(len(g)) >= prob
        x = g[m]
        l = -x[x < 0].sum()
        pfs.append(x[x > 0].sum() / l if l > 0 else np.inf)
    pfs = np.array(pfs)
    return dict(pf_p5=round(float(np.percentile(pfs, 5)), 3), pf_med=round(float(np.median(pfs)), 3))


# ---------------------------------------------------------------- walk-forward
def walk_forward(s, perfil, candidatos=None, entreno=3, prueba_anios=(2020, 2021, 2022, 2023)):
    """Cada año de prueba elige, entre la estrategia y sus vecinas, la de mejor Ret/DD en los 'entreno'
    años anteriores, y la opera ese año sin cambios. Mide si re-optimizar con datos pasados funciona."""
    sym = s.get("simbolo", "NQ")
    cand = candidatos if candidatos is not None else [s] + vecinos(s, n=16, salto=0.25, seed=3)
    trs = [backtest(c, perfil=perfil) for c in cand]
    elegidos = []
    partes = []
    for y in prueba_anios:
        a, b = (y - entreno) * 10000 + 101, (y - 1) * 10000 + 1231
        dias = sesiones(sym, a, b)
        mejor, mj = -np.inf, 0
        for j, tr in enumerate(trs):
            st = stats(recorte(tr, a, b), dias)
            sc = st["neto"] / abs(st["dd"]) if st["ops"] >= 30 and st["dd"] < 0 else -np.inf
            if sc > mejor:
                mejor, mj = sc, j
        elegidos.append(mj)
        partes.append(recorte(trs[mj], y * 10000 + 101, y * 10000 + 1231))
    tr = pd.concat(partes) if partes else trs[0].iloc[:0]
    dias = sesiones(sym, prueba_anios[0] * 10000 + 101, prueba_anios[-1] * 10000 + 1231)
    st = stats(tr, dias)
    st["elegidos"] = elegidos
    return st, trs


# ---------------------------------------------------------------- fondeo
def sim_fondeo(d: pd.Series, f: dict, caminos=3000, bloque=5, seed=5):
    """Evaluación + cuenta fondeada con las reglas del perfil, sobre caminos de días remuestreados."""
    rng = np.random.default_rng(seed)
    v = d.values; n = len(v)
    E, F = f["max_sesiones_eval"], f["max_sesiones_fondeo"]
    L = E + F
    pasa = cobra = 0; ses_pasar = []; total_ret = []
    for _ in range(caminos):
        st = rng.integers(0, n - bloque, size=L // bloque + 1)
        x = np.concatenate([v[i:i + bloque] for i in st])[:L]
        bal = 0.0; umbral = -f["drawdown"]; mejor = 0.0; dias = 0; res = None
        for i in range(E):
            if x[i] == 0:
                continue
            bal += x[i]; dias += 1; mejor = max(mejor, x[i])
            if bal <= umbral:
                res = "falla"; break
            umbral = max(umbral, f["bloqueo"]) if bal >= f["bloqueo_en"] else max(umbral, bal - f["drawdown"])
            if bal >= f["objetivo"] and dias >= f["dias_min"] and mejor <= f["consistencia"] * bal:
                res = "pasa"; break
        retiros = 0.0
        if res == "pasa":
            pasa += 1; ses_pasar.append(i + 1)
            y = x[i + 1:i + 1 + F]
            bal = 0.0; umbral = -f["drawdown"]; gan = 0; bloq = False; nret = 0
            for u in y:
                if u == 0:
                    continue
                bal += u
                if bal <= umbral:
                    break
                if u >= f["dia_ganador"]:
                    gan += 1
                if not bloq:
                    if bal >= f["bloqueo_en"]:
                        umbral = f["bloqueo"]; bloq = True
                    else:
                        umbral = max(umbral, bal - f["drawdown"])
                monto = min(f["retiro_pct"] * bal, f["retiro_max"])
                if gan >= f["dias_ganadores"] and monto >= f["retiro_min"]:
                    retiros += monto * f["reparto"]; bal -= monto; gan = 0; umbral = f["bloqueo"]; bloq = True; nret += 1
                    if nret >= f["max_retiros"]:
                        break
            if retiros > 0:
                cobra += 1
        total_ret.append(retiros)
    return dict(pasa_pct=round(100 * pasa / caminos, 1), cobra_pct=round(100 * cobra / caminos, 1),
                sesiones_pasar_mediana=float(np.median(ses_pasar)) if ses_pasar else np.nan,
                ganancia_esperada=round(float(np.mean(total_ret)) - f["costo"]))


# ---------------------------------------------------------------- base "entrar siempre"
SIEMPRE = {"gt": [{"i": "close"}, {"v": 0}]}


def base_siempre(s, perfil, tr_io, a, b, dias_io):
    """Lo que daría entrar siempre, con las mismas salidas, horario y lados que la estrategia.
    Cada lado se mide por separado (una base de 'ambos' que entra siempre en los dos lados se anularía):
    la media por operación de la base se pondera con cuántas compras y ventas hizo la estrategia."""
    lados = s.get("lados", "ambos")
    n_l = int((tr_io["dir"] > 0).sum()) if len(tr_io) else 0
    n_c = int((tr_io["dir"] < 0).sum()) if len(tr_io) else 0
    partes = []
    for lado, n in (("largo", n_l), ("corto", n_c)):
        if lados not in ("ambos", lado):
            continue
        base = copy.deepcopy(s)
        base["lados"] = lado
        base["entrada_larga"] = copy.deepcopy(SIEMPRE)
        base["entrada_corta"] = copy.deepcopy(SIEMPRE)
        st = stats(recorte(backtest(base, perfil=perfil), a, b), dias_io)
        partes.append((lado, n, st))
    peso = sum(n for _, n, _ in partes)
    if peso > 0:
        media = sum(n * st.get("media_op", 0.0) for _, n, st in partes) / peso
    else:
        media = float(np.mean([st.get("media_op", 0.0) for _, _, st in partes])) if partes else 0.0
    ganan = [st for _, _, st in partes if st.get("ops")]
    pf = round(float(np.average([st["pf"] for st in ganan], weights=[st["ops"] for st in ganan])), 3) \
        if ganan and all(np.isfinite(st["pf"]) for st in ganan) else np.nan
    return dict(media_op=round(float(media), 1), pf=pf, largos=n_l, cortos=n_c)


# ---------------------------------------------------------------- examen completo
def validar(s, perfil_nombre="dinero_real", n_pruebas=1, rapido=False):
    perfil = profiles.cargar(perfil_nombre)
    F = perfil["filtros"]
    sym = s.get("simbolo", "NQ")
    tr = backtest(s, perfil=perfil)
    R = dict(nombre=s.get("nombre"), perfil=perfil_nombre)
    for p in PERIODOS:
        R[p] = st_periodo(tr, sym, p)
    R["por_anio"] = por_anio(tr, sesiones(sym)).to_dict("records")
    chk = []
    def c(nombre, valor, umbral, sentido=">=", informativa=False):
        ok = bool(valor >= umbral) if sentido == ">=" else bool(valor <= umbral)
        if valor is None or (isinstance(valor, float) and np.isnan(valor)):
            ok = False
        chk.append(dict(prueba=nombre, valor=valor, umbral=umbral, pasa=ok, **({"informativa": True} if informativa else {})))
        return ok
    i, o = R["IS"], R["OOS"]
    c("IS operaciones", i["ops"], F["is"]["ops_min"])
    c("IS factor de beneficio", i["pf"], F["is"]["pf_min"])
    c("IS % años positivos", i.get("anios_pos", 0), F["is"]["anios_pos_min"])
    c("IS ganancia anual / caída máx.", i.get("ret_dd", 0), F["is"]["ret_dd_min"])
    c("OOS factor de beneficio", o.get("pf", 0), F["oos"]["pf_min"])
    c("OOS neto", o.get("neto", 0), F["oos"]["neto_min"])
    ratio = (o.get("sharpe") or 0) / i["sharpe"] if i.get("sharpe") else 0
    c("OOS Sharpe / IS Sharpe", round(ratio, 2), F["oos"]["sharpe_vs_is_min"])
    embudo_ok = all(x["pasa"] for x in chk)
    R["embudo_basico"] = embudo_ok
    if embudo_ok and not rapido:
        rb = F["robustez"]
        a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
        dias_io = sesiones(sym, a, b)
        tr_io = recorte(tr, a, b)
        mp = mc_precios(s, perfil); R["mc_precios"] = mp
        c("MC precios: PF mediano", mp["pf_med"], rb["mc_precios_pf_med_min"])
        c("MC precios: % corridas con PF>1", mp["pf1_pct"], rb["mc_precios_pf1_pct_min"])
        sk = mc_saltar(tr_io, dias_io); R["mc_saltar"] = sk
        c("MC saltar 10% de operaciones: PF p5", sk["pf_p5"], rb["saltar_pf_p5_min"])
        R["mc_dias"] = mc_dias(diario(tr_io, dias_io))
        p2 = dict(perfil); p2["slip_ticks"] = perfil.get("slip_ticks", 1) * 2; p2["comision"] = perfil.get("comision", 1.5) * 2   # dobles de verdad (antes x1,5)
        st2 = stats(recorte(backtest(s, perfil=p2), a, b), dias_io); R["costos_x2"] = st2
        c("Costos dobles: PF", st2["pf"], rb["costos_x2_pf_min"])
        mm = {}
        from .config import CLASES, clase_de, STORE_DIR
        for otro in CLASES[clase_de(sym)]:
            if otro == sym or not (STORE_DIR / f"{otro}_M1.parquet").exists():
                continue
            t2 = backtest(s, simbolo=otro, perfil=perfil)
            mm[otro] = stats(recorte(t2, a, b), sesiones(otro, a, b))
        R["multimercado"] = mm
        # evidencia extra, no obligatoria: una idea que solo funciona en un mercado puede ser válida
        c("Mercados hermanos: PF mediano (evidencia extra)", float(np.median([m["pf"] for m in mm.values()])) if mm else 0.0,
          rb["multimercado_pf_med_min"], informativa=True)
        wf, trs = walk_forward(s, perfil)
        R["walk_forward"] = wf
        c("Walk-forward 2020-2023: PF", wf["pf"], rb["wf_pf_min"])
        vec = [stats(recorte(t, a, b), dias_io) for t in trs[1:]]
        pos = 100 * np.mean([v["neto"] > 0 for v in vec])
        R["vecinos"] = dict(pos_pct=round(pos), pf_med=round(float(np.median([v["pf"] for v in vec])), 3),
                            neto_med=round(float(np.median([v["neto"] for v in vec]))))
        c("Parámetros vecinos: % rentables", R["vecinos"]["pos_pct"], rb["vecinos_pos_pct_min"])
        tfj = juzgar_tf(temporalidades(s, perfil, tr), rb.get("tf_vecinas_pf_min", 1.05))
        R["temporalidades"] = tfj
        c("Temporalidades vecinas: % que aguantan", tfj["vecinas_pct"], rb.get("tf_vecinas_pct_min", 50))
        # ventaja sobre la base: mismas salidas y horario, pero entrando siempre (¿la señal elige bien?)
        stb = base_siempre(s, perfil, tr_io, a, b, dias_io)
        sti = stats(tr_io, dias_io)
        R["base_siempre"] = dict(media_op_base=stb["media_op"], media_op=sti.get("media_op", 0.0), pf_base=stb["pf"],
                                 largos=stb["largos"], cortos=stb["cortos"])
        ventaja = sti.get("media_op", 0.0) - max(stb["media_op"], 0)
        # el umbral en USD está pensado para 1 micro de NQ; en mercados con otra posición se escala por su tamaño
        c("Ventaja por operación sobre entrar siempre (USD)", round(ventaja, 1),
          round(rb.get("ventaja_base_min", 10) * escala_usd(sym), 2))
        sh_io = sti["sharpe"]
        R["sharpe_deflactado"] = round(sharpe_deflactado(sh_io, len(dias_io), n_pruebas, periodos=sesiones_anio(dias_io)), 3)
        R["pruebas_contadas"] = int(n_pruebas)
        # con 'dsr_min' en el perfil el Sharpe deflactado (con todas las pruebas acumuladas) es obligatorio;
        # sin él solo se informa
        dsr_min = rb.get("dsr_min")
        c("Sharpe deflactado (todas las búsquedas)", R["sharpe_deflactado"], dsr_min if dsr_min is not None else 0.95,
          informativa=dsr_min is None)
    robusto = all(x["pasa"] for x in chk if not x.get("informativa"))
    R["robusta"] = robusto and embudo_ok and not rapido
    cg = R["CIEGO"]
    R["ciego_ok"] = bool(cg.get("pf", 0) >= F["ciego"]["pf_min"] and cg.get("neto", 0) > F["ciego"]["neto_min"])
    R["aprobada"] = R["robusta"] and R["ciego_ok"]
    R["pruebas"] = chk
    if "fondeo" in perfil and not rapido:
        a, b = PERIODOS["IS"][0], PERIODOS["CIEGO"][1]
        R["fondeo"] = sim_fondeo(diario(recorte(tr, a, b), sesiones(sym, a, b)), perfil["fondeo"])
    return R, tr


def resumen(R):
    def f(st):
        return f"ops {st['ops']}, PF {st.get('pf')}, neto {st.get('neto')}, DD {st.get('dd')}, Sharpe {st.get('sharpe')}"
    lin = [f"== {R['nombre']} ({R['perfil']}) ==",
           f"IS 2017-21:   {f(R['IS'])}", f"OOS 2022-23:  {f(R['OOS'])}", f"CIEGO 2024+:  {f(R['CIEGO'])}"]
    for x in R["pruebas"]:
        lin.append(f"  [{'OK' if x['pasa'] else 'NO'}] {x['prueba']}: {x['valor']} (mín {x['umbral']})")
    if "temporalidades" in R:
        t = R["temporalidades"]
        lin.append(f"  temporalidades ({t['aguantan']}/{t['total']} aguantan, mejor {t['mejor_tf']}):")
        for f in t["filas"]:
            lin.append(f"    {f['tf']}{'*' if f['original'] else ' '} ops {f['ops']}, PF {f['pf']}, neto {f['neto']}, "
                       f"ganancia/caída {f['ret_dd']} | 2024+: PF {f['ciego_pf']}, neto {f['ciego_neto']}"
                       f"{'' if f['aguanta'] else ('   <- no aguanta' if f['aplica'] else '   (no aplica: sin operaciones)')}")
    for k in ("mc_dias", "vecinos", "walk_forward", "sharpe_deflactado", "fondeo"):
        if k in R:
            lin.append(f"  {k}: {R[k]}")
    lin.append(f"ROBUSTA: {R['robusta']}  |  CIEGO OK: {R['ciego_ok']}  |  APROBADA: {R['aprobada']}")
    return "\n".join(lin)


if __name__ == "__main__":
    # Validar una estrategia propia:  python -m minero.validate strategies/mi_estrategia.json [perfil]
    import sys
    import warnings
    warnings.filterwarnings("ignore")
    s = json.loads(open(sys.argv[1], encoding="utf-8").read())
    R, _ = validar(s, sys.argv[2] if len(sys.argv) > 2 else "dinero_real")
    print(resumen(R))
