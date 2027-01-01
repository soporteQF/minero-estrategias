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
    c = json.loads((RAIZ / "minero.json").read_text(encoding="utf-8"))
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
    from .papel import expectativa
    b["esperado"] = expectativa(spec, perfil, desde)
    from .generator import huella
    return reg.alta(c, spec, origen, perfil_nombre, desde, validacion=validacion, banda=b, huella=huella(spec))


def paso_papel(c, conf, log, errores=None):
    """Papel de cada candidata y su etapa. La pregunta no es si gana desde cero, sino si se sigue comportando
    como la parte de su historial que no usó para crearse (ver papel.consistencia):
    incubando (menos de 30 operaciones), viva (30 o más, todavía sin consistencia suficiente), confirmada
    (consistente: lista para 1 micro o evaluación barata, o para escalar) o retirada (rota, o peor que el 1 %
    de los caminos simulados en acumulado o caída)."""
    pc = conf["papel"]
    act = reg.activas(c)
    from .gestion import paralelas
    otras = paralelas([dict(json.loads(e["spec"]), nombre=e["nombre"]) for e in act])
    n_cand = max(len(act) - len(otras), 5)   # el listón sube con las que corren a la vez (mínimo 5)
    filas = []
    for e in act:
        # una estrategia con un problema (datos de su mercado, spec rota) no tumba el papel de las demás
        try:
            fila = _papel_una(c, e, pc, n_cand, log)
        except Exception as ex:
            c.rollback()
            log(f"  {e['nombre']}: error en el papel, se salta esta noche ({type(ex).__name__}: {ex})")
            if errores is not None:
                errores.append(f"papel {e['nombre']}: {ex}")
            continue
        filas.append(fila)
    return filas


def _papel_una(c, e, pc, n_cand, log):
    from . import demo
    from .papel import seguir, diagnostico, expectativa, consistencia, texto_consistencia
    spec = json.loads(e["spec"]); perfil = profiles.cargar(e["perfil"])
    calculados, _ = seguir(spec, perfil, e["alta_tday"])
    reg.guardar_papel(c, e["id"], calculados)   # solo sesiones nuevas; lo ya guardado no cambia
    dias = [(r["tday"], r["pnl"], r["ops"]) for r in reg.papel(c, e["id"])]
    b = json.loads(e["banda"])
    if "mu_fuera" not in (b.get("esperado") or {}):   # lo que prometía la historia antes del alta (una vez)
        b["esperado"] = expectativa(spec, perfil, e["alta_tday"])
        c.execute("UPDATE estrategias SET banda=? WHERE id=?", (json.dumps(b), e["id"])); c.commit()
    sq = consistencia(dias, b["esperado"], n_cand, pc)
    nuevo, txt = diagnostico(dias, b, pc["min_sesiones_retiro"], pc["sesiones_para_viva"])
    sq["banda"] = nuevo or "normal"
    if nuevo == "alerta" and sq.get("decision") == "confirmar":   # la caída manda: no sube de etapa en alerta
        sq["decision"] = None; sq["etapa"] = 2; sq["etapa_txt"] = "Papel"
    # camino corto: pasó los años que nadie usó y no está en alerta -> demo de unos días en vez de meses de papel
    try:
        demo.aplicar(sq, e["nombre"], spec, perfil, b["esperado"], pc.get("ruta_corta"), en_alerta=nuevo in ("alerta", "retirada"))
    except Exception as ex:   # un archivo de demo mal escrito no tumba el papel
        log(f"  {e['nombre']}: no se pudo leer la demo ({type(ex).__name__}: {ex})")
    reg.guardar_evidencia(c, e["id"], sq)
    txt_sq = demo.texto(sq) if sq.get("ruta") == "corta" and sq.get("decision") == "confirmar" else texto_consistencia(sq)
    if sq.get("demo") and sq.get("decision") != "confirmar":
        txt_sq += ". " + demo.texto(sq)
    estado = e["estado"]
    destino = None
    minimo = pc.get("min_ops_confirmar", 30)
    if nuevo == "retirada":
        destino, motivo = "retirada", txt
    elif sq["decision"] == "retirar":
        destino, motivo = "retirada", txt_sq + ". " + txt
    elif sq["decision"] == "confirmar":
        destino, motivo = "confirmada", txt_sq + ". " + txt
    elif estado == "confirmada":
        destino, motivo = "viva", "deja de ser consistente con su historial: " + txt_sq + ". " + txt
    elif estado == "incubando" and sq["ops"] >= minimo:
        destino, motivo = "viva", f"{sq['ops']} operaciones en papel, todavía sin consistencia suficiente. " + txt_sq
    elif estado == "viva" and sq["ops"] < minimo:
        destino, motivo = "incubando", f"vuelve a incubando: hacen falta {minimo} operaciones en papel. " + txt_sq
    if nuevo == "alerta":
        log(f"  {e['nombre']}: {txt}")
    if destino and destino != estado:
        reg.cambiar_estado(c, e["id"], destino, motivo)
        log(f"  {e['nombre']}: {estado} -> {destino}. {motivo}")
        estado = destino
    acum = sum(p for _, p, _ in dias)
    return dict(nombre=e["nombre"], estado=estado, sesiones=len(dias), ops=sq["ops"],
                acumulado=round(acum), detalle=txt + " | " + txt_sq)


def paso_busqueda(c, conf, log, semanal, modo="nocturno"):
    from .pipeline import correr
    from .strategy import backtest
    from .metrics import diario_en
    from .validate import sesiones, recorte
    b = conf["busqueda"]; p = b["semanal"] if semanal else b["cada_noche"]
    # el mercado de cada noche rota según minero.json -> busqueda -> simbolos
    from .config import STORE_DIR
    rot = [x for x in (b.get("simbolos") or ["NQ"]) if (STORE_DIR / f"{x}_M1.parquet").exists()] or ["NQ"]
    hoy = time.gmtime()   # todo en UTC: tu PC (Lima) y GitHub Actions eligen igual
    # cuántas búsquedas ya hubo hoy: una corrida a mano del mismo día busca en el mercado siguiente y con
    # otra semilla, en vez de repetir la misma búsqueda (C6)
    m = 1 if modo == "mediodia" else 0     # la semilla termina en el modo: se cuentan solo las del mismo modo
    n_hoy = sum(1 for d in RESULTS_DIR.glob(f"busqueda_{time.strftime('%Y%m%d', hoy)}_*_s*")
                if d.name.rsplit("_s", 1)[1].isdigit() and int(d.name.rsplit("_s", 1)[1]) % 10 == m)
    # la corrida de mediodía busca en el mercado siguiente de la rotación, con otra semilla
    k = (hoy.tm_yday // 7) if semanal else (2 * hoy.tm_yday + (1 if modo == "mediodia" else 0))
    sym = rot[(k + n_hoy) % len(rot)]
    log(f"  mercado de esta búsqueda: {sym}")
    try:   # el generador favorece los bloques que aguantan el papel (con exploración mínima)
        from .aprendizaje import aplicar
        aplicar(log, c)
    except Exception as e:
        log(f"  aprendizaje: error {e}")
    from .generator import usar_gestion
    pg = float(b.get("gestion_prob", 0.0))      # 0 = la búsqueda de siempre; más = nacen estrategias con parciales, sumas, etc.
    try:                                        # lo que el ajuste a fondo aprendió (solo de 2017-2021) guía qué probar más
        from .ajustar import CARPETA as _CA, pesos_de
        ap = json.loads((_CA / "aprendido.json").read_text(encoding="utf-8"))
        pesos_g = pesos_de(ap, {"simbolo": sym, "entrada_larga": {}})
    except (OSError, ValueError):
        pesos_g = None
    usar_gestion(pg, pesos_g)
    act = reg.activas(c)
    # las activas siembran la evolución, llevadas al mercado de hoy
    inicial = [dict(json.loads(e["spec"]), simbolo=sym) for e in act]
    semilla = int(time.strftime("%Y%m%d", hoy)) * 1000 + n_hoy * 10 + (1 if modo == "mediodia" else 0)
    p = b.get("mediodia", p) if modo == "mediodia" else p
    res, aprobadas, carpeta = correr(conf["perfil"], p["islas"], p["poblacion"], p["generaciones"], semilla,
                                     b["procesos"], b["max_examen"], sym=sym, inicial=inicial, tfs=tuple(b["tfs"]),
                                     pruebas_previas=reg.pruebas_acumuladas(c), conf=conf, conexion=c)
    # se suman ya: si después algo falla, estas pruebas igual se hicieron (y el ciego ya se miró)
    reg.sumar_pruebas(c, res["evaluadas"], res["examinadas"])
    log(f"  pruebas acumuladas: {reg.pruebas_acumuladas(c)}; el periodo ciego se consultó {reg.consultas_ciego(c)} veces en total")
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
        from .biblioteca import corr_max
        corr = corr_max(d.values, [a.values for a in activos_pnl])
        if corr > conf["diversidad"]["correlacion_max"]:
            log(f"  {spec['nombre']} aprobada pero se parece a una activa (correlación {corr:.2f}); no entra")
            continue
        eid = dar_alta(c, spec, f"búsqueda {carpeta.name}", conf["perfil"], ultimo_tday(sym) + 1,
                       validacion={k: R[k] for k in ("IS", "OOS", "CIEGO", "pruebas", "temporalidades", "embudo_basico", "robusta") if k in R})
        if eid:
            activos_pnl.append(d); nuevas.append(spec["nombre"])
            log(f"  NUEVA en incubación: {spec['nombre']} (correlación máx. {corr:.2f})")
    if res.get("filones_islas"):
        log(f"  filones: islas {', '.join(res['filones_islas'])}; ideas nuevas aprobadas {res.get('ideas_nuevas', 0)}, "
            f"clones aprobados {res.get('clones_aprobados', 0)}")
    return dict(evaluadas=res["evaluadas"], aprobadas=res["aprobadas"], nuevas=nuevas, pbo=res["pbo"], carpeta=str(carpeta),
                ideas_nuevas=res.get("ideas_nuevas"), filones=res.get("filones_islas"))


def paso_opciones(log, errores):
    """Baja el DIX/GEX de SqueezeMetrics y avisa si falta el dato de la última sesión cerrada: sin él, las
    estrategias con condición de régimen no entran en la sesión siguiente (regimen.por_sesion)."""
    try:
        from .data.opciones import bajar_dix, bajar_cboe
        from . import regimen
        r = bajar_dix(log=log)
        cb = bajar_cboe(log=log)
        malos = [k for k, v in cb.items() if v.startswith("error")]
        if malos:
            errores.append(f"opciones: Cboe sin bajar {', '.join(malos)}")
        if r.get("error"):
            log(f"opciones: no se pudo bajar el DIX ({r['error']})")
            errores.append(f"opciones: DIX sin bajar ({r['error']})")
        regimen.diario.cache_clear(); regimen._MEMO.clear()
        d = regimen.diario()
        if d is None or d.empty:
            return r
        from .validate import sesiones
        ult_nq = int(sesiones("NQ")[-1])
        fila = d.iloc[-1]
        r["ultimo_dato"] = int(fila["fecha"]); r["dix_pct"] = None if pd.isna(fila["dix_pct"]) else float(fila["dix_pct"])
        r["gex_pct"] = None if pd.isna(fila["gex_pct"]) else float(fila["gex_pct"])
        r["al_dia"] = r["ultimo_dato"] >= ult_nq
        if not r["al_dia"]:
            msg = f"opciones: el DIX llega hasta {r['ultimo_dato']} y la última sesión es {ult_nq}; las estrategias con DIX no entran mañana"
            log(msg); errores.append(msg)
        else:
            log(f"opciones: DIX del {r['ultimo_dato']} en el percentil {r['dix_pct']:.0%} del año (gamma {r['gex_pct']:.0%})")
        return r
    except Exception as e:
        log(f"opciones: error {e}"); errores.append(f"opciones: {e}")
        return None


def escribir_resumen(datos, papel, busqueda, conf, afin=None, bib=None, modo="nocturno", errores=None, opciones=None):
    hoy = time.strftime("%Y-%m-%d", time.gmtime())
    L = [f"# Resumen del minero, {hoy}" + (" (corrida de mediodía)" if modo == "mediodia" else ""), ""]
    L.append("## Datos")
    for d in datos:
        L.append(f"- {d['sym']}: {d['nuevas_barras']} barras nuevas, hasta {d['hasta']} ({d.get('fuente') or 'sin fuente'})")
    if opciones and opciones.get("ultimo_dato"):
        p = opciones.get("dix_pct")
        txt = ("sin dato al día: las estrategias con DIX no entran en la próxima sesión" if not opciones.get("al_dia")
               else f"percentil {p:.0%} del año: las compras que piden DIX alto {'sí' if p >= 0.5 else 'no'} entran en la próxima sesión")
        L.append(f"- DIX (SqueezeMetrics) del {opciones['ultimo_dato']}: {txt}")
    L += ["", "## Estrategias activas y retiradas hoy", "", "| Estrategia | Estado | Sesiones en papel | Operaciones | Acumulado USD |",
          "| --- | --- | --- | --- | --- |"]
    for f in papel:
        L.append(f"| {f['nombre']} | {f['estado']} | {f['sesiones']} | {f['ops']} | {f['acumulado']} |")
    L += [""] + [f"- {f['nombre']}: {f['detalle']}" for f in papel]
    if busqueda:
        L += ["", "## Búsqueda", f"- Evaluadas {busqueda['evaluadas']}, aprobadas {busqueda['aprobadas']}, PBO del lote {busqueda['pbo']}",
              *([f"- Filones de las islas: {', '.join(busqueda['filones'])}; ideas nuevas (no se parecen a la biblioteca): {busqueda.get('ideas_nuevas') or 0}"]
                if busqueda.get("filones") else []),
              f"- Nuevas en incubación: {', '.join(busqueda['nuevas']) or 'ninguna'}"]
    if afin:
        f = afin.get("final") or {}
        L += ["", "## Afinado", f"- {afin['base']}: {afin['ensayos_total']} ensayos, {afin['estado']}",
              f"- Versión final: {f.get('huella') or 'todavía ninguna pasa las 16 pruebas'}"]
        if f.get("cambios"):
            L.append(f"- Cambios: {'; '.join(f['cambios'])}")
    if bib:
        L += ["", "## Biblioteca", f"- {bib['total']} estrategias guardadas, {bib['nuevas']} nuevas hoy, {bib['puntuadas']} puntuadas por uso"]
    if errores:
        L += ["", "## Errores de esta corrida (no la detuvieron)"] + [f"- {x}" for x in errores]
    texto = "\n".join(L)
    ia = comentar(texto, conf.get("ia"))
    if ia:
        texto += "\n\n## Comentario de la IA (opcional)\n\n" + ia
    carpeta = RESULTS_DIR / "diario"; carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{hoy}.md").write_text(texto, encoding="utf-8")
    (carpeta / "ULTIMO.md").write_text(texto, encoding="utf-8")
    return texto


def marcar_ultima(modo, origen):
    """Guarda cuándo terminó la última corrida de cada modo. El vigilante del workflow lo lee para no
    lanzar una corrida de respaldo si esa ventana ya corrió (programada, de respaldo o a mano)."""
    import datetime as _dt
    from .config import ESTADO_DIR
    ruta = ESTADO_DIR / "ultimas.json"
    try:
        u = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        u = {}
    u[modo] = {"fin": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "origen": origen}
    from . import archivos
    archivos.texto(ruta, json.dumps(u, indent=1))


def ciclo(sin_busqueda=False, forzar_semanal=False, modo="nocturno", origen="programada"):
    """modo nocturno: datos, papel, fondeo, búsqueda, afinado, biblioteca, carteras y panel.
    modo mediodia: solo busca, afina y puntúa (no toca el papel ni el fondeo)."""
    conf = cfg()
    c = reg.conectar()
    inicio = reg.ahora()
    log_p = RESULTS_DIR / "trabajador.log"; log_p.parent.mkdir(parents=True, exist_ok=True)
    if log_p.exists() and log_p.stat().st_size > 2_000_000:   # que el registro no crezca sin fin
        log_p.write_text(log_p.read_text(encoding="utf-8", errors="replace")[-500_000:], encoding="utf-8")
    def log(m):
        linea = f"[{reg.ahora()}] {m}"
        print(linea, flush=True)
        with open(log_p, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    log(f"== ciclo del trabajador ({modo}) ==")
    from .data.candado_velas import aviso as velas_aviso
    from .data.actualizar import actualizar
    datos = []
    errores = []   # lo que falló en esta corrida (sin tumbarla); queda en el resumen y en el registro
    if velas_aviso():
        log(f"velas: {velas_aviso()}"); errores.append(f"velas: {velas_aviso()}")
    datos_nq_ok = True
    from .config import clase_de
    from .data import mercados
    for sym in conf["datos"]["simbolos"]:
        try:
            if clase_de(sym) == "indices":
                r = actualizar(sym, conf["datos"]["fuentes"], log)
            else:
                r = mercados.actualizar(sym, log)
            datos.append(r)
            log(f"datos {sym}: +{r['nuevas_barras']} barras, hasta {r['hasta']}")
            if r.get("error"):
                errores.append(f"datos {sym}: {r['error']}")
                datos_nq_ok = datos_nq_ok and sym != "NQ"
        except Exception as e:
            log(f"datos {sym}: error {e}")
            errores.append(f"datos {sym}: {e}")
            datos_nq_ok = datos_nq_ok and sym != "NQ"
    from .data.store import limpiar_caches
    limpiar_caches()   # todo lo que siga ve los datos recién actualizados
    opciones = paso_opciones(log, errores)
    papel = []
    if modo == "nocturno":
        papel = paso_papel(c, conf, log, errores)
        try:
            from .prop.nocturno import paso_prop
            log("reglas de fondeo")
            paso_prop(c, conf, log)
        except Exception as e:
            log(f"prop: error {e}"); errores.append(f"prop: {e}")
    busq = None
    if not sin_busqueda:
        semanal = modo == "nocturno" and (forzar_semanal or time.gmtime().tm_wday == conf["busqueda"]["semanal"]["dia"])
        log(f"búsqueda {'semanal' if semanal else ('de mediodía' if modo == 'mediodia' else 'nocturna')}")
        try:
            busq = paso_busqueda(c, conf, log, semanal, modo)
        except Exception as e:
            # sin esto, un fallo en la búsqueda se llevaba también el resumen, la marca de la corrida y el panel
            c.rollback()
            log(f"búsqueda: error, se sigue con el resto del ciclo ({type(e).__name__}: {e})")
            errores.append(f"búsqueda: {e}")
    afin = None
    if not sin_busqueda and conf.get("afinar", {}).get("activo"):
        try:
            from .afinar import paso_afinar
            log("afinar")
            afin = paso_afinar(conf, log)
        except Exception as e:
            log(f"afinar: error {e}"); errores.append(f"afinar: {e}")
    if not sin_busqueda and conf.get("ajustar", {}).get("activo"):
        try:
            from .ajustar import paso_ajustar
            log("ajuste a fondo")
            paso_ajustar(c, conf, log)
        except Exception as e:
            c.rollback()
            log(f"ajuste: error {e}"); errores.append(f"ajuste: {e}")
    bib = None
    try:
        from .biblioteca import paso_biblioteca
        log("biblioteca")
        conf_b = conf if modo == "nocturno" else {**conf, "biblioteca": {**conf.get("biblioteca", {}), "llenar_papel": False}}
        bib = paso_biblioteca(c, conf_b, log=log)
    except Exception as e:
        log(f"biblioteca: error {e}"); errores.append(f"biblioteca: {e}")
    try:                                     # las aprobadas nuevas dan, una sola vez, el examen de 2014 a jul-2016
        from .examen_limpio import paso_examen
        paso_examen(c, conf, log)
    except Exception as e:
        log(f"examen de 2014 a 2016: error {e}"); errores.append(f"examen de 2014 a 2016: {e}")
    nuevas_sin_evidencia = any(not e["evidencia"] for e in reg.activas(c))
    if modo == "nocturno" and ((bib and bib.get("al_papel")) or nuevas_sin_evidencia):
        # las candidatas que acaban de entrar quedan con su expectativa, su evidencia y sus cuentas de fondeo hoy mismo
        papel = paso_papel(c, conf, log, errores)
        try:
            from .prop.nocturno import paso_prop
            paso_prop(c, conf, log)
        except Exception as e:
            log(f"prop: error {e}"); errores.append(f"prop: {e}")
    if modo == "nocturno":
        try:
            from .cartera import paso_cartera
            log("carteras")
            paso_cartera(c, conf, log)
        except Exception as e:
            log(f"carteras: error {e}"); errores.append(f"carteras: {e}")
        try:
            # el equipo del director: en papel, solo se muestra en el panel (no cambia etapas ni carteras)
            from .director import paso_director
            log("equipo del director")
            paso_director(c, conf, log)
        except Exception as e:
            log(f"director: error {e}"); errores.append(f"equipo: {e}")
    if modo == "nocturno":
        try:
            from .pine import paso_pine
            log("pine script")
            errores += [f"TradingView: {a}" for a in paso_pine(c, conf, log)]
        except Exception as e:
            log(f"pine: error {e}"); errores.append(f"pine: {e}")
    errores = list(dict.fromkeys(errores))   # el papel puede correr dos veces: sin repetidos
    texto = escribir_resumen(datos, papel, busq, conf, afin, bib, modo, errores, opciones)
    c.execute("INSERT INTO corridas (inicio, fin, resumen, modo, origen) VALUES (?,?,?,?,?)",
              (inicio, reg.ahora(), texto, modo, origen))
    c.commit()
    if datos_nq_ok:
        marcar_ultima(modo, origen)
    else:
        # sin datos nuevos de NQ (fallaron todas sus fuentes) la corrida no cuenta como hecha:
        # el vigilante deja que la corrida de respaldo lo vuelva a intentar
        log("NQ no trajo datos (fallaron sus fuentes): la corrida no se marca como hecha; el respaldo reintentará")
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
    ap.add_argument("--modo", default="nocturno", choices=["nocturno", "mediodia"])
    ap.add_argument("--origen", default="programada", choices=["programada", "respaldo", "manual"])
    a = ap.parse_args()
    if a.accion == "alta":
        c = reg.conectar()
        spec = json.loads(Path(a.archivo).read_text(encoding="utf-8"))
        eid = dar_alta(c, spec, "manual", a.perfil or cfg()["perfil"], a.desde or ultimo_tday() + 1)
        print("alta" if eid else "ya existía", spec["nombre"])
    elif a.accion == "estado":
        c = reg.conectar()
        for e in reg.todas(c):
            p = reg.papel(c, e["id"])
            print(f"{e['nombre']:<30} {e['estado']:<10} papel desde {e['alta_tday']}: {len(p)} sesiones, "
                  f"{sum(x['pnl'] for x in p):.0f} USD  {e['nota'] or ''}")
    else:
        print(ciclo(a.sin_busqueda, a.semanal, a.modo, a.origen))


if __name__ == "__main__":
    main()
