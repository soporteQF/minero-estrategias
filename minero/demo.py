"""Camino corto hacia 1 micro: una estrategia que ya pasó los años que nadie usó (estado/validacion_limpia) con
confianza alta, y no está en alerta en papel, se prueba unos días en una cuenta DEMO operada a mano.

El papel del minero es una simulación: no dice nada de las entradas ni de los costos de verdad. Eso lo contesta la demo.
Se pide poco (10 sesiones y 5 operaciones) porque la ventaja ya la midieron el examen, el ciego y los años nuevos; aquí
solo se mira que lo operado cuadre con lo que el minero habría hecho esos mismos días:
  - tomar casi todas sus operaciones (80 %) y no inventar otras;
  - que entrar y salir a precios reales no se coma más de la mitad de la ganancia esperada por operación.

Las que quedaron en duda, o sin esa prueba, siguen el camino de siempre (papel.consistencia). Escalar y retirar no cambian.

Archivos: estado/demo/operaciones.csv (horas de Nueva York, precios del contrato tal como se ven) y estado/demo/seguimiento.json
({estrategia: {desde, hasta}}: hasta qué día están anotadas las operaciones). Sin nombres ni números de cuenta.

  python -m minero.demo empezar "VWAP Dual M5" --desde 2026-12-28
  python -m minero.demo anotar "VWAP Dual M5" 2026-12-28 largo 10:35 28250.25 11:20 28310.50 [--micros 1]
  python -m minero.demo importar trades.csv --estrategia "VWAP Dual M5"     # NinjaTrader 8 (Trades) o la plantilla propia
  python -m minero.demo al_dia "VWAP Dual M5" 2027-01-08
  python -m minero.demo ver
"""
import argparse
import csv
import json
import re
import unicodedata

import numpy as np
import pandas as pd

from . import archivos
from .config import ESTADO_DIR, SPECS

COLS = ["estrategia", "fecha", "lado", "hora_entrada", "precio_entrada", "hora_salida", "precio_salida", "micros"]
DEFECTO = dict(activo=True, min_sesiones=10, min_ops=5, tomadas_min=0.8, sobrecosto_max=0.5)
MIN_TF = {"M5": 5, "M15": 15, "M30": 30, "H1": 60}


def carpeta():
    return ESTADO_DIR / "demo"


def limpia(nombre):
    """El resultado en los años que nadie usó, o None si no se hizo."""
    try:
        return json.loads((ESTADO_DIR / "validacion_limpia" / f"{nombre}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def apta(nombre):
    v = limpia(nombre)
    return bool(v and v.get("veredicto", v.get("estado")) == "pasa" and v.get("confianza") == "alto")


def operaciones(nombre=None):
    p = carpeta() / "operaciones.csv"
    if not p.exists():
        return pd.DataFrame(columns=COLS)
    d = pd.read_csv(p, dtype={"fecha": str, "hora_entrada": str, "hora_salida": str})
    return d if nombre is None else d[d["estrategia"] == nombre].reset_index(drop=True)


def seguimiento():
    try:
        return json.loads((carpeta() / "seguimiento.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _tday(x):
    return int(re.sub(r"\D", "", str(x))[:8])


# ---------------------------------------------------------------- comparar
def ops_minero(spec, perfil, desde, hasta):
    """Lo que el minero habría hecho esos días, con precios del contrato (sin el ajuste por rolls)."""
    from .data.store import m1
    from .strategy import backtest
    t = backtest(spec, perfil=perfil)
    t = t[(t.tday >= desde) & (t.tday <= hasta)].reset_index(drop=True)
    if len(t):
        d = m1(spec.get("simbolo", "NQ"))
        d = d[(d.tday >= desde) & (d.tday <= hasta)]
        r = pd.Series((d["raw_c"] / d["c"]).values if "raw_c" in d else 1.0, index=d["ts"].values)
        r = r[~r.index.duplicated()]
        t["px_ent"] = t.px_ent.values * r.reindex(t.entrada.values).fillna(1.0).values
        t["px_sal"] = t.px_sal.values * r.reindex(t.salida.values).fillna(1.0).values
    return t


def comparar(ops, eng, tf="M5", pv=2.0):
    """Empareja cada operación del minero con la más cercana en hora de la demo, del mismo día y lado."""
    tol = max(15, 2 * MIN_TF.get(tf, 5))
    libres = set(range(len(ops)))
    te = pd.to_datetime(ops["fecha"] + " " + ops["hora_entrada"]) if len(ops) else None
    pares = []
    for r in eng.itertuples():
        mejor = None
        for i in libres:
            o = ops.iloc[i]
            if (1 if str(o["lado"]).startswith("l") else -1) != r.dir:
                continue
            dt = abs((te.iloc[i] - pd.Timestamp(r.entrada)).total_seconds()) / 60
            if dt <= tol and (mejor is None or dt < mejor[0]):
                mejor = (dt, i)
        if mejor is None:
            continue
        i = mejor[1]; libres.discard(i); o = ops.iloc[i]
        # lo que costó de más, por micro: entrar y salir a peor precio que el minero (negativo = mejor)
        extra = r.dir * ((float(o["precio_entrada"]) - r.px_ent) + (r.px_sal - float(o["precio_salida"]))) * pv
        pares.append(dict(fecha=o["fecha"], minutos=round(mejor[0], 1), extra=round(float(extra), 2)))
    return pares, len(libres)


def evaluar(nombre, spec, perfil, esperado, conf=None, ops=None, seg=None, eng=None, dias=None):
    """Estado de la demo: por_empezar, en_curso, cumple o no_cuadra, con lo que falta."""
    k = {**DEFECTO, **(conf or {})}
    ops = operaciones(nombre) if ops is None else ops
    seg = seguimiento().get(nombre, {}) if seg is None else seg
    out = dict(estado="por_empezar", sesiones=0, ops=0, min_sesiones=k["min_sesiones"], min_ops=k["min_ops"])
    if not len(ops) and not seg.get("desde"):
        return out
    fechas = [_tday(x) for x in ops["fecha"]]
    desde = min(fechas + ([_tday(seg["desde"])] if seg.get("desde") else []))
    hasta = max(fechas + ([_tday(seg["hasta"])] if seg.get("hasta") else [desde]))
    if dias is None:
        from .validate import sesiones
        dias = sesiones(spec.get("simbolo", "NQ"), desde, hasta)
    if eng is None:
        eng = ops_minero(spec, perfil, desde, hasta)
    # solo se compara hasta el último día con datos: lo operado hoy se revisa en la próxima corrida
    tope = max([int(x) for x in dias], default=0)
    ops = ops[[f <= tope for f in fechas]].reset_index(drop=True)
    pv = SPECS[spec.get("simbolo", "NQ")].get("pv", 1.0)
    pares, sobran = comparar(ops, eng, spec.get("tf", "M5"), pv)
    por_op = esperado.get("mu_fuera", esperado["mu"]) / max(esperado.get("ops_ses") or 0, 1e-9)
    extra = float(np.mean([p["extra"] for p in pares])) if pares else None
    tomadas = len(pares) / len(eng) if len(eng) else None
    out.update(estado="en_curso", desde=desde, hasta=hasta, sesiones=int(len(dias)), ops=len(pares), ops_minero=int(len(eng)),
               ops_demo=int(len(ops)), sin_pareja=int(sobran), tomadas_pct=None if tomadas is None else round(100 * tomadas),
               sobrecosto=None if extra is None else round(extra, 2), sobrecosto_max=round(k["sobrecosto_max"] * por_op, 2),
               minutos=round(float(np.median([p["minutos"] for p in pares])), 1) if pares else None)
    if out["sesiones"] >= k["min_sesiones"] and len(pares) >= k["min_ops"]:
        fallos = []
        if tomadas < k["tomadas_min"]:
            fallos.append(f"tomaste {len(pares)} de las {len(eng)} operaciones del minero")
        if sobran > (1 - k["tomadas_min"]) * len(ops):
            fallos.append(f"{sobran} operaciones tuyas no son de la estrategia")
        if extra > out["sobrecosto_max"]:
            fallos.append(f"entrar y salir te costó {extra:.0f} USD más por operación (máximo {out['sobrecosto_max']:.0f})")
        out["fallos"] = fallos
        out["estado"] = "no_cuadra" if fallos else "cumple"
    elif out["sesiones"] >= k["min_sesiones"] and len(eng) - len(pares) > max(2, (1 - k["tomadas_min"]) * len(eng)):
        out["fallos"] = [f"tomaste {len(pares)} de las {len(eng)} operaciones del minero"]
        out["estado"] = "no_cuadra"
    return out


def aplicar(sq, nombre, spec, perfil, esperado, conf, en_alerta=False):
    """Agrega el camino corto a la evidencia del papel. Nunca baja una etapa ni toca una retirada: solo suma otra
    manera de llegar a la etapa 3. La etapa 4 y el retiro quedan como estaban."""
    from .papel import ETAPAS
    k = {**DEFECTO, **(conf or {})}
    if not k["activo"] or sq.get("decision") or sq.get("etapa") != 2 or not apta(nombre):
        return sq
    if en_alerta or sq.get("alerta"):
        sq["demo"] = dict(estado="en_alerta", sesiones=0, ops=0, min_sesiones=k["min_sesiones"], min_ops=k["min_ops"])
        return sq
    d = evaluar(nombre, spec, perfil, esperado, k)
    sq["ruta"] = "corta"; sq["demo"] = d
    sq["sesiones_camino_largo"] = sq.get("sesiones_para_etapa3")
    if d["estado"] == "cumple":
        sq["decision"] = "confirmar"; sq["etapa"] = 3; sq["etapa_txt"] = ETAPAS[3]; sq["sesiones_para_etapa3"] = 0
    else:
        r = sq.get("ops_por_sesion") or 0
        falta = int(np.ceil(max(0, k["min_ops"] - d["ops"]) / r)) if r > 0 else 0
        sq["sesiones_para_etapa3"] = max(k["min_sesiones"] - d["sesiones"], falta, 0)
    return sq


def texto(sq):
    d = sq.get("demo")
    if not d:
        return ""
    if d["estado"] == "en_alerta":
        return "pasó los años nuevos, pero está en alerta en papel: la demo espera a que salga"
    if d["estado"] == "por_empezar":
        return f"lista para demo ({d['min_sesiones']} sesiones y {d['min_ops']} operaciones)"
    base = f"demo: {d['sesiones']} sesiones y {d['ops']} operaciones que cuadran"
    if d["estado"] == "cumple":
        return base + f", {d['sobrecosto']:+.0f} USD de costo extra por operación. Etapa 3, {sq['etapa_txt'].lower()}"
    if d["estado"] == "no_cuadra":
        return base + "; no cuadra: " + "; ".join(d["fallos"])
    return base + f" de {d['min_ops']} (pide {d['min_sesiones']} sesiones)"


# ---------------------------------------------------------------- anotar
def _norm(x):
    x = unicodedata.normalize("NFD", str(x).lower())
    return re.sub(r"[^a-z0-9]+", "", "".join(ch for ch in x if unicodedata.category(ch) != "Mn"))


def resolver(texto_nombre, nombres, titulos=None):
    """El nombre interno a partir de lo que se ve en el panel. Error si no hay uno solo que coincida."""
    q = _norm(texto_nombre); titulos = titulos or {}
    claves = {n: {_norm(n), _norm(titulos.get(n, n))} for n in nombres}
    ig = [n for n, k in claves.items() if q in k]
    if not ig:
        ig = [n for n, k in claves.items() if any(q and q in x for x in k)]
    if len(ig) != 1:
        raise ValueError(f"'{texto_nombre}' coincide con {len(ig)} estrategias: {', '.join(ig) or 'ninguna'}")
    return ig[0]


def _precio(x):
    x = str(x).strip().replace("$", "").replace(" ", "")
    if "," in x and "." in x:
        x = x.replace(",", "") if x.rfind(".") > x.rfind(",") else x.replace(".", "").replace(",", ".")
    elif "," in x:
        x = x.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", x) else x.replace(",", ".")
    return float(x)


def guardar(filas):
    """Agrega operaciones sin repetir (misma estrategia, fecha, lado y hora de entrada)."""
    d = pd.concat([operaciones(), pd.DataFrame(filas, columns=COLS)], ignore_index=True) if len(operaciones()) else pd.DataFrame(filas, columns=COLS)
    antes = len(operaciones())
    d = d.drop_duplicates(["estrategia", "fecha", "lado", "hora_entrada"], keep="last").sort_values(["estrategia", "fecha", "hora_entrada"])
    carpeta().mkdir(parents=True, exist_ok=True)
    archivos.texto(carpeta() / "operaciones.csv", d.to_csv(index=False, lineterminator="\n"))
    return len(d) - antes


def marcar(nombre, desde=None, hasta=None):
    s = seguimiento(); x = s.setdefault(nombre, {})
    if desde:
        x["desde"] = pd.Timestamp(desde).strftime("%Y-%m-%d")
    if hasta:
        x["hasta"] = max(pd.Timestamp(hasta).strftime("%Y-%m-%d"), x.get("hasta", ""))
    carpeta().mkdir(parents=True, exist_ok=True)
    archivos.texto(carpeta() / "seguimiento.json", json.dumps(s, ensure_ascii=False, indent=1))


def fila(nombre, fecha, lado, h_ent, p_ent, h_sal, p_sal, micros=1):
    l = _norm(lado)
    if l[:1] not in ("l", "c", "b", "s"):
        raise ValueError(f"lado desconocido: {lado}")
    largo = l.startswith(("l", "b")) or l.startswith("compra")
    f = pd.Timestamp(fecha)
    h = [pd.Timestamp(f"2000-01-01 {x}").strftime("%H:%M:%S") for x in (h_ent, h_sal)]
    return dict(estrategia=nombre, fecha=f.strftime("%Y-%m-%d"), lado="largo" if largo else "corto", hora_entrada=h[0],
                precio_entrada=_precio(p_ent), hora_salida=h[1], precio_salida=_precio(p_sal), micros=int(micros))


def leer_archivo(ruta, nombre=None, dia_primero=False):
    """Plantilla propia (COLS) o la tabla Trades de NinjaTrader 8 en hora de Nueva York. La cuenta se descarta."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        cab = f.readline()
        f.seek(0)
        filas = list(csv.DictReader(f, delimiter=";" if cab.count(";") > cab.count(",") else ","))
    out = []
    for r in filas:
        r = {_norm(k): v for k, v in r.items() if k}
        if "precioentrada" in r:
            out.append(fila(nombre or r["estrategia"], r["fecha"], r["lado"], r["horaentrada"], r["precioentrada"], r["horasalida"], r["preciosalida"], r.get("micros") or 1))
        elif "entryprice" in r and "entrytime" in r:
            if not nombre:
                raise ValueError("para un archivo de NinjaTrader hace falta --estrategia")
            a, b = (pd.to_datetime(r[x], dayfirst=dia_primero) for x in ("entrytime", "exittime"))
            out.append(fila(nombre, a, r["marketpos"], a.strftime("%H:%M:%S"), r["entryprice"], b.strftime("%H:%M:%S"), r["exitprice"], r.get("qty") or 1))
        else:
            raise ValueError("no reconozco las columnas: usa la tabla Trades de NinjaTrader 8 o la plantilla " + ",".join(COLS))
    return out


def main(argv=None):
    from . import registro as reg
    from .nombres import todos
    ap = argparse.ArgumentParser(description="Operaciones de la cuenta demo")
    sp = ap.add_subparsers(dest="que", required=True)
    p = sp.add_parser("empezar"); p.add_argument("estrategia"); p.add_argument("--desde", required=True)
    p = sp.add_parser("anotar")
    for a in ("estrategia", "fecha", "lado", "hora_entrada", "precio_entrada", "hora_salida", "precio_salida"):
        p.add_argument(a)
    p.add_argument("--micros", type=int, default=1)
    p = sp.add_parser("importar"); p.add_argument("archivo"); p.add_argument("--estrategia"); p.add_argument("--dia-primero", action="store_true")
    p = sp.add_parser("al_dia"); p.add_argument("estrategia"); p.add_argument("fecha")
    sp.add_parser("ver")
    a = ap.parse_args(argv)
    c = reg.conectar(); act = {e["nombre"]: e for e in reg.activas(c)}; tit = todos(c)
    nom = lambda x: resolver(x, act, tit)
    if a.que == "empezar":
        marcar(nom(a.estrategia), desde=a.desde)
    elif a.que == "al_dia":
        marcar(nom(a.estrategia), hasta=a.fecha)
    elif a.que == "anotar":
        n = nom(a.estrategia)
        print("nuevas:", guardar([fila(n, a.fecha, a.lado, a.hora_entrada, a.precio_entrada, a.hora_salida, a.precio_salida, a.micros)]))
    elif a.que == "importar":
        fs = leer_archivo(a.archivo, nom(a.estrategia) if a.estrategia else None, a.dia_primero)
        for f in fs:
            f["estrategia"] = nom(f["estrategia"])
        print("nuevas:", guardar(fs))
    else:
        for n, e in act.items():
            ev = json.loads(e["evidencia"]) if e["evidencia"] else {}
            if ev.get("demo"):
                print(f"{tit.get(n, n)}: {texto(ev)}")


if __name__ == "__main__":
    main()
