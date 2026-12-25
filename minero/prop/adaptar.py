"""Adapta una estrategia validada a cada tipo de cuenta.

Para cada regla de reglas/ busca, en la parte de entrenamiento del historial (2017-2023), el manejo que mejor
aprovecha la ventaja con esas reglas, por separado para la evaluación y para la cuenta fondeada:
  * micros por operación (respetando el máximo y el escalado de la firma),
  * stop diario propio (USD) y meta diaria propia (USD).
Criterio: en la fondeada, lo cobrado esperado; en la evaluación, P(pasar) x cobrado esperado - costo.
Luego mide el manejo elegido en el periodo ciego (2024-hoy), que nunca se usa para elegir.

Uso:
  python -m minero.prop.adaptar --estrategia strategies/ruptura_gap_ruido_M15.json [--reglas lucid_flex_50k ...]
"""
import argparse
import json
import math
from datetime import date
from pathlib import Path
import numpy as np

from . import reglas as R
from .simulador import Historial, caminos, simular
from ..config import RESULTS_DIR

ENTRENO = (20170101, 20231231)
CIEGO = (20240101, 20991231)
MICROS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60]


def historial_de(estrategia: dict) -> Historial:
    from ..strategy import backtest
    from ..validate import sesiones
    from .. import profiles
    from ..config import SPECS
    perfil = profiles.cargar("dinero_real")
    sym = estrategia.get("simbolo", "NQ")
    tr = backtest(estrategia, perfil=perfil)
    h = Historial(tr, sesiones(sym), comm=comision_de(sym, perfil))
    from ..gestion import lote
    h.lote = lote(estrategia)       # con parciales o sumas no se puede operar 1 solo micro
    return h


def comision_de(sym, perfil):
    """Comisión de ida y vuelta por unidad, como la usa el motor (strategy.preparar)."""
    from ..config import SPECS
    spec = SPECS[sym]
    if spec.get("clase", "indices") == "indices":
        return perfil.get("comision", spec["comm"])
    return spec["comm"] * perfil.get("comision", 1.5) / 1.5


def _rejilla(regla, fase, fondeada, lote=None):
    """Los tamaños a probar. "micros" son unidades del motor (el riesgo de 1 micro con entrada única); si la estrategia
    parte la posición, solo valen los múltiplos de su lote y se anota cuántos micros reales son."""
    cmax = fase.get("contratos_max_micro") or 60
    dd = fase["drawdown"]["monto"]
    lote = lote or dict(micros=1, micros_max=1, unidades=1.0)
    reales = {}
    if lote["micros_max"] == 1:
        ms = [m for m in MICROS if m <= cmax]
    else:
        ms = [k * lote["unidades"] for k in MICROS if k * lote["micros_max"] <= cmax] or [lote["unidades"]]
        reales = {k * lote["unidades"]: dict(micros_entrada=k * lote["micros"], micros_max=k * lote["micros_max"]) for k in MICROS}
    stops = [0] + [round(dd * x) for x in (0.2, 0.35, 0.5)]
    if fondeada:
        p = regla["fondeada"]["pago"]
        base = p.get("min_dia") or 150
        metas = [0, base, 2 * base, 4 * base]
    else:
        obj = fase["objetivo"]
        metas = [0] + [round(obj * x) for x in (0.2, 0.35, 0.5)]
        cons = fase.get("consistencia") or 0
        if cons:
            metas.append(round(obj * cons * 0.95))
    return [dict(micros=m, stop_dia=s, meta_dia=t, **reales.get(m, {})) for m in ms for s in stops for t in sorted(set(metas))]


def _ses(regla):
    return 120 * len(regla["fases"]) + 250


def _valor(o, F, objetivo):
    """valor: P(pasar) x cobrado esperado en fondeada - costo, por cuenta comprada.
    rapido: lo mismo dividido por las sesiones medias de cada intento (para rotar muchas cuentas)."""
    v = o["pasa_pct"] / 100 * F - (o["costo_medio"] or 0)
    if objetivo == "rapido":
        v /= max(o["ses_intento_med"], 1)
    return v


def adaptar(h: Historial, regla: dict, K=1500, seed=3, objetivo="valor"):
    L = _ses(regla)
    tr_pool = h.indices(*ENTRENO); ci_pool = h.indices(*CIEGO)
    Ct = caminos(tr_pool, K, L, seed=seed)
    base_eval = dict(micros=h.lote["unidades"], stop_dia=0, meta_dia=0)
    mejor_f, F = None, 0.0
    if regla.get("fondeada"):
        for g in _rejilla(regla, regla["fondeada"], True, h.lote):
            # la fondeada se mide sola: caminos que "pasan" en 0 sesiones (fase de evaluación vacía)
            o = simular(h, {**regla, "fases": [], "precio": None}, base_eval, g, Ct)
            if mejor_f is None or o["pagado_medio"] > F:
                mejor_f, F = g, o["pagado_medio"]
    mejor_e, V = None, -math.inf
    for g in _rejilla(regla, regla["fases"][0], False, h.lote):
        o = simular(h, regla, g, mejor_f, Ct) if mejor_f else simular(h, {**regla, "fondeada": None}, g, None, Ct)
        val = _valor(o, F, objetivo) if mejor_f else o["pasa_pct"] - 0.01 * (o["ses_pasar_med"] or 999)
        if val > V:
            mejor_e, V = g, val
    res = dict(objetivo=objetivo, regla=regla["id"], firma=regla["firma"], programa=regla["programa"], mercado=regla["mercado"],
               gestion_eval=mejor_e, gestion_fondeada=mejor_f,
               entreno=simular(h, regla, mejor_e, mejor_f, Ct),
               ciego=simular(h, regla, mejor_e, mejor_f, caminos(ci_pool, K, L, seed=seed + 1)) if len(ci_pool) > 20 else None,
               no_verificado=R.avisos(regla))
    # referencia: 1 micro sin manejo, para ver cuánto aporta adaptar
    res["sin_adaptar_entreno"] = simular(h, regla, base_eval, base_eval if mejor_f else None, Ct)
    return res


def dinero_real(h: Historial, capital=10000, K=2000, seed=5):
    """Cuenta propia: sin reglas de firma. Cuántos micros caben para que el peor drawdown del 95% de los
    caminos de un año no pase del 20% del capital."""
    pool = h.indices(*ENTRENO)
    C = caminos(pool, K, 252, seed=seed)
    d = np.array([h.pnl[h.d0[i]:h.d1[i]].sum() for i in range(len(h.dias))])
    x = d[C]
    eq = np.cumsum(x, 1)
    dd = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
    dd95 = float(np.percentile(dd, 95))
    anual = float(np.mean(eq[:, -1]))
    micros = int(0.20 * capital // dd95) if dd95 > 0 else 1
    u = h.lote["unidades"]
    if u != 1:
        micros = int(micros // u) * u
    return dict(capital=capital, anual_por_micro=anual, dd95_por_micro=dd95, micros_sugeridos=micros,
                capital_para_1_micro=dd95 / 0.20,
                anual_sugerido=anual * micros, dd95_sugerido=dd95 * micros)


def _f(x, d=0):
    return "s/d" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:,.{d}f}"


def informe_md(nombre, resultados, real):
    L = [f"# Estrategia {nombre} por tipo de cuenta ({date.today()})", "",
         "Tamaño estándar 50K. Manejo elegido en 2017-2023; las cifras 'ciego' son de 2024-hoy, nunca usadas para elegir.", "",
         "| Cuenta | Manejo eval (micros / stop / meta) | Pasa % (ciego) | Sesiones para pasar | Quema eval % | Manejo fondeada | Cobra % si pasa (ciego) | Cobrado medio por cuenta comprada (ciego) | Valor esperado con precio (ciego) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in resultados:
        c = r["ciego"] or r["entreno"]
        ge, gf = r["gestion_eval"], r["gestion_fondeada"]
        L.append(f"| {r['firma']} {r['programa']} | {ge['micros']} / {ge['stop_dia']} / {ge['meta_dia']} | "
                 f"{_f(c['pasa_pct'], 1)} | {_f(c['ses_pasar_med'])} | {_f(c['quema_eval_pct'], 1)} | "
                 f"{(str(gf['micros']) + ' / ' + str(gf['stop_dia']) + ' / ' + str(gf['meta_dia'])) if gf else 'no simulada'} | "
                 f"{_f(c.get('cobra_si_pasa_pct'), 1)} | {_f(c.get('pagado_medio'))} | {_f(c.get('valor_esperado'))} |")
    L += ["", f"Dinero real: 1 micro gana ~{real['anual_por_micro']:,.0f} USD/año esperados y el peor drawdown del 95% de los años es "
          f"~{real['dd95_por_micro']:,.0f} USD. Para que ese drawdown no pase del 20% del capital hacen falta "
          f"~{real['capital_para_1_micro']:,.0f} USD por micro (con {real['capital']:,.0f}: {real['micros_sugeridos']} micros).", "",
          "## Lo que no está verificado en cada regla", ""]
    for r in resultados:
        if r["no_verificado"]:
            L.append(f"**{r['firma']} {r['programa']}**")
            L += [f"- {a}" for a in r["no_verificado"]]
            L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--estrategia", required=True)
    ap.add_argument("--reglas", nargs="*")
    ap.add_argument("--caminos", type=int, default=1500)
    ap.add_argument("--capital", type=float, default=10000)
    ap.add_argument("--objetivo", choices=["valor", "rapido"], default="valor",
                    help="valor: más dinero por cuenta comprada; rapido: más dinero por sesión de evaluación (rotar cuentas)")
    ap.add_argument("--precio", nargs="*", default=[], help="precios que pagas, ej. lucid_flex_50k=95 (se usan si la regla no tiene uno verificado)")
    a = ap.parse_args()
    est = json.loads(Path(a.estrategia).read_text(encoding="utf-8"))
    h = historial_de(est)
    precios = {k: float(v) for k, v in (x.split("=") for x in a.precio)}
    ids = a.reglas or [i for i in R.lista() if R.cargar(i)["mercado"] != "perpetuos"]
    res = []
    for i in ids:
        regla = R.cargar(i)
        if i in precios and regla["precio"].get("evaluacion") is None:
            regla["precio"]["evaluacion"] = precios[i]
            regla.setdefault("no_verificado", []).append({"campo": "precio", "nota": f"se usó {precios[i]} indicado a mano"})
        print("->", i, flush=True)
        res.append(adaptar(h, regla, K=a.caminos, objetivo=a.objetivo))
    real = dinero_real(h, a.capital)
    out = RESULTS_DIR / "prop"
    out.mkdir(parents=True, exist_ok=True)
    nombre = est.get("nombre", Path(a.estrategia).stem)
    nombre = f"{nombre}_{a.objetivo}"
    (out / f"{nombre}.json").write_text(json.dumps(dict(estrategia=nombre, fecha=str(date.today()), cuentas=res, dinero_real=real),
                                                   ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    (out / f"{nombre}.md").write_text(informe_md(nombre, res, real), encoding="utf-8")
    print(informe_md(nombre, res, real))


if __name__ == "__main__":
    main()
