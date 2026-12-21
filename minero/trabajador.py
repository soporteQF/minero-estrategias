"""El trabajador: un ciclo que se corre una vez por noche (después del cierre de Nueva York).

  1. Actualiza los datos.
  2. Sigue en papel cada estrategia activa y la compara con su banda esperada:
     retira las que se deterioran y pasa a "viva" las que superan la incubación.
  3. Busca estrategias nuevas (poco cada noche, más el día semanal), sembrando la evolución con las
     estrategias activas. Solo entran las que pasan todo el examen y no se parecen a las que ya hay.
  2b. Cruza cada estrategia activa con las reglas de cada prop firm (50K) y con dinero real.
  3b. Modo afinar (minero.json "afinar"): una tanda más de variantes alrededor de la estrategia que toca
     en la cola, hasta dejar UNA versión final; luego pasa a la siguiente.
  4. Escribe el resumen del día (resultados/diario/AAAA-MM-DD.md y ULTIMO.md).

No usa IA salvo que la actives en minero.json (y aun así solo para comentar el resumen).

Uso:
  python -m minero.trabajador                    # ciclo completo
  python -m minero.trabajador --sin-busqueda      # solo datos y papel
  python -m minero.trabajador alta strategies/x.json --desde 20261009
  python -m minero.trabajador estado
"""
import argparse
import json
import sys
import time
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from .config import DATA_DIR, RESULTS_DIR
from . import registro as reg
from . import profiles
from .ia import comentar

warnings.filterwarnings("ignore")
RAIZ = Path(__file__).resolve().parent.parent


def cfg():
    import os
    c = json.loads((RAIZ / "minero.json").read_text())
    if os.environ.get("MINERO_PROCESOS"):
        c["busqueda"]["procesos"] = int(os.environ["MINERO_PROCESOS"])
    return c


def ultimo_tday(sym="NQ"):
    from .data.store import m1
    return int(m1(sym)["tday"].max())


def dar_alta(c, spec, origen, perfil_nombre, desde, validacion=None):
    from .papel import banda_de
    perfil = profiles.cargar(perfil_nombre)
    b = banda_de(spec, perfil, desde - 1)
    from .generator import huella
    return reg.alta(c, spec, origen, perfil_nombre, desde, validacion=validacion, banda=b, huella=huella(spec))


def paso_papel(c, conf, log):
    from .papel import seguir, diagnostico
    filas = []
    for e in reg.activas(c):
        spec = json.loads(e["spec"]); perfil = profiles.cargar(e["perfil"])
        dias, _ = seguir(spec, perfil, e["alta_tday"])
        reg.guardar_papel(c, e["id"], dias)
        b = json.loads(e["banda"])
        nuevo, txt = diagnostico(dias, b, conf["papel"]["min_sesiones_retiro"], conf["papel"]["sesiones_para_viva"])
        estado = e["estado"]
        if nuevo == "alerta":
            log(f"  {e['nombre']}: {txt}")
        if nuevo == "retirada" or (nuevo == "viva" and estado == "incubando"):
            reg.cambiar_estado(c, e["id"], nuevo, txt)
            log(f"  {e['nombre']}: {estado} -> {nuevo}. {txt}")
            estado = nuevo
        acum = sum(p for _, p, _ in dias)
        filas.append(dict(nombre=e["nombre"], estado=estado, sesiones=len(dias), ops=sum(o for _, _, o in dias),
                          acumulado=round(acum), detalle=txt))
    return filas


def paso_busqueda(c, conf, log, semanal):
    from .pipeline import correr
    from .strategy import backtest
    from .metrics import diario_en
    from .validate import sesiones, recorte
    b = conf["busqueda"]; p = b["semanal"] if semanal else b["cada_noche"]
    # el mercado de cada noche rota según minero.json -> busqueda -> simbolos
    from .config import STORE_DIR
    rot = [x for x in (b.get("simbolos") or ["NQ"]) if (STORE_DIR / f"{x}_M1.parquet").exists()] or ["NQ"]
    hoy = time.localtime()
    sym = rot[(hoy.tm_yday // 7 if semanal else hoy.tm_yday) % len(rot)]
    log(f"  mercado de esta búsqueda: {sym}")
    act = reg.activas(c)
    # las activas siembran la evolución, llevadas al mercado de hoy
    inicial = [dict(json.loads(e["spec"]), simbolo=sym) for e in act]
    semilla = int(time.strftime("%Y%m%d"))
    res, aprobadas, carpeta = correr(conf["perfil"], p["islas"], p["poblacion"], p["generaciones"], semilla,
                                     b["procesos"], b["max_examen"], sym=sym, inicial=inicial, tfs=tuple(b["tfs"]))
    hasta = ultimo_tday()
    perfil = profiles.cargar(conf["perfil"])
    dias = sesiones("NQ", 20170101, hasta)
    activos_pnl = [diario_en(recorte(backtest(json.loads(e["spec"]), perfil=perfil), 20170101, hasta), dias) for e in act]
    # toda aprobada queda en la biblioteca, se parezca o no a una activa; el parecido solo decide el papel
    try:
        from . import biblioteca
        nb = sum(biblioteca.agregar(c, spec, R, f"búsqueda {carpeta.name}") for spec, R in aprobadas)
        log(f"  {nb} aprobadas nuevas en la biblioteca")
    except Exception as e:
        log(f"  biblioteca: error al guardar ({e})")
    nuevas = []
    for spec, R in aprobadas:
        if len(reg.activas(c)) >= conf["max_activas"]:
            break
        d = diario_en(recorte(backtest(spec, perfil=perfil), 20170101, hasta), dias)
        corr = max([float(np.corrcoef(d.values, a.values)[0, 1]) for a in activos_pnl] or [0.0])
        if corr > conf["diversidad"]["correlacion_max"]:
            log(f"  {spec['nombre']} aprobada pero se parece a una activa (correlación {corr:.2f}); no entra")
            continue
        eid = dar_alta(c, spec, f"búsqueda {carpeta.name}", conf["perfil"], ultimo_tday(sym) + 1,
                       validacion={k: R[k] for k in ("IS", "OOS", "CIEGO", "pruebas", "temporalidades", "embudo_basico", "robusta") if k in R})
        if eid:
            activos_pnl.append(d); nuevas.append(spec["nombre"])
            log(f"  NUEVA en incubación: {spec['nombre']} (correlación máx. {corr:.2f})")
    return dict(evaluadas=res["evaluadas"], aprobadas=res["aprobadas"], nuevas=nuevas, pbo=res["pbo"], carpeta=str(carpeta))


def escribir_resumen(datos, papel, busqueda, conf, afin=None, bib=None):
    hoy = time.strftime("%Y-%m-%d")
    L = [f"# Resumen del minero, {hoy}", ""]
    L.append("## Datos")
    for d in datos:
        L.append(f"- {d['sym']}: {d['nuevas_barras']} barras nuevas, hasta {d['hasta']} ({d.get('fuente') or 'sin fuente'})")
    L += ["", "## Estrategias activas y retiradas hoy", "", "| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |",
          "| --- | --- | --- | --- | --- |"]
    for f in papel:
        L.append(f"| {f['nombre']} | {f['estado']} | {f['sesiones']} | {f['ops']} | {f['acumulado']} |")
    L += [""] + [f"- {f['nombre']}: {f['detalle']}" for f in papel]
    if busqueda:
        L += ["", "## Búsqueda", f"- Evaluadas {busqueda['evaluadas']}, aprobadas {busqueda['aprobadas']}, PBO del lote {busqueda['pbo']}",
              f"- Nuevas en incubación: {', '.join(busqueda['nuevas']) or 'ninguna'}"]
    if afin:
        f = afin.get("final") or {}
        L += ["", "## Afinado", f"- {afin['base']}: {afin['ensayos_total']} ensayos, {afin['estado']}",
              f"- Versión final: {f.get('huella') or 'todavía ninguna pasa las 16 pruebas'}"]
        if f.get("cambios"):
            L.append(f"- Cambios: {'; '.join(f['cambios'])}")
    if bib:
        L += ["", "## Biblioteca", f"- {bib['total']} estrategias guardadas, {bib['nuevas']} nuevas hoy, {bib['puntuadas']} puntuadas por uso"]
    texto = "\n".join(L)
    ia = comentar(texto, conf.get("ia"))
    if ia:
        texto += "\n\n## Comentario de la IA (opcional)\n\n" + ia
    carpeta = RESULTS_DIR / "diario"; carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{hoy}.md").write_text(texto)
    (carpeta / "ULTIMO.md").write_text(texto)
    return texto


def ciclo(sin_busqueda=False, forzar_semanal=False):
    conf = cfg()
    c = reg.conectar()
    inicio = reg.ahora()
    log_p = RESULTS_DIR / "trabajador.log"; log_p.parent.mkdir(parents=True, exist_ok=True)
    if log_p.exists() and log_p.stat().st_size > 2_000_000:   # que el registro no crezca sin fin
        log_p.write_text(log_p.read_text()[-500_000:])
    def log(m):
        linea = f"[{reg.ahora()}] {m}"
        print(linea, flush=True)
        with open(log_p, "a") as f:
            f.write(linea + "\n")
    log("== ciclo del trabajador ==")
    from .data.actualizar import actualizar
    datos = []
    from .config import clase_de
    from .data import mercados
    for sym in conf["datos"]["simbolos"]:
        try:
            if clase_de(sym) == "indices":
                r = actualizar(sym, conf["datos"]["fuentes"])
            else:
                r = mercados.actualizar(sym, log)
            datos.append(r)
            log(f"datos {sym}: +{r['nuevas_barras']} barras, hasta {r['hasta']}")
        except Exception as e:
            log(f"datos {sym}: error {e}")
    papel = paso_papel(c, conf, log)
    try:
        from .prop.nocturno import paso_prop
        log("reglas de fondeo")
        paso_prop(c, conf, log)
    except Exception as e:
        log(f"prop: error {e}")
    busq = None
    if not sin_busqueda:
        semanal = forzar_semanal or time.localtime().tm_wday == conf["busqueda"]["semanal"]["dia"]
        log(f"búsqueda {'semanal' if semanal else 'nocturna'}")
        busq = paso_busqueda(c, conf, log, semanal)
    afin = None
    if not sin_busqueda and conf.get("afinar", {}).get("activo"):
        try:
            from .afinar import paso_afinar
            log("afinar")
            afin = paso_afinar(conf, log)
        except Exception as e:
            log(f"afinar: error {e}")
    bib = None
    try:
        from .biblioteca import paso_biblioteca
        log("biblioteca")
        bib = paso_biblioteca(c, conf, log=log)
    except Exception as e:
        log(f"biblioteca: error {e}")
    texto = escribir_resumen(datos, papel, busq, conf, afin, bib)
    c.execute("INSERT INTO corridas (inicio, fin, resumen) VALUES (?,?,?)", (inicio, reg.ahora(), texto))
    c.commit()
    try:
        from .panel import exportar
        exportar(c, log)
    except Exception as e:
        log(f"panel: no se pudo exportar ({e})")
    log("== fin del ciclo ==")
    return texto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", nargs="?", default="ciclo", choices=["ciclo", "alta", "estado"])
    ap.add_argument("archivo", nargs="?")
    ap.add_argument("--desde", type=int, help="AAAAMMDD: desde qué sesión se sigue en papel")
    ap.add_argument("--perfil", default=None)
    ap.add_argument("--sin-busqueda", action="store_true")
    ap.add_argument("--semanal", action="store_true")
    a = ap.parse_args()
    if a.accion == "alta":
        c = reg.conectar()
        spec = json.loads(Path(a.archivo).read_text())
        eid = dar_alta(c, spec, "manual", a.perfil or cfg()["perfil"], a.desde or ultimo_tday() + 1)
        print("alta" if eid else "ya existía", spec["nombre"])
    elif a.accion == "estado":
        c = reg.conectar()
        for e in reg.todas(c):
            p = reg.papel(c, e["id"])
            print(f"{e['nombre']:<30} {e['estado']:<10} papel desde {e['alta_tday']}: {len(p)} sesiones, "
                  f"{sum(x['pnl'] for x in p):.0f} USD  {e['nota'] or ''}")
    else:
        print(ciclo(a.sin_busqueda, a.semanal))


if __name__ == "__main__":
    main()
