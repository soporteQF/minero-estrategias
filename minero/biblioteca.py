"""Biblioteca de estrategias: toda estrategia que aprueba el examen se guarda aquí, se parezca o no a una
activa, y se puntúa para tres usos distintos:

- capital propio: rendimiento anual en el ciego (2024 en adelante) sobre el capital que pide cada micro para
  que el peor drawdown del 95 % de los años no pase del 20 % de la cuenta (ese capital se mide en 2017-2023).
- evaluación: por firma, el manejo (micros, stop y meta diaria) que mejor pasa rápido se elige en 2017-2023
  y se mide en el ciego. Puntaje = probabilidad de pasar, castigada si la mediana tarda más de 20 sesiones.
- fondeada: por firma, el manejo que más cobra sin quemar más de la mitad de las cuentas se elige en 2017-2023
  y se mide en el ciego. Puntaje = USD cobrados en promedio por cuenta fondeada, con la probabilidad de llegar
  al primer retiro y de quemarla.

Las estrategias muy parecidas (correlación diaria de 2017-2023 por encima de diversidad.correlacion_max)
forman una familia (cada una se une a la primera líder con la que se parece, sin encadenar); en cada uso la
mejor de la familia es su representante. El parecido decide qué entra
al papel, no qué se guarda.
"""
import json
import math
import time
from datetime import date
from pathlib import Path

import numpy as np

from . import registro as reg
from .config import RESULTS_DIR

ESQUEMA = """
CREATE TABLE IF NOT EXISTS biblioteca (
  huella TEXT PRIMARY KEY, nombre TEXT, simbolo TEXT, tf TEXT, origen TEXT, fecha TEXT,
  spec TEXT, resumen TEXT, usos TEXT, firma_usos TEXT, calculado TEXT, familia TEXT
);
"""
ENTRENO = (20170101, 20231231)
CIEGO = (20240101, 20991231)
SES_RAPIDO = 20     # una evaluación que tarda más de 20 sesiones (mediana) se castiga
QUEMA_MAX = 50      # en fondeada no se elige un manejo que queme más de la mitad de las cuentas


MAX_FALLOS = 3      # intentos con errores antes de dejar de reintentar (hasta que cambie la estrategia o una regla)


def conectar(c=None):
    c = c or reg.conectar()
    c.executescript(ESQUEMA)
    if "fallos" not in {r[1] for r in c.execute("PRAGMA table_info(biblioteca)")}:
        c.execute("ALTER TABLE biblioteca ADD COLUMN fallos INTEGER DEFAULT 0")
        c.commit()
    return c


def _huella(spec):
    from .generator import huella
    return huella(spec)


def _resumen(R):
    if not R:
        return {}
    pr = R.get("pruebas") or []
    out = {k: {x: R[k].get(x) for x in ("ops", "neto", "neto_anual", "pf", "dd", "sharpe", "ret_dd")}
           for k in ("IS", "OOS", "CIEGO") if isinstance(R.get(k), dict)}
    out["pruebas"] = f"{sum(1 for p in pr if p.get('pasa'))}/{len(pr)}" if pr else None
    if R.get("sharpe_deflactado") is not None:
        out["sharpe_deflactado"] = R["sharpe_deflactado"]
    return out


def agregar(c, spec, R=None, origen="", nombre=None):
    """Guarda una estrategia aprobada. Devuelve True si es nueva."""
    conectar(c)
    s = {k: v for k, v in spec.items() if k != "nombre"}
    h = _huella(s)
    if c.execute("SELECT 1 FROM biblioteca WHERE huella=?", (h,)).fetchone():
        if nombre:   # si llega con nombre propio (del registro), se queda ese nombre
            c.execute("UPDATE biblioteca SET nombre=? WHERE huella=? AND nombre LIKE 'gen_%'", (nombre, h))
            c.commit()
        return False
    c.execute("INSERT INTO biblioteca (huella, nombre, simbolo, tf, origen, fecha, spec, resumen) VALUES (?,?,?,?,?,?,?,?)",
              (h, nombre or spec.get("nombre") or f"gen_{h}", spec.get("simbolo", "NQ"), spec.get("tf"), origen,
               reg.ahora(), json.dumps(dict(spec, nombre=nombre or spec.get("nombre") or f"gen_{h}"), ensure_ascii=False),
               json.dumps(_resumen(R), default=float)))
    c.commit()
    return True


def importar_todo(c, log=print):
    """Trae a la biblioteca todo lo aprobado que ya existe: las búsquedas guardadas y el registro."""
    conectar(c)
    n = 0
    for e in reg.todas(c):
        R = json.loads(e["validacion"]) if e["validacion"] else None
        n += agregar(c, json.loads(e["spec"]), R, origen=e["origen"] or "registro", nombre=e["nombre"])
    for d in sorted(RESULTS_DIR.glob("busqueda_*")):
        for p in sorted(d.glob("gen_*_informe.json")):
            sp = p.with_name(p.name.replace("_informe", ""))
            if not sp.exists():
                continue
            try:
                R = json.loads(p.read_text(encoding="utf-8"))
                if not R.get("aprobada", True):
                    continue
                n += agregar(c, json.loads(sp.read_text(encoding="utf-8")), R, origen=f"búsqueda {d.name}")
            except Exception as ex:
                log(f"  biblioteca: no se pudo leer {p.name} ({ex})")
    log(f"biblioteca: {n} estrategias nuevas importadas")
    return n


# ---------------------------------------------------------------- puntajes por uso
def _rapido(o):
    s = o.get("ses_pasar_med")
    if s is None or (isinstance(s, float) and math.isnan(s)) or s <= 0:
        return 0.0
    return float(o["pasa_pct"]) * min(1.0, SES_RAPIDO / s)


def _num(x, d=1):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), d)


def _por_firma(h, regla, K):
    from .prop.simulador import simular, caminos
    from .prop.adaptar import _rejilla, _ses
    from .prop import reglas as R
    L = _ses(regla)
    Ct = caminos(h.indices(*ENTRENO), K, L, seed=11)
    ci = h.indices(*CIEGO)
    Cc = caminos(ci, K, L, seed=12) if len(ci) > 20 else None
    base = dict(micros=h.lote["unidades"], stop_dia=0, meta_dia=0)
    out = dict(regla=regla["id"], firma=regla["firma"], programa=regla["programa"], mercado=regla["mercado"],
               no_verificado=len(R.avisos(regla)), precio=(regla.get("precio") or {}).get("evaluacion"))
    # evaluación: el manejo que pasa más rápido, sin mirar la fondeada
    solo_eval = {**regla, "fondeada": None}
    mejor, v = None, -1.0
    for g in _rejilla(regla, regla["fases"][0], False, h.lote):
        x = _rapido(simular(h, solo_eval, g, None, Ct))
        if x > v:
            mejor, v = g, x
    oe = simular(h, solo_eval, mejor, None, Ct)
    oc = simular(h, solo_eval, mejor, None, Cc) if Cc is not None else None
    out["evaluacion"] = dict(manejo=mejor, entreno=dict(pasa_pct=_num(oe["pasa_pct"]), ses=_num(oe["ses_pasar_med"], 0)),
                             pasa_pct=_num(oc["pasa_pct"]) if oc else None, ses=_num(oc["ses_pasar_med"], 0) if oc else None,
                             quema_pct=_num(oc["quema_eval_pct"]) if oc else None,
                             puntaje=_num(_rapido(oc), 1) if oc else None)
    # fondeada: el manejo que más cobra por cuenta fondeada
    if regla.get("fondeada"):
        solo_f = {**regla, "fases": [], "precio": None}
        mejor, v, prudente = None, -math.inf, False
        for g in _rejilla(regla, regla["fondeada"], True, h.lote):
            o = simular(h, solo_f, base, g, Ct)
            ok = (o.get("quema_fondeada_si_pasa_pct") or 0) <= QUEMA_MAX
            x = o["pagado_medio"]
            # primero las que respetan el límite de quema; entre ellas, la que más cobra
            if (ok and not prudente) or (ok == prudente and x > v):
                mejor, v, prudente = g, x, ok
        fc = simular(h, solo_f, base, mejor, Cc) if Cc is not None else None
        out["fondeada"] = dict(manejo=mejor, entreno_cobrado=_num(v, 0),
                               cobrado=_num(fc["pagado_medio"], 0) if fc else None,
                               cobra_pct=_num(fc.get("cobra_pct")) if fc else None,
                               retiros=_num(fc.get("pagos_si_pasa"), 2) if fc else None,
                               quema_pct=_num(fc.get("quema_fondeada_si_pasa_pct")) if fc else None,
                               puntaje=_num(fc["pagado_medio"], 0) if fc else None)
    return out


def puntuar(spec, conf, K=1000, log=print):
    from .prop.adaptar import historial_de, dinero_real
    from .prop.nocturno import reglas_aplicables
    from .prop import reglas as R
    h = historial_de(spec)
    capital = conf.get("prop", {}).get("capital_real", 10000)
    real = dinero_real(h, capital)
    dias = np.asarray(h.dias)
    pnl_d = np.array([h.pnl[h.d0[i]:h.d1[i]].sum() for i in range(len(dias))])
    m = dias >= CIEGO[0]
    from .metrics import anios_de
    anios = anios_de(dias[m]) if m.sum() > 30 else float("nan")
    anual_c = float(pnl_d[m].sum() / anios) if anios == anios and anios > 0 else None
    eq = np.cumsum(pnl_d[m]); dd_c = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min()) if m.any() else 0.0
    cap1 = real["capital_para_1_micro"]
    usos = dict(
        real=dict(capital_por_micro=_num(cap1, 0), anual_por_micro_entreno=_num(real["anual_por_micro"], 0),
                  anual_por_micro_ciego=_num(anual_c, 0), dd_ciego_por_micro=_num(dd_c, 0),
                  micros_con_capital=int(capital // cap1) if cap1 and cap1 > 0 else 0, capital=capital,
                  puntaje=_num(100 * anual_c / cap1, 1) if anual_c is not None and cap1 and cap1 > 0 else None),
        firmas=[])
    usos["hermanos"] = hermanos(spec)
    ids = reglas_aplicables(conf.get("prop", {}), spec.get("simbolo", "NQ"), spec)
    usos["firmas_con_error"] = []
    for i in ids:
        try:
            usos["firmas"].append(_por_firma(h, R.cargar(i), K))
        except Exception as ex:
            usos["firmas_con_error"].append(i)
            log(f"  biblioteca {spec.get('nombre')} / {i}: error {ex}")
    fe = [f for f in usos["firmas"] if (f.get("evaluacion") or {}).get("puntaje") is not None]
    ff = [f for f in usos["firmas"] if (f.get("fondeada") or {}).get("puntaje") is not None]
    be = max(fe, key=lambda f: f["evaluacion"]["puntaje"], default=None)
    bf = max(ff, key=lambda f: f["fondeada"]["puntaje"], default=None)
    usos["evaluacion"] = dict(puntaje=be["evaluacion"]["puntaje"], regla=be["regla"], firma=f"{be['firma']} {be['programa']}",
                              pasa_pct=be["evaluacion"]["pasa_pct"], ses=be["evaluacion"]["ses"]) if be else None
    usos["fondeada"] = dict(puntaje=bf["fondeada"]["puntaje"], regla=bf["regla"], firma=f"{bf['firma']} {bf['programa']}",
                            cobra_pct=bf["fondeada"]["cobra_pct"], quema_pct=bf["fondeada"]["quema_pct"]) if bf else None
    return usos, ids


def hermanos(spec):
    """La misma estrategia en los mercados hermanos de su clase (NQ, ES y YM; BTC y ETH; los pares de forex).
    Es evidencia extra que no hay que esperar: si la idea también gana en otro mercado, pesa más.
    Cuenta como hermano que aguanta el que tiene PF >= 1,05 en 2017-2023 y no pierde de 2024 en adelante."""
    from .config import CLASES, clase_de, STORE_DIR
    from .strategy import backtest
    from .validate import sesiones, recorte
    from .metrics import stats
    from . import profiles
    sym = spec.get("simbolo", "NQ")
    perfil = profiles.cargar("dinero_real")
    out = {}
    for otro in CLASES.get(clase_de(sym), []):
        if otro == sym or not (STORE_DIR / f"{otro}_M1.parquet").exists():
            continue
        try:
            tr = backtest(spec, simbolo=otro, perfil=perfil)
            a = stats(recorte(tr, *ENTRENO), sesiones(otro, *ENTRENO))
            b = stats(recorte(tr, *CIEGO), sesiones(otro, *CIEGO))
            ok = bool((a.get("pf") or 0) >= 1.05 and (b.get("neto") or 0) >= 0 and a.get("ops", 0) >= 30)
            out[otro] = dict(pf=_num(a.get("pf"), 2), pf_ciego=_num(b.get("pf"), 2), neto_ciego=_num(b.get("neto"), 0), aguanta=ok)
        except Exception:
            continue
    return out


def ops_semana(x):
    """Operaciones por semana de 2024 en adelante (lo que tarda en juntar evidencia en papel)."""
    import datetime as dt
    c = ((x.get("resumen") or {}).get("CIEGO") or {})
    anios = max((dt.date.today() - dt.date(2024, 1, 1)).days / 365.25, 0.5)
    return float(c.get("ops") or 0) / (anios * 52)


def factor_frecuencia(x):
    """A igual calidad, más arriba la que opera más seguido: hasta +10 % con 5 o más operaciones por semana."""
    return 1.0 + 0.1 * min(ops_semana(x), 5.0) / 5.0


def factor_hermanos(usos):
    """+10 % al puntaje por cada mercado hermano que aguanta. No resta: una idea de un solo mercado vale."""
    h = (usos or {}).get("hermanos") or {}
    return 1.0 + 0.1 * sum(1 for v in h.values() if v.get("aguanta"))


def _firma_usos(spec, ids, conf):
    import hashlib
    from .prop import reglas as R
    t = json.dumps(dict(s={k: v for k, v in spec.items() if k != "nombre"}, r=[R.cargar(i).get("version") or R.cargar(i).get("verificado") for i in ids],
                        ids=ids, cap=conf.get("prop", {}).get("capital_real", 10000), v=4), sort_keys=True, default=str)
    return hashlib.md5(t.encode()).hexdigest()[:12]


def puntuar_pendientes(c, conf, limite=None, log=print):
    """Puntúa las que no tienen puntaje o cuyas reglas cambiaron. Devuelve cuántas se calcularon."""
    from .prop.nocturno import reglas_aplicables
    conectar(c)
    bc = conf.get("biblioteca", {})
    K = bc.get("caminos", 1000)
    limite = limite if limite is not None else bc.get("por_noche", 25)
    filas = c.execute("SELECT huella, nombre, spec, firma_usos, COALESCE(fallos, 0) FROM biblioteca ORDER BY fecha").fetchall()
    hechas = 0
    for h, nombre, sp, firma, fallos in filas:
        if hechas >= limite:
            break
        spec = json.loads(sp)
        ids = reglas_aplicables(conf.get("prop", {}), spec.get("simbolo", "NQ"), spec)
        f = _firma_usos(spec, ids, conf)
        if firma == f or firma == "fallo:" + f:
            continue
        # contador de intentos fallidos para esta misma firma (si la firma cambió, empieza de cero)
        previos = fallos if (firma or "").endswith(f) else 0
        t0 = time.time()
        hechas += 1   # un intento fallido también gasta tiempo de la noche
        try:
            usos, _ = puntuar(spec, conf, K, log)
        except Exception as ex:
            n = previos + 1
            sello = ("fallo:" + f) if n >= MAX_FALLOS else ("pendiente:" + f)
            c.execute("UPDATE biblioteca SET fallos=?, firma_usos=? WHERE huella=?", (n, sello, h)); c.commit()
            log(f"  biblioteca {nombre}: no se pudo puntuar ({ex}); intento {n} de {MAX_FALLOS}")
            continue
        if usos.get("firmas_con_error") and previos + 1 < MAX_FALLOS:
            # puntaje incompleto: se guarda, pero no se sella; se vuelve a intentar la próxima corrida
            sello, n = "pendiente:" + f, previos + 1
        else:
            sello, n = f, 0
        c.execute("UPDATE biblioteca SET usos=?, firma_usos=?, calculado=?, fallos=? WHERE huella=?",
                  (json.dumps(usos, default=float, ensure_ascii=False), sello, reg.ahora(), n, h))
        c.commit()
        log(f"  biblioteca {nombre}: puntuada en {time.time() - t0:.0f} s"
            + (f" ({len(usos['firmas_con_error'])} firmas con error, se reintenta)" if sello != f else ""))
    agrupar(c, conf, log)
    return hechas


# ---------------------------------------------------------------- familias
def agrupar(c, conf, log=print):
    """Familias por correlación diaria de 2017-2023 (unión de pares por encima del umbral)."""
    from .strategy import backtest
    from .metrics import diario_en
    from .validate import sesiones, recorte
    from . import profiles
    umbral = conf.get("diversidad", {}).get("correlacion_max", 0.6)
    filas = c.execute("SELECT huella, spec FROM biblioteca").fetchall()
    if not filas:
        return {}
    # las familias solo cambian si cambia la biblioteca, las activas o los puntajes: si nada cambió desde la
    # última vez no se vuelve a simular toda la biblioteca (antes pasaba en cada corrida, también a mediodía)
    import hashlib
    from .engine import MOTOR
    firma = hashlib.md5(json.dumps(dict(
        h=sorted(r[0] for r in filas), act=sorted(e["nombre"] for e in reg.activas(c)), u=umbral, m=MOTOR,
        p=sorted((r[0], r[1]) for r in c.execute("SELECT huella, usos FROM biblioteca"))), sort_keys=True, default=str).encode()).hexdigest()
    if reg._meta(c, "agrupar_firma") == firma and not c.execute("SELECT 1 FROM biblioteca WHERE familia IS NULL").fetchone():
        log(f"biblioteca: {len(filas)} estrategias, familias sin cambios")
        return {h: f for h, f in c.execute("SELECT huella, familia FROM biblioteca")}
    perfil = profiles.cargar("dinero_real")
    dias = sesiones("NQ", *ENTRENO)
    hs, M = [], []
    for h, sp in filas:
        try:
            tr = recorte(backtest(json.loads(sp), perfil=perfil), *ENTRENO)
            M.append(diario_en(tr, dias).values); hs.append(h)
        except Exception as ex:
            log(f"  biblioteca: {h} no se pudo simular para agrupar ({ex})")
    M = np.array(M)
    with np.errstate(invalid="ignore", divide="ignore"):
        C = np.nan_to_num(np.corrcoef(M))
    # orden de liderazgo: primero las del registro (activas), luego por puntaje de capital propio
    info = {r[0]: (r[1], json.loads(r[2]) if r[2] else {}) for r in c.execute("SELECT huella, nombre, usos FROM biblioteca")}
    activas = {e["nombre"] for e in reg.activas(c)}
    def clave(i):
        nom, u = info.get(hs[i], ("", {}))
        pr = ((u or {}).get("real") or {}).get("puntaje")
        return (nom not in activas, -(pr if pr is not None else -1e9))
    orden = sorted(range(len(hs)), key=clave)
    lideres = []; fam_i = {}
    for i in orden:
        for k, l in enumerate(lideres):
            if C[i, l] > umbral:
                fam_i[i] = k; break
        else:
            fam_i[i] = len(lideres); lideres.append(i)
    grupos = {}
    for i, k in fam_i.items():
        grupos.setdefault(k, []).append(hs[i])
    fam = {}
    for k, miembros in grupos.items():
        for h in miembros:
            fam[h] = f"F{k + 1:02d}"
            c.execute("UPDATE biblioteca SET familia=? WHERE huella=?", (f"F{k + 1:02d}", h))
    c.commit()
    reg._poner_meta(c, "agrupar_firma", firma)
    log(f"biblioteca: {len(hs)} estrategias en {len(grupos)} familias")
    return fam


# ---------------------------------------------------------------- lectura y rankings
def listar(c):
    conectar(c)
    act = {e["nombre"]: e["estado"] for e in reg.todas(c)}
    out = []
    for r in c.execute("SELECT huella, nombre, simbolo, tf, origen, fecha, spec, resumen, usos, calculado, familia FROM biblioteca").fetchall():
        spec = json.loads(r[6])
        out.append(dict(huella=r[0], nombre=r[1], simbolo=r[2], tf=r[3], origen=r[4], fecha=r[5], spec=spec,
                        resumen=json.loads(r[7] or "{}"), usos=json.loads(r[8]) if r[8] else None, calculado=r[9],
                        familia=r[10], estado=act.get(r[1], "en biblioteca"), lados=spec.get("lados")))
    return out


def rankings(items):
    """Para cada uso: lista ordenada y marca de representante (la mejor de su familia en ese uso)."""
    def p_real(x): return ((x["usos"] or {}).get("real") or {}).get("puntaje")
    def p_eval(x): return ((x["usos"] or {}).get("evaluacion") or {}).get("puntaje")
    def p_fond(x): return ((x["usos"] or {}).get("fondeada") or {}).get("puntaje")
    out = {}
    for uso, f in (("real", p_real), ("evaluacion", p_eval), ("fondeada", p_fond)):
        # el orden premia a las que también ganan en mercados hermanos; el puntaje mostrado no cambia
        con = sorted([x for x in items if f(x) is not None],
                     key=lambda x: -f(x) * factor_hermanos(x["usos"]) * factor_frecuencia(x))
        vistas = set(); filas = []
        for pos, x in enumerate(con, 1):
            rep = x["familia"] not in vistas
            vistas.add(x["familia"])
            filas.append(dict(huella=x["huella"], puesto=pos, puntaje=f(x), representante=rep,
                              factor_hermanos=factor_hermanos(x["usos"]), factor_frecuencia=round(factor_frecuencia(x), 3),
                              ops_semana=round(ops_semana(x), 2)))
        out[uso] = filas
    return out


def _informe(x):
    """El examen completo guardado por la búsqueda que la encontró (para no repetirlo)."""
    o = x.get("origen") or ""
    if o.startswith("búsqueda "):
        p = RESULTS_DIR / o.split(" ", 1)[1] / f"{x['nombre']}_informe.json"
        if p.exists():
            try:
                R = json.loads(p.read_text(encoding="utf-8"))
                return {k: R[k] for k in ("IS", "OOS", "CIEGO", "pruebas", "temporalidades", "embudo_basico", "robusta",
                                          "multimercado", "sharpe_deflactado", "mc_dias", "base_siempre", "walk_forward",
                                          "vecinos", "costos_x2", "mc_precios", "mc_saltar", "por_anio") if k in R}
            except Exception:
                pass
    return None


def corr_max(d, series):
    """Correlación máxima con las series dadas. Una serie sin varianza da NaN, y max() con NaN puede
    devolver NaN y dejar pasar una muy correlacionada: se ignoran los NaN (np.nanmax)."""
    if not series:
        return 0.0
    with np.errstate(invalid="ignore", divide="ignore"):
        cs = [float(np.corrcoef(np.asarray(d), np.asarray(p))[0, 1]) for p in series]
    cs = [x for x in cs if np.isfinite(x)]
    return float(np.max(cs)) if cs else 0.0


USOS = ("real", "evaluacion", "fondeada")
NOMBRE_USO = {"real": "capital propio", "evaluacion": "evaluación", "fondeada": "cuenta fondeada"}


def candidatas_papel(c, conf, log=print):
    """Llena el papel hasta 'max_candidatas' con diversidad: por turnos entre los tres usos, la mejor de cada
    familia que todavía no está en papel; se salta la que se parece demasiado a una que ya está."""
    from .strategy import backtest
    from .metrics import diario_en
    from .validate import sesiones, recorte
    from .trabajador import dar_alta, ultimo_tday
    from . import profiles
    pc = conf.get("papel", {})
    tope = int(pc.get("max_candidatas", 25))
    umbral = conf.get("diversidad", {}).get("correlacion_max", 0.6)
    from .gestion import paralelas
    act = reg.activas(c)
    tope += len(paralelas([dict(json.loads(e["spec"]), nombre=e["nombre"]) for e in act]))   # no ocupan lugar
    if len(act) >= tope:
        return []
    perfil = profiles.cargar(conf["perfil"])
    hasta = ultimo_tday()
    dias = sesiones("NQ", 20170101, hasta)
    en_registro = {r[0] for r in c.execute("SELECT nombre FROM estrategias")} | \
                  {r[0] for r in c.execute("SELECT huella FROM estrategias") if r[0]}
    serie = lambda spec: diario_en(recorte(backtest(spec, perfil=perfil), 20170101, hasta), dias).values
    pnl = [serie(json.loads(e["spec"])) for e in act]
    items = listar(c); idx = {x["huella"]: x for x in items}
    rk = rankings(items)
    colas = {u: [f for f in rk.get(u, []) if f["representante"]] for u in USOS}
    nuevas = []
    while len(act) + len(nuevas) < tope and any(colas.values()):
        for u in USOS:
            if len(act) + len(nuevas) >= tope:
                break
            while colas[u]:
                f = colas[u].pop(0)
                x = idx[f["huella"]]
                if x["huella"] in en_registro or x["nombre"] in en_registro:
                    continue
                spec = dict(x["spec"]); spec["nombre"] = x["nombre"]
                if (x["resumen"] or {}).get("CIEGO", {}).get("neto", 0) <= 0:   # el filtro barato, antes del backtest
                    continue
                d = serie(spec)
                corr = corr_max(d, pnl)
                if corr > umbral:
                    continue
                eid = dar_alta(c, spec, f"biblioteca: la mejor de la familia {x['familia']} para {NOMBRE_USO[u]}",
                               conf["perfil"], ultimo_tday(spec.get("simbolo", "NQ")) + 1, validacion=_informe(x))
                if eid:
                    pnl.append(d); en_registro.add(x["huella"]); en_registro.add(x["nombre"])
                    nuevas.append(x["nombre"])
                    log(f"  papel: entra {x['nombre']} (familia {x['familia']}, {NOMBRE_USO[u]}, correlación máx. {corr:.2f})")
                break
    return nuevas


def paso_biblioteca(c, conf, aprobadas=(), origen="", log=print):
    bc = conf.get("biblioteca", {})
    if not bc.get("activo", True):
        return None
    conectar(c)
    nuevas = 0
    if not c.execute("SELECT 1 FROM biblioteca LIMIT 1").fetchone():
        nuevas += importar_todo(c, log)
    for spec, R in aprobadas:
        nuevas += agregar(c, spec, R, origen)
    hechas = puntuar_pendientes(c, conf, log=log)
    total = c.execute("SELECT COUNT(*) FROM biblioteca").fetchone()[0]
    al_papel = []
    if bc.get("llenar_papel", True):
        try:
            al_papel = candidatas_papel(c, conf, log)
        except Exception as e:
            log(f"biblioteca: no se pudo llenar el papel ({e})")
    log(f"biblioteca: {total} estrategias, {nuevas} nuevas hoy, {hechas} puntuadas, {len(al_papel)} al papel")
    return dict(total=total, nuevas=nuevas, puntuadas=hechas, al_papel=al_papel)


if __name__ == "__main__":
    import argparse
    from .trabajador import cfg
    ap = argparse.ArgumentParser()
    ap.add_argument("--importar", action="store_true")
    ap.add_argument("--limite", type=int, default=None)
    ap.add_argument("--ranking", action="store_true")
    a = ap.parse_args()
    conf = cfg(); c = conectar()
    if a.importar:
        importar_todo(c)
    if a.limite != 0:
        puntuar_pendientes(c, conf, limite=a.limite)
    if a.ranking:
        it = listar(c); idx = {x["huella"]: x for x in it}
        for uso, filas in rankings(it).items():
            print(f"\n== {uso}")
            for f in filas[:12]:
                x = idx[f["huella"]]
                print(f"{f['puesto']:>3} {'*' if f['representante'] else ' '} {x['nombre']:<28} {x['simbolo']} {x['tf']} fam {x['familia']}  puntaje {f['puntaje']}  {json.dumps(x['usos'].get(uso if uso != 'real' else 'real'), ensure_ascii=False, default=str)[:160]}")
