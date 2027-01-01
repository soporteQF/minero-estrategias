"""Carteras por uso: combinaciones de estrategias que se mueven distinto.

Candidatas: las confirmadas; mientras haya pocas, también las que están en papel (incubando o vivas). Se arma
con búsqueda codiciosa sobre 2017-2023: se parte de la mejor y se agrega la que más mejora la combinación,
siempre que su correlación diaria con cada una ya elegida sea menor que 'correlacion_max' (0,5). Hasta 4
estrategias, 1 micro cada una. 2024 en adelante se mide al final, nunca se usa para elegir.

- capital propio: mejora el Sharpe de la suma.
- evaluación: mejora la probabilidad de pasar rápido en la firma donde mejor le va a la primera.
- fondeada: mejora lo cobrado por cuenta fondeada en esa firma (con quema de cuentas de 50 % o menos).
"""
import json

import numpy as np
import pandas as pd

from . import registro as reg, profiles
from .config import RESULTS_DIR

ARCHIVO = RESULTS_DIR / "carteras.json"
ENTRENO = (20170101, 20231231)
CIEGO = (20240101, 20991231)


def _sharpe(x):
    sd = x.std()
    return float(x.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def _resumen_real(d, capital):
    from .metrics import anios_de
    x = d.values
    eq = np.cumsum(x); dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min()) if len(x) else 0.0
    anios = anios_de(d.index.values) if len(x) > 30 else float("nan")
    return dict(sharpe=round(_sharpe(d), 2), anual=round(float(x.sum() / anios), 0) if anios == anios else None,
                dd=round(dd, 0))


def candidatas(c, conf):
    todas = reg.todas(c)
    conf_ = [e for e in todas if e["estado"] == "confirmada"]
    def en_alerta(e):
        try:
            return json.loads(e["evidencia"] or "{}").get("banda") in ("alerta", "retirada")
        except Exception:
            return False
    # las que están en alerta en papel no entran a ninguna cartera hasta que se aclare
    papel = [e for e in todas if e["estado"] in ("incubando", "viva") and not en_alerta(e)]
    conf_ = [e for e in conf_ if not en_alerta(e)]
    base = conf_ if len(conf_) >= 3 else conf_ + papel
    return base, len(conf_)


def paso_cartera(c, conf, log=print):
    from .strategy import backtest
    from .metrics import diario_en
    from .validate import sesiones, recorte
    from .prop.adaptar import historial_de, dinero_real
    from .prop.simulador import Historial
    from .prop import reglas as R
    from .biblioteca import _por_firma
    pc = conf.get("cartera", {})
    umbral = pc.get("correlacion_max", 0.5); maximo = pc.get("max_estrategias", 4); K = pc.get("caminos", 600)
    base, n_conf = candidatas(c, conf)
    if len(base) < 2:
        log("carteras: hacen falta al menos 2 estrategias en papel")
        return None
    perfil = profiles.cargar("dinero_real")
    dias = sesiones("NQ", 20170101, 20991231)
    info = {}
    for e in base:
        spec = json.loads(e["spec"])
        tr = backtest(spec, perfil=perfil)
        info[e["nombre"]] = dict(spec=spec, tr=tr, d=diario_en(recorte(tr, 20170101, 20991231), dias), estado=e["estado"])
    nombres = list(info)
    E = lambda d: d[(d.index >= ENTRENO[0]) & (d.index <= ENTRENO[1])]
    Cc = lambda d: d[d.index >= CIEGO[0]]
    M = pd.DataFrame({n: E(info[n]["d"]) for n in nombres})
    corr = M.corr().fillna(0)

    def puede(sel, n):
        return n not in sel and all(corr.loc[n, s] < umbral for s in sel)

    def greedy(score):
        cand = sorted(nombres, key=lambda n: -score([n]))
        sel = [cand[0]]; mejor = score(sel)
        while len(sel) < maximo:
            opciones = [(score(sel + [n]), n) for n in nombres if puede(sel, n)]
            if not opciones:
                break
            v, n = max(opciones)
            if v <= mejor * 1.01:
                break
            sel.append(n); mejor = v
        return sel, mejor

    suma = lambda sel: sum(info[n]["d"] for n in sel)

    def hist(sel):
        """Historial de la cartera con la comisión y el valor del punto de cada mercado (antes los de NQ para
        todas), y cada operación en la sesión de NQ que la contiene (cripto opera los fines de semana)."""
        from .prop.adaptar import comision_de
        partes = []
        for n in sel:
            tr = info[n]["tr"].copy()
            sym = info[n]["spec"].get("simbolo", "NQ")
            if "pv_ref" not in tr:      # con gestión (varias partes) el motor ya trae las dos columnas
                com = comision_de(sym, perfil)
                den = tr["dir"] * (tr["px_sal"] - tr["px_ent"]) / tr["px_ent"]
                ok = den.abs() > 1e-9
                tr["comm"] = com
                tr["pv_ref"] = float(np.median(((tr["pnl"] + com) / den)[ok])) if ok.any() else 0.0
            i = np.searchsorted(dias, tr["tday"].to_numpy(), "left")
            tr = tr[i < len(dias)].assign(tday=dias[i[i < len(dias)]], sym=sym)
            partes.append(tr)
        t = pd.concat(partes, ignore_index=True)
        if len(sel) > 1:
            # las que están abiertas a la vez pasan juntas, con el flotante de todas en cada minuto
            from .prop.simultaneas import juntar
            from .data.store import m1
            t = juntar(t, {s: m1(s)[["ts", "h", "l"]] for s in t["sym"].unique()})
        return Historial(t, dias)
    out = dict(calculado=reg.ahora(), confirmadas=n_conf, candidatas=len(nombres),
               nota=("solo con confirmadas" if n_conf >= 3 else "con las que están en papel, mientras se confirman"),
               carteras=[])
    # capital propio
    sel, _ = greedy(lambda s: _sharpe(E(suma(s))))
    tot = suma(sel)
    capital = conf.get("prop", {}).get("capital_real", 10000)
    h = hist(sel)
    real = dinero_real(h, capital)
    out["carteras"].append(dict(uso="real", estrategias=sel,
                                entreno=_resumen_real(E(tot), capital), ciego=_resumen_real(Cc(tot), capital),
                                capital_para_1_micro=round(real["capital_para_1_micro"]),
                                sola=[dict(nombre=n, entreno=_resumen_real(E(info[n]["d"]), capital),
                                           ciego=_resumen_real(Cc(info[n]["d"]), capital)) for n in sel],
                                correlacion_max=round(float(max([corr.loc[a, b] for a in sel for b in sel if a != b] or [0])), 2)))
    log(f"  cartera capital propio: {', '.join(sel)}")
    # evaluación y fondeada: en la firma donde mejor le va a la mejor estrategia sola
    from .prop.nocturno import reglas_aplicables
    sirve = {n: set(reglas_aplicables(conf.get("prop", {}), info[n]["spec"].get("simbolo", "NQ"), info[n]["spec"])) for n in nombres}
    reglas = {i: R.cargar(i) for i in sorted(set().union(*sirve.values()))}
    cache = {}

    def firma_eval(sel, regla, uso):
        k = (tuple(sorted(sel)), regla["id"], uso)
        if k not in cache:
            r = _por_firma(hist(sel), regla, K)
            cache[k] = r
        return cache[k]

    for uso in ("evaluacion", "fondeada"):
        mejor_r, mejor_v, mejor_n = None, -1, None
        for n in nombres:
            for i, rg in reglas.items():
                if i not in sirve[n] or (uso == "fondeada" and not rg.get("fondeada")):
                    continue
                r = firma_eval([n], rg, uso)
                v = ((r.get(uso) or {}).get("entreno_cobrado") if uso == "fondeada" else (r.get(uso) or {}).get("entreno", {}).get("pasa_pct")) or -1
                if v > mejor_v:
                    mejor_r, mejor_v, mejor_n = rg, v, n
        if mejor_r is None:
            continue
        rg = mejor_r

        def score(sel):
            r = firma_eval(sel, rg, uso)
            if uso == "fondeada":
                return (r.get("fondeada") or {}).get("entreno_cobrado") or 0
            ev = (r.get("evaluacion") or {}).get("entreno", {})
            s = ev.get("ses") or 999
            return (ev.get("pasa_pct") or 0) * min(1.0, 20 / max(s, 1))
        sel = [mejor_n]; v0 = score(sel)
        while len(sel) < min(3, maximo):
            # solo mercados que esa cuenta permite (una cuenta de futuros no opera cripto)
            ops = [(score(sel + [n]), n) for n in nombres if puede(sel, n) and rg["id"] in sirve[n]]
            if not ops:
                break
            v, n = max(ops)
            if v <= v0 * 1.01:
                break
            sel.append(n); v0 = v
        r = firma_eval(sel, rg, uso); r1 = firma_eval([mejor_n], rg, uso)
        out["carteras"].append(dict(uso=uso, estrategias=sel, regla=rg["id"], firma=(rg["programa"] if rg["programa"].lower().startswith(rg["firma"].lower()) else f"{rg['firma']} {rg['programa']}"),
                                    combinada=r.get(uso), mejor_sola=dict(nombre=mejor_n, resultado=r1.get(uso)),
                                    correlacion_max=round(float(max([corr.loc[a, b] for a in sel for b in sel if a != b] or [0])), 2)))
        log(f"  cartera {uso}: {', '.join(sel)} en {rg['id']}")
    # ¿cada cartera se comporta en papel como prometía? (misma prueba que cada estrategia, con todas juntas)
    from .papel import consistencia_cartera
    por_nombre = {e["nombre"]: e for e in reg.todas(c)}
    for k in out["carteras"]:
        miembros = []
        for n in k["estrategias"]:
            e = por_nombre.get(n)
            if not e or not e["banda"]:
                continue
            ex = (json.loads(e["banda"]) or {}).get("esperado")
            if not ex:
                continue
            dias = [(int(r["tday"]), float(r["pnl"]), int(r["ops"])) for r in reg.papel(c, e["id"])]
            miembros.append((dias, ex))
        if miembros:
            k["consistencia"] = cc = consistencia_cartera(miembros, len(out["carteras"]), conf.get("papel", {}))
            # una pieza en alerta o retirada frena a toda la cartera: no sube de etapa hasta que se aclare
            malas = [n for n in k["estrategias"] if por_nombre.get(n) and (por_nombre[n]["estado"] == "retirada" or
                     (json.loads(por_nombre[n]["evidencia"] or "{}").get("banda") in ("alerta", "retirada")))]
            if malas and cc.get("etapa", 0) >= 3:
                cc["etapa"] = 2; cc["etapa_txt"] = "Papel"; cc["decision"] = None
                cc["frenada_por"] = malas
            # y cada pieza tiene que haber operado algo en papel: si no, la cartera solo repetiría lo de otra
            cortas = [n for n in k["estrategias"] if por_nombre.get(n) and
                      sum(int(r["ops"]) for r in reg.papel(c, por_nombre[n]["id"])) < 5]
            if cortas and cc.get("etapa", 0) >= 3:
                cc["etapa"] = 2; cc["etapa_txt"] = "Papel"; cc["decision"] = None
            cc["sin_papel"] = cortas
            # cuánto falta: 30 operaciones entre todas y al menos 5 de cada una
            faltas = [cc.get("sesiones_para_etapa3") or 0]
            for n in cortas:
                ex = (json.loads(por_nombre[n]["banda"] or "{}") or {}).get("esperado") or {}
                hechas = sum(int(r["ops"]) for r in reg.papel(c, por_nombre[n]["id"]))
                if ex.get("ops_ses"):
                    faltas.append(int(np.ceil((5 - hechas) / ex["ops_ses"])))
            cc["sesiones_para_etapa3"] = max(faltas) if cc.get("etapa", 0) < 3 else 0
            log(f"  cartera {k['uso']}: {k['consistencia']['ops']} operaciones en papel, etapa {k['consistencia']['etapa']}")
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    return out


def cargar():
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return None
