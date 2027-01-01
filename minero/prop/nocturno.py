"""Paso nocturno de reglas de fondeo: cruza cada estrategia activa con las reglas de cada firma (50K)
y con dinero real, y deja el resultado en estado/resultados/prop/<estrategia>_valor.json.

Para no gastar minutos de más, una estrategia se recalcula solo si cambió su especificación, cambió
alguna regla (versión) o pasaron más de `recalcular_dias` días desde el último cálculo.
"""
import hashlib
import json
import time
from datetime import date, datetime, timezone
from ..config import RESULTS_DIR
from . import reglas as R
from .adaptar import historial_de, adaptar, dinero_real, informe_md

CARPETA = RESULTS_DIR / "prop"


def _firma(spec, ids):
    vers = {i: R.cargar(i).get("version", 1) for i in ids}
    t = json.dumps(dict(s={k: v for k, v in spec.items() if k not in ("nombre", "descripcion")}, r=vers), sort_keys=True)
    return hashlib.md5(t.encode()).hexdigest()[:12]


MAX_FALLOS = 3   # intentos con errores antes de dejar sellado un cálculo incompleto

# qué tipo de cuenta de fondeo sirve para cada clase de activo
MERCADOS_POR_CLASE = {"indices": ("futuros", "cfd"), "forex": ("cfd",), "cripto": ("perpetuos",)}


def permite_noche(regla):
    """La firma deja mantener posiciones de un día para otro (lo dicen sus notas verificadas)."""
    return any("se permite mantener de noche" in str(n).lower() for n in (regla.get("otras") or []) + (regla.get("notas") or []))


def reglas_aplicables(conf, sym="NQ", spec=None):
    """Las cuentas que sirven para el mercado. Una estrategia de varios días (spec con "dias") solo se cruza con
    las firmas que permiten mantener de noche: las demás obligan a cerrar antes del cierre del día."""
    from ..config import clase_de
    excl = set(conf.get("excluir_mercados", []))
    sirven = set(MERCADOS_POR_CLASE.get(clase_de(sym), ("futuros", "cfd"))) - excl
    ids = [i for i in R.lista() if R.cargar(i)["mercado"] in sirven]
    if spec and spec.get("dias"):
        ids = [i for i in ids if permite_noche(R.cargar(i))]
    return ids


def calcular(spec, nombre, conf, log=print, forzar=False):
    ids = reglas_aplicables(conf, spec.get("simbolo", "NQ"), spec)
    firma = _firma(spec, ids)
    p = CARPETA / f"{nombre}_valor.json"
    fallos_previos = 0
    if p.exists() and not forzar:
        try:
            v = json.loads(p.read_text(encoding="utf-8"))
            dias = (datetime.now(timezone.utc).date() - date.fromisoformat(v.get("fecha", "2000-01-01"))).days
            if v.get("firma") == firma and dias < conf.get("recalcular_dias", 6):
                return v, False
            if v.get("firma_pendiente") == firma:
                fallos_previos = int(v.get("fallos", 0))
        except Exception:
            pass
    t0 = time.time()
    h = historial_de(spec)
    res = []
    errores = []
    for i in ids:
        try:
            res.append(adaptar(h, R.cargar(i), K=conf.get("caminos", 1500)))
        except Exception as e:
            errores.append(i)
            log(f"  prop {nombre} / {i}: error {e}")
    real = dinero_real(h, conf.get("capital_real", 10000))
    v = dict(estrategia=f"{nombre}_valor", fecha=str(datetime.now(timezone.utc).date()), firma=firma, cuentas=res, dinero_real=real,
             calculado=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"))
    if errores:
        # con cuentas que fallaron no se sella la firma: se vuelve a calcular la próxima noche, hasta 3 veces
        v["fallos"] = fallos_previos + 1
        v["cuentas_con_error"] = errores
        if v["fallos"] < MAX_FALLOS:
            v["firma_pendiente"] = firma; v["firma"] = None
        else:
            log(f"  prop {nombre}: {len(errores)} cuentas siguen fallando tras {v['fallos']} intentos; se deja así hasta que cambie algo")
    CARPETA.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    (CARPETA / f"{nombre}_valor.md").write_text(informe_md(f"{nombre}_valor", res, real), encoding="utf-8")
    log(f"  prop {nombre}: {len(res)} cuentas en {time.time() - t0:.0f} s")
    return v, True


def paso_prop(c, conf, log=print):
    from .. import registro as reg
    pc = conf.get("prop", {})
    if not pc.get("activo", True):
        return None
    hechos = 0
    for e in reg.activas(c):
        try:
            _, nuevo = calcular(json.loads(e["spec"]), e["nombre"], pc, log)
            hechos += nuevo
        except Exception as ex:
            log(f"  prop {e['nombre']}: error {ex}")
    log(f"prop: {hechos} estrategias recalculadas")
    return hechos


def resumen_panel(nombre):
    """Lo que el panel necesita de cada cuenta, ya ordenado: primero las que tienen precio verificado y
    más dinero esperado por cuenta comprada (medido en 2017-2023; el ciego se muestra al lado)."""
    p = CARPETA / f"{nombre}_valor.json"
    if not p.exists():
        return None
    v = json.loads(p.read_text(encoding="utf-8"))
    filas = []
    for r in v.get("cuentas", []):
        regla = R.cargar(r["regla"]) if r["regla"] in R.lista() else {}
        def corto(o):
            if not o:
                return None
            return {k: o.get(k) for k in ("pasa_pct", "ses_pasar_med", "quema_eval_pct", "cobra_si_pasa_pct", "pagado_medio",
                                          "pagado_si_pasa", "costo_medio", "valor_esperado")}
        filas.append(dict(regla=r["regla"], firma=r["firma"], programa=r["programa"], mercado=r["mercado"],
                          precio=regla.get("precio"), eval=r["gestion_eval"], fondeada=r["gestion_fondeada"],
                          entreno=corto(r["entreno"]), ciego=corto(r.get("ciego")), sin_adaptar=corto(r.get("sin_adaptar_entreno")),
                          no_verificado=r.get("no_verificado", []), fuentes=[f.get("url") for f in regla.get("fuentes", [])][:3]))
    def clave(f):
        e = f["entreno"] or {}
        ve = e.get("valor_esperado")
        return (ve is not None, ve if ve is not None else (e.get("pagado_medio") or 0))
    filas.sort(key=clave, reverse=True)
    return dict(fecha=v.get("fecha"), cuentas=filas, dinero_real=v.get("dinero_real"))


if __name__ == "__main__":
    import argparse
    from .. import registro as reg
    from ..trabajador import cfg
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    conf = cfg()
    c = reg.conectar()
    for e in reg.activas(c):
        calcular(json.loads(e["spec"]), e["nombre"], conf.get("prop", {}), print, forzar=a.forzar)
