"""Exporta el estado del minero a un JSON para el panel web (estado/panel/datos.json).

Se corre al final de cada ciclo del trabajador y también a mano:
  python -m minero.panel

Todo lo que el panel muestra sale de aquí: registro, papel, bandas, validación, búsquedas,
eventos, corridas y datos. El panel no calcula nada de trading, solo dibuja.
"""
import json
import time
import datetime as dt
import numpy as np
import pandas as pd
from pathlib import Path
from .config import ESTADO_DIR, RESULTS_DIR, STORE_DIR
from . import registro as reg
from . import profiles

SALIDA = ESTADO_DIR / "panel" / "datos.json"

NOMBRES = {
    "close": "el cierre", "open": "la apertura de la vela", "high": "el máximo", "low": "el mínimo",
    "vwap": "el VWAP", "vwap_eth": "el VWAP de 24 horas", "rth_open": "la apertura de las 9:30",
    "pdc": "el cierre de ayer", "pdh": "el máximo de ayer", "pdl": "el mínimo de ayer",
    "previa_h": "el máximo de la caja previa", "previa_l": "el mínimo de la caja previa",
    "onh": "el máximo nocturno", "onl": "el mínimo nocturno",
    "pwh": "el máximo de la semana pasada", "pwl": "el mínimo de la semana pasada",
}
RANGO_DIA = {"rango_pct", "ext_up", "ext_dn", "p_max", "p_min", "dia_h", "dia_l", "rango_tip"}
REVISITA = {"rev_up", "rev_dn", "pwh", "pwl"}


def bloques_estadisticos(spec):
    """Qué familias de bloques estadísticos usa una estrategia (para marcarlo en el panel)."""
    usados = set()
    def ver(x):
        if isinstance(x, dict):
            if x.get("i") in RANGO_DIA:
                usados.add("rango del día")
            if x.get("i") in REVISITA:
                usados.add("niveles de revisita")
            for v in x.values():
                ver(v)
        elif isinstance(x, list):
            for v in x:
                ver(v)
    ver(spec)
    return sorted(usados)
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes"]
RAZON = {1: "stop", 2: "objetivo", 3: "regla de salida", 4: "tiempo", 5: "cierre de sesión", 6: "stop diario",
         7: "objetivo diario", 8: "trailing", 9: "giro", 10: "stop protegido"}


def _num(x):
    return f"{x:g}".replace(".", ",")


def nombre_expr(e):
    if not isinstance(e, dict):
        return str(e)
    if "v" in e:
        return _num(e["v"])
    i = e.get("i")
    if i in NOMBRES:
        return NOMBRES[i]
    if i in ("noise_up", "noise_dn"):
        borde = "superior" if i == "noise_up" else "inferior"
        return f"el borde {borde} de la zona de ruido ({_num(e.get('k', 1))}×, {e.get('look', 14)} días)"
    if i in ("or_high", "or_low"):
        return f"el {'máximo' if i == 'or_high' else 'mínimo'} de los primeros {e.get('min', 15)} min"
    if i in ("donch_hi", "donch_lo"):
        return f"el {'máximo' if i == 'donch_hi' else 'mínimo'} de las {e['n']} velas anteriores"
    if i in ("bb_up", "bb_dn"):
        return f"la banda de Bollinger {'superior' if i == 'bb_up' else 'inferior'} ({e['n']}, {_num(e['k'])})"
    if i in ("sma", "ema"):
        return f"la media {'simple' if i == 'sma' else 'exponencial'} de {e['n']} velas"
    if i == "rsi":
        return f"el RSI de {e['n']} velas"
    if i == "stoch":
        return f"el estocástico({e['n']})"
    if i == "roc":
        return f"el cambio % en {e['n']} velas"
    if i == "atr":
        return f"el ATR({e['n']})"
    if i == "body":
        return "el cuerpo de la vela en ATR"
    if i == "vgr":
        return "el cuerpo de la vela en rangos típicos de la sesión regular"
    if i == "range_atr":
        return "el rango de la vela en ATR"
    if i in ("ext_up", "ext_dn"):
        return (f"el extremo {'alto' if i == 'ext_up' else 'bajo'} proyectado del día "
                f"({'mínimo' if i == 'ext_up' else 'máximo'} del día {'+' if i == 'ext_up' else '−'} rango típico de {e.get('look', 20)} días)")
    if i in ("vwb_up", "vwb_dn"):
        return f"la banda {'superior' if i == 'vwb_up' else 'inferior'} del VWAP {_anclaje(e)} ({_num(e.get('k', 1))} desviaciones)"
    return i


def _anclaje(e):
    return "desde las 9:30" if e.get("ancla") == 1 else "desde las 18:00"


def _min(t):
    return t[:1].lower() + t[1:] if t else t


def _describir_vww(A):
    """VWAP Wave: aceptación fuera de las bandas del VWAP y qué jugadas tiene encendidas (suma de 1, 2, 4 y 8)."""
    st = int(A.get("setups", 15))
    out = [f"Bandas del VWAP {_anclaje(A)} a {_num(A.get('k', 1))} desviaciones"]
    if st & 5:
        out.append(f"El precio se acepta sobre la banda superior: {A['acc']} cierres seguidos fuera")
    if st & 1:
        out.append("Vuelve a tocar la banda superior y la vela cierra otra vez encima")
    if st & 2:
        out.append(f"En equilibrio ({A['bal']} cierres dentro): rechazo de la banda inferior hacia el VWAP")
    if st & 4:
        out.append("Rebote en el VWAP a favor del movimiento")
    if st & 8:
        out.append("Regreso adentro de las bandas tras fallar fuera")
    if A.get("dmin", 0) > 0:
        out.append(f"Delta aproximado de la vela de {_num(round(100 * A['dmin']))} % o más a favor (volumen de las velas de 1 minuto)")
    if A.get("vmin", 0) > 0:
        out.append(f"Volumen de la vela de {_num(A['vmin'])} veces su media de 20 velas o más")
    return out


def _describir_emv(A):
    """Cruce de la EMA con el VWAP: cruce, confirmación y cómo entra (modo 0, 1 o 2)."""
    n, prev, modo = int(A.get("n", 9)), int(A.get("prev", 1)), int(A.get("modo", 1))
    out = [f"La media exponencial de {n} velas cruza hacia arriba el VWAP {_anclaje(A)}"
           + (f", tras {prev} velas o más por debajo" if prev > 1 else ""),
           "Una vela cierra sobre el VWAP y sobre la media"]
    if modo == 1:
        out.append(f"Espera el regreso a la media con una orden límite (máximo {A.get('esp', 3)} velas)")
    elif modo == 2:
        out.append(f"El precio vuelve a tocar la media y una vela a favor cierra encima (máximo {A.get('esp', 3)} velas)")
    return out


def _describir_cisd(A):
    """Fractal de velas mayores + CISD: barrido, cierre de vuelta (o fuera) y cómo entra (modos 0 a 5)."""
    hm, modo = int(A.get("hm", 60)), int(A.get("modo", 1))
    h = {30: "media hora", 60: "1 hora", 90: "hora y media", 120: "2 horas", 240: "4 horas"}.get(hm, f"{hm} minutos")
    vida = int(A.get("vida", 1)); plazo = f"en la{'s ' + str(vida) + ' velas' if vida > 1 else ' vela'} de {h} siguiente{'s' if vida > 1 else ''}"
    linea = "la línea CISD (la apertura de la racha bajista que hizo el barrido)"
    if modo == 4:
        return [f"La vela de {h} rompe el máximo de la anterior y cierra por encima"]
    if modo == 5:
        return [f"La vela de {h} barre el máximo de la anterior y cierra de vuelta dentro",
                f"El giro falla: una vela cierra por encima del barrido {plazo}"]
    out = [f"La vela de {h} barre el mínimo de la anterior" + (" (sin barrer también el máximo)" if A.get("uno") else "")]
    if modo == 0:
        return out + [f"Una vela cierra por encima de {linea}"]
    m = float(A.get("mecha", 0) or 0)
    out.append("Cierra de vuelta dentro de su rango" + (f", con una mecha de al menos {round(m * 100)} % de la vela" if m else ""))
    if modo == 3 and A.get("giro", 1):
        out.append(f"Una vela cierra por encima de {linea}, antes de ese cierre o {plazo}")
    elif A.get("giro", 1):
        out.append(f"Antes de ese cierre, una vela ya cerró por encima de {linea}")
    if modo == 2:
        out.append(f"Orden límite {'en' if not A.get('ret') else 'por debajo de'} esa línea, {plazo}")
    if A.get("dmin") or A.get("dmax"):
        t = f"al menos {_num(A['dmin'])}" if A.get("dmin") else ""
        t += (" y " if t else "") + (f"como mucho {_num(A['dmax'])}" if A.get("dmax") else "")
        out.append(f"El tramo del barrido mide {t} ATR")
    return out


def _describir_orv(A):
    """Rango de apertura y retroceso al VWAP (TikTok de keywap_): rebote, cruce o los dos."""
    orb, modo, prev = int(A.get("orb", 15)), int(A.get("modo", 2)), int(A.get("prev", 5))
    velas = lambda k: f"{k} vela{'s' if k > 1 else ''}"
    reb = (f"Tras {velas(prev)} o más cerrando sobre el VWAP desde las 9:30, el precio vuelve a "
           + (f"{_num(A['tol'])} ATR de él o menos" if A.get("tol") else "tocarlo") + " sin cerrar debajo, y una vela a favor "
           + ("cierra sobre el máximo de la anterior" if int(A.get("conf", 1)) else "lo confirma") + f" (máximo {velas(int(A.get('esp', 5)))} después)")
    cru = f"Tras {velas(prev)} o más cerrando bajo el VWAP desde las 9:30, una vela deja todo su cuerpo por encima"
    out = [f"Espera los primeros {orb} minutos: su máximo y su mínimo son el rango de apertura",
           {0: reb, 1: cru, 2: reb + "; o " + _min(cru)}[modo]]
    if int(A.get("rota", 0)):
        out.append("El precio " + ("ya pasó" if int(A["rota"]) == 1 else "todavía no pasó") + " el máximo del rango de apertura")
    if A.get("dmin"):
        out.append(f"El rango de apertura mide al menos {_num(A['dmin'])} ATR")
    return out


def _describir_previa(A):
    out = ["Al llegar a las 9:30, el precio está por encima de donde abrió la noche (18:00)"]
    if A.get("k", 1.2):
        out.append(f"La caja de los {int(A.get('ancho', 90))} minutos previos a la apertura mide como mucho {_num(A.get('k', 1.2))} veces lo normal")
    return out


def _describir_aper(A):
    f = int(A.get("fin", 30))
    out = [f"En los primeros {f} minutos desde las 9:30, la vela cierra por encima del máximo de los {int(A.get('caja', 5))} minutos previos y del máximo de la vela anterior",
           "Al llegar a las 9:30, el precio está por encima de donde abrió la noche (18:00)"]
    if A.get("ruido", 1.1):
        out.append(f"El precio se alejó de la apertura más de {_num(A.get('ruido', 1.1))} veces lo normal a esa hora")
    if A.get("k", 1.5):
        out.append(f"La caja de los {int(A.get('ancho', 90))} minutos previos a la apertura mide como mucho {_num(A.get('k', 1.5))} veces lo normal")
    return out


def describir_cond(c):
    if not isinstance(c, dict):
        return [str(c)]
    # frases hechas para los filtros más comunes
    if c == {"gt": [{"i": "vwap"}, {"i": "vwap_eth"}]}:
        return ["El VWAP de la sesión sobre el VWAP de 24 horas"]
    if "lt" in c and c["lt"][0].get("i") == "range_atr" and "v" in c["lt"][1]:
        return [f"La vela mide menos de {_num(c['lt'][1]['v'])} ATR"]
    for k in ("gt", "lt"):
        if k in c and isinstance(c[k][0], dict) and c[k][0].get("i") == "dual":
            A = c[k][0]
            hh = lambda m: f"{int(m) // 60}:{int(m) % 60:02d}"
            tipo = int(A.get("tipo", 3))
            out = []
            if tipo in (1, 3):
                out.append("Cruce del VWAP Dual: el VWAP desde las 9:30 cruza hacia arriba el de las 18:00 y la vela cierra encima de los dos")
            if tipo in (2, 3):
                out.append(f"Continuación del VWAP Dual: el VWAP desde las 9:30 sigue sobre el de las 18:00 y la vela vuelve a cerrar "
                           f"encima de los dos (máximo {A.get('maxc', 3)} por día, hasta las {hh(A.get('cfin', 960))})")
            if A.get("filt", 1):
                out.append(f"El VWAP de las 18:00 subió en los últimos {A.get('pend', 60)} min al menos "
                           f"{_num(round(100 * A.get('thr', 0.026), 1))} % del rango medio de 14 días")
            return out
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "vww":
        return _describir_vww(c["gt"][0])
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "emv":
        return _describir_emv(c["gt"][0])
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "cisd":
        return _describir_cisd(c["gt"][0])
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "previa":
        return _describir_previa(c["gt"][0])
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "aper":
        return _describir_aper(c["gt"][0])
    if "gt" in c and isinstance(c["gt"][0], dict) and c["gt"][0].get("i") == "orv":
        return _describir_orv(c["gt"][0])
    for k in ("gt", "lt"):
        if k in c and isinstance(c[k][1], dict) and "v" in c[k][1]:
            A, v = c[k][0], c[k][1]["v"]
            mas = "más" if k == "gt" else "menos"
            if A.get("i") == "vgr":
                tipo = "alcista" if (k == "gt") == (v >= 0) else "bajista"
                return [f"Vela {tipo} con un cuerpo de al menos {_num(abs(v))} veces el rango típico de la sesión regular "
                        f"({A.get('look', 20)} días)"]
            if A.get("i") == "rango_pct":
                return [f"El día lleva {mas} del {_num(v)} % de su rango típico ({A.get('look', 20)} días)"]
            if A.get("i") in ("p_max", "p_min"):
                que = "máximo" if A["i"] == "p_max" else "mínimo"
                return [f"Probabilidad de que el {que} del día ya esté hecho: {mas} de {_num(round(100 * v))} % "
                        f"(según la hora y lo recorrido, últimos {A.get('look', 250)} días)"]
            if A.get("i") in ("rev_up", "rev_dn"):
                nivel = NOMBRES.get(A.get("nivel", "pdh"), A.get("nivel"))
                return [f"Probabilidad de volver a tocar {nivel} hoy: {mas} de {_num(round(100 * v))} % "
                        f"(últimos {A.get('look', 250)} días)"]
    if "no" in c and isinstance(c["no"], dict) and "dia" in c["no"]:
        return ["No opera los " + " ni los ".join(DIAS[d] for d in c["no"]["dia"])]
    for k, palabra in (("gt", "sobre"), ("lt", "bajo"), ("xa", "cruza hacia arriba"), ("xb", "cruza hacia abajo")):
        if k in c:
            A, B = c[k]
            extra = ""
            if c.get("atr"):
                extra = f" {'+' if k in ('gt', 'xa') else '−'} {_num(c['atr'])} ATR"
            if k in ("gt", "lt"):
                return [f"{nombre_expr(A).capitalize()} {palabra} {nombre_expr(B)}{extra}"]
            return [f"{nombre_expr(A).capitalize()} {palabra} {nombre_expr(B)}{extra}"]
    if "y" in c:
        out = []
        for x in c["y"]:
            out += describir_cond(x)
        return out
    if "o" in c:
        partes = [" y ".join(describir_cond(x)) for x in c["o"]]
        return ["Una de estas: " + "; o ".join(_min(p) for p in partes)]
    if "no" in c:
        return ["No se cumple: " + _min(" y ".join(describir_cond(c["no"])))]
    if "hora" in c:
        return [f"Entre las {c['hora'][0]} y las {c['hora'][1]}"]
    if "dia" in c:
        return ["Solo " + ", ".join(DIAS[d] for d in c["dia"])]
    if "reg" in c:
        q = c["reg"]; v = q.get("var")
        nom = {"dix_pct": "el DIX de ayer (compras en dark pools)", "gex_pct": "la gamma de los dealers de ayer",
               "vix_pct": "el VIX de ayer"}.get(v)
        if nom and ("min" in q or "max" in q):
            if "min" in q and "max" in q:
                rango = f"entre el percentil {q['min'] * 100:.0f} y el {q['max'] * 100:.0f}"
            elif "min" in q:
                rango = f"por encima del percentil {q['min'] * 100:.0f}"
            else:
                rango = f"por debajo del percentil {q['max'] * 100:.0f}"
            return [f"{nom[0].upper()}{nom[1:]} {rango} de su último año"]
        if v == "vix_ts":
            return [f"VIX / VIX3M de ayer {'≥' if 'min' in q else '≤'} {_num(q.get('min', q.get('max')))}"]
        if v == "gex_cambio":
            return [f"Cambio de la gamma de ayer {'≥' if 'min' in q else '≤'} {_num(q.get('min', q.get('max')))} desviaciones"]
        if v == "gex_neg":
            return ["Gamma de los dealers negativa ayer" if "min" in q else "Gamma de los dealers positiva ayer"]
    return [json.dumps(c)]


def _dist(d, que):
    if not d:
        return None
    if "nivel" in d:
        i = d["nivel"].get("i") if isinstance(d["nivel"], dict) else None
        ex = f", más {_num(d['atr'])} ATR" if d.get("atr") else ""
        if i == "vww_st":
            return f"{que} detrás del extremo del retesteo{ex}"
        if i == "emv_st":
            return f"{que} detrás del extremo {'del retesteo' if int(d['nivel'].get('modo', 1)) == 2 else 'de las últimas velas'}{ex}"
        if i == "cisd_st":
            return f"{que} detrás del extremo {'del barrido' if int(d['nivel'].get('modo', 1)) < 4 else 'contrario de la vela que rompe'}{ex}"
        if i == "cisd_tg":
            return f"{que} a {_num(d['nivel'].get('k', 1))} veces el tramo del barrido, proyectado desde su origen"
        if i == "orv_st":
            return f"{que} a {_num(d['nivel'].get('sk', 0.5))} veces el rango de apertura"
        if i == "orv_tg":
            q = d["nivel"]
            return (f"{que} en el extremo del rango de apertura, o en el del día si ya se tocó"
                    + (f", más {_num(q['ext'])} veces el rango" if q.get("ext") else "")
                    + (f" (al {round(100 * q.get('frc', 0.7))} % del camino en los cruces)" if int(q.get("modo", 2)) and q.get("frc", 0.7) != 1 else "")
                    + (f"; solo si queda a {_num(d['r_min'])} veces el riesgo o más" if d.get("r_min") else ""))
        if i == "vww_tg":
            return (f"{que} a {_num(d['nivel']['rc'])} veces el riesgo" if d["nivel"].get("rc") and int(d["nivel"].get("setups", 15)) == 1
                    else f"{que} en el nivel que toca según la jugada (VWAP o banda)")
        return f"{que} en {nombre_expr(d['nivel'])}{ex}"
    if "atr" in d:
        return f"{que} a {_num(d['atr'])} ATR"
    if "pts" in d:
        return f"{que} a {_num(d['pts'])} puntos"
    if "pct" in d:
        return f"{que} a {_num(d['pct'])} %"
    if "r" in d:
        return f"{que} a {_num(d['r'])} veces el riesgo"
    return f"{que}: {json.dumps(d)}"


def describir(s):
    lados = {"largo": "Solo compras", "corto": "Solo ventas", "ambos": "Compras y ventas (las ventas son el espejo)"}
    ses = s.get("sesion", {})
    R = dict(
        mercado=f"{s.get('simbolo', 'NQ')} · velas de {'1 hora' if s.get('tf') == 'H1' else s.get('tf', 'M5')[1:] + ' min'} · {lados.get(s.get('lados', 'ambos'))}",
        horario=f"Entradas de {ses.get('inicio', '09:30')} a {ses.get('ultima_entrada', '15:30')}, cierre a las {ses.get('cierre', '15:55')} (hora de Nueva York)",
        entrada=describir_cond(s.get("entrada_larga", {})),
        salida=[],
    )
    o = s.get("orden", {})
    if o.get("tipo") == "stop":
        R["entrada"].append("Orden stop en " + nombre_expr(o.get("nivel")) + (f" + {_num(o['atr'])} ATR" if o.get("atr") else ""))
    for x in (_dist(s.get("stop"), "Stop"), _dist(s.get("objetivo"), "Objetivo")):
        if x:
            R["salida"].append(x)
    if (s.get("stop") or {}).get("x"):
        R["salida"][0] += f", a {_num(s['stop']['x'])} veces esa distancia"
    t = s.get("trailing")
    if t and "act_r" in t:
        R["salida"].append(f"Trailing: se activa al ir {_num(t['act_r'])} veces el riesgo a favor y sigue a {_num(t['dist_r'])} veces el riesgo")
    elif t:
        R["salida"].append(f"Trailing: se activa a {_num(t['act_atr'])} ATR a favor y sigue a {_num(t['dist_atr'])} ATR")
    if s.get("salida_larga"):
        R["salida"].append("Sale si " + _min(" y ".join(describir_cond(s["salida_larga"]))))
    from . import gestion
    R["salida"] += gestion.describir(s)
    if s.get("max_barras"):
        R["salida"].append(f"Sale tras {s['max_barras']} velas")
    if s.get("max_ops_dia"):
        R["salida"].append(f"Máximo {s['max_ops_dia']} {'operaciones' if s['max_ops_dia'] > 1 else 'operación'} por día")
    return R


def _fecha(t):
    t = int(t)
    return f"{t // 10000:04d}-{t // 100 % 100:02d}-{t % 100:02d}"


def _validacion(c, e, spec):
    """La validación completa se calcula una vez y se guarda en el registro."""
    if e["validacion"]:
        try:
            v = json.loads(e["validacion"])
            # validaciones guardadas antes de sumar una prueba nueva se vuelven a calcular una vez
            if v and v.get("pruebas") and v.get("embudo_basico") is not None and (v.get("temporalidades") or not v.get("robusta", True)):
                return v
        except Exception:
            pass
    from .validate import validar
    R, _ = validar(spec, e["perfil"], n_pruebas=max(1, reg.pruebas_acumuladas(c)))
    c.execute("UPDATE estrategias SET validacion=? WHERE id=?", (json.dumps(R, default=float), e["id"]))
    c.commit()
    return R


def _prop(nombre, log=print):
    try:
        from .prop.nocturno import resumen_panel
        return resumen_panel(nombre)
    except Exception as ex:
        log(f"panel: reglas de fondeo de {nombre} ({ex})")
        return None


def _limpio(x):
    if isinstance(x, dict):
        return {k: _limpio(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_limpio(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        f = float(x)
        return None if (np.isnan(f) or np.isinf(f)) else round(f, 4)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def _estadisticas(pnl):
    """Estadísticas rápidas de una serie diaria."""
    pnl = np.asarray(pnl, float)
    if len(pnl) == 0:
        return {}
    eq = np.cumsum(pnl)
    dd = eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]
    gan = pnl[pnl > 0].sum(); per = -pnl[pnl < 0].sum()
    sd = pnl.std()
    return dict(neto=round(float(eq[-1])), dd=round(float(dd.min())), pf=round(float(gan / per), 2) if per > 0 else None,
                sharpe=round(float(pnl.mean() / sd * np.sqrt(252)), 2) if sd > 0 else None,
                dias_pos=round(float(100 * (pnl > 0).sum() / max((pnl != 0).sum(), 1)), 1))


def _diag_num(pdias, b):
    if not b or not pdias:
        return None
    k = min(len(pdias), len(b["p50"])) - 1
    eq = np.cumsum([p["pnl"] for p in pdias])
    dd = float((eq - np.maximum.accumulate(np.r_[0.0, eq])[1:]).min())
    return dict(sesiones=len(pdias), acumulado=round(float(eq[-1])), esperado=round(b["p50"][k]), malo=round(b["p5"][k]),
                retiro=round(b["p1"][k]), caida=round(dd), caida_alerta=round(b["dd_p95"][k]), caida_retiro=round(b["dd_p99"][k]))


def _pine(nombre, breve=False):
    try:
        from .pine import para_panel
        return para_panel(nombre, breve)
    except Exception:
        return None


def _ajuste(spec, original=None):
    """El último ajuste a fondo de esta estrategia: antes y después, y por qué se quedó o cambió. None = pendiente.
    original: la spec de la que esta es una versión con otra gestión; entonces se comparan las dos."""
    from . import ajustar
    if original:
        from . import gestion
        a = _ajuste(original) or {}
        perfil = profiles.cargar("dinero_real"); dias = ajustar.sesgo_dias(spec.get("simbolo", "NQ"))
        ver = lambda s: ajustar.ficha(s, perfil, dias)
        return dict(veredicto="paralela", original=ver(original), decision=None, tranquila=None, sensibilidad=a.get("sensibilidad"),
                    evaluacion=ajustar.evaluacion(original), calculado=time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
                    elegida=dict(cambios=gestion.describir(spec), ficha=ver(spec), lote=gestion.lote(spec), examen=None, reglas=describir(spec)))
    from .generator import huella
    r = ajustar.cargar(huella({k: v for k, v in spec.items() if k != "descripcion"}))
    if not r or r.get("estado") != "listo":
        return None
    out = {k: r.get(k) for k in ("decision", "veredicto", "original", "sensibilidad", "evaluacion", "calculado")}
    for k in ("elegida", "tranquila"):
        v = r.get(k)
        out[k] = dict({x: v.get(x) for x in ("cambios", "ficha", "lote", "examen")}, reglas=describir(v["spec"])) if v else None
    return out


def _validacion_limpia(nombre):
    """La prueba en años que nadie usó para diseñar (la hace otro proceso, una sola pasada). El archivo es
    estado/validacion_limpia/<nombre>.json con veredicto "pasa", "duda" o "no_pasa" (si falta, vale "estado"), periodo y
    los números. Si no existe, el panel dice "pendiente": aquí nunca se inventa un resultado."""
    from .config import ESTADO_DIR
    p = ESTADO_DIR / "validacion_limpia" / f"{nombre}.json"
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        v["veredicto"] = v.get("veredicto") or v.get("estado")
        return v if v["veredicto"] in ("pasa", "duda", "no_pasa") else None
    except (OSError, ValueError):
        return None


def _rachas(tr, dias):
    from .metrics import rachas, sesiones_anio
    t = tr[(tr.tday >= dias[0]) & (tr.tday <= dias[-1])]
    return rachas(t["pnl"].values, len(t) / max(len(dias) / sesiones_anio(dias), 0.1)) if len(t) else None


def exportar(c=None, log=print):
    t0 = time.time()
    from .strategy import backtest
    from .metrics import diario, diario_en
    from .validate import sesiones, PERIODOS
    from .data.store import m1
    c = c or reg.conectar()
    todas = reg.todas(c)

    sym_base = "NQ"
    ses = sesiones(sym_base, 20170101, 20991231)
    ses_idx = pd.Index(ses)
    out = dict(generado=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               fechas=[int(x) for x in ses], periodos={k: list(v) for k, v in PERIODOS.items()},
               estrategias=[], busquedas=[], eventos=[], corridas=[], datos=[])

    from .nombres import todos as _titulos
    titulos = _titulos(c)
    out["titulos"] = titulos
    diarios = {}
    from .gestion import paralelas
    specs = {e["nombre"]: dict(json.loads(e["spec"]), nombre=e["nombre"]) for e in todas}
    otras = paralelas([specs[e["nombre"]] for e in todas if e["estado"] != "retirada"])
    for e in todas:
        spec = json.loads(e["spec"])
        perfil = profiles.cargar(e["perfil"])
        try:
            tr = backtest(spec, perfil=perfil)
        except Exception as ex:
            log(f"panel: {e['nombre']} no se pudo simular ({ex})")
            continue
        sym = spec.get("simbolo", "NQ")
        # todas las series van sobre el mismo calendario (fechas): un día que no es sesión completa de NQ
        # (otro mercado o una media sesión) se suma a la sesión siguiente, así no se pierde ninguna operación
        d = diario_en(tr, ses)
        diarios[e["nombre"]] = d
        eq = np.round(np.cumsum(d.values)).astype(int).tolist()
        papel = reg.papel(c, e["id"])
        pdias = [dict(t=int(r["tday"]), pnl=round(float(r["pnl"]), 1), ops=int(r["ops"])) for r in papel]
        banda = json.loads(e["banda"]) if e["banda"] else None
        if banda:
            n = min(len(banda["p50"]), max(len(pdias) + 40, 90))
            banda = {k: v[:n] for k, v in banda.items() if isinstance(v, list)}
        diag, diag_txt = None, ""
        if banda and pdias:
            from .papel import diagnostico
            try:
                diag, diag_txt = diagnostico([(p["t"], p["pnl"], p["ops"]) for p in pdias], json.loads(e["banda"]))
            except Exception:
                pass
        try:
            val = _validacion(c, e, spec)
        except Exception as ex:
            log(f"panel: validación de {e['nombre']} falló ({ex})")
            val = None
        # meses
        trd = tr.copy()
        trd["mes"] = trd["tday"] // 100
        meses = trd.groupby("mes")["pnl"].sum().round().astype(int)
        # hora de entrada
        hora = pd.to_datetime(trd["entrada"]).dt.hour if "entrada" in trd else None
        por_hora = trd.groupby(hora)["pnl"].agg(["sum", "count"]).reset_index() if hora is not None else pd.DataFrame()
        # distribución anual por remuestreo de bloques (IS + OOS)
        a, b = PERIODOS["IS"][0], PERIODOS["OOS"][1]
        dio = d[(d.index >= a) & (d.index <= b)].values
        rng = np.random.default_rng(3)
        anual = []
        for _ in range(2000):
            st = rng.integers(0, len(dio) - 5, size=51)
            anual.append(np.concatenate([dio[i:i + 5] for i in st])[:252].sum())
        anual = np.array(anual)
        hist, bordes = np.histogram(anual, bins=36)
        from .config import SPECS
        sp = SPECS[sym]
        kusd = (float(sp["nocional"]) if "nocional" in sp else float(m1(sym)["c"].values[-1]) * sp["pv"]) * perfil.get("contratos", 1)
        ops = tr.copy()
        ops = ops.sort_values("entrada")
        recientes = ops.tail(30)
        out["estrategias"].append(dict(
            id=e["id"], nombre=e["nombre"], titulo=titulos.get(e["nombre"], e["nombre"]), estado=e["estado"],
            evidencia=json.loads(e["evidencia"]) if e["evidencia"] else None, origen=e["origen"], perfil=e["perfil"],
            alta=int(e["alta_tday"]), creada=e["creada"], actualizada=e["actualizada"], nota=e["nota"],
            diagnostico=diag, diagnostico_texto=diag_txt, diagnostico_num=_diag_num(pdias, json.loads(e["banda"]) if e["banda"] else None),
            descripcion=spec.get("descripcion", ""), reglas=describir(spec), spec=spec,
            simbolo=sym, clase=SPECS[sym].get("clase", "indices"), tf=spec.get("tf"), lados=spec.get("lados"),
            estadisticos=bloques_estadisticos(spec),
            equity=eq, rachas=_rachas(tr, ses), ajuste=_ajuste(spec, specs.get(otras.get(e["nombre"]))), version_de=otras.get(e["nombre"]), validacion_limpia=_validacion_limpia(e["nombre"]),
            stats=_estadisticas(d.values),
            papel=pdias, papel_stats=_estadisticas([p["pnl"] for p in pdias]),
            banda=banda, validacion=val, prop=_prop(e["nombre"], log), pine=_pine(e["nombre"]),
            meses=[[int(k), int(v)] for k, v in meses.items()],
            por_hora=[[int(r.iloc[0]), round(float(r["sum"])), int(r["count"])] for _, r in por_hora.iterrows()],
            mc_anual=dict(hist=hist.tolist(), desde=float(bordes[0]), hasta=float(bordes[-1]),
                          p5=float(np.percentile(anual, 5)), p50=float(np.percentile(anual, 50)),
                          p95=float(np.percentile(anual, 95)), prob_perdida=float((anual < 0).mean() * 100)),
            operaciones=[dict(e=str(r["entrada"]), s=str(r["salida"]), dir=int(r["dir"]), pe=float(r["px_ent"]),
                              ps=float(r["px_sal"]), pnl=round(float(r["pnl"]), 1), razon=RAZON.get(int(r["razon"]), str(r["razon"])),
                              papel=bool(r["tday"] >= e["alta_tday"])) for _, r in recientes.iterrows()],
            dispersion=[[round(float(r["mae"]) * kusd), round(float(r["mfe"]) * kusd), round(float(r["pnl"]), 1)]
                        for _, r in tr[(tr.tday >= 20170101)].iterrows()][-600:],
            ops_total=int(len(tr)),
        ))

    # cartera: estrategias no retiradas
    # una versión paralela (misma estrategia, otra gestión) es la misma apuesta: se ve aparte y no suma
    act = [s for s in out["estrategias"] if s["estado"] != "retirada" and not s["version_de"]]
    if act:
        tot = sum(diarios[s["nombre"]] for s in act)
        out["cartera"] = dict(nombres=[s["nombre"] for s in act], equity=np.round(np.cumsum(tot.values)).astype(int).tolist(),
                              stats=_estadisticas(tot.values))
        nombres = [s["nombre"] for s in out["estrategias"]]
        m = pd.DataFrame({n: diarios[n] for n in nombres})
        m = m[(m != 0).any(axis=1)]
        out["correlacion"] = dict(nombres=nombres, matriz=np.round(m.corr().fillna(0).values, 2).tolist())
        # papel combinado
        pc = {}
        for s in act:
            for p in s["papel"]:
                pc[p["t"]] = pc.get(p["t"], 0) + p["pnl"]
        out["cartera"]["papel"] = [[k, round(v, 1)] for k, v in sorted(pc.items())]

    # búsquedas
    for carpeta in sorted(RESULTS_DIR.glob("busqueda_*")):
        r = carpeta / "resumen.json"
        if not r.exists():
            continue
        try:
            res = json.loads(r.read_text(encoding="utf-8"))
        except Exception:
            continue
        cand = []
        emb = carpeta / "embudo.csv"
        if emb.exists():
            df = pd.read_csv(emb).head(20)
            cand = _limpio(df.to_dict("records"))
        partes = carpeta.name.split("_")
        fecha = f"{partes[1][:4]}-{partes[1][4:6]}-{partes[1][6:]} {partes[2][:2]}:{partes[2][2:4]}" if len(partes) > 2 else carpeta.name
        log_txt = (carpeta / "log.txt").read_text(encoding="utf-8", errors="replace")[-4000:] if (carpeta / "log.txt").exists() else ""
        out["busquedas"].append(dict(carpeta=carpeta.name, fecha=fecha, **_limpio(res), candidatas=cand, log=log_txt))

    nombres_id = {e["id"]: e["nombre"] for e in todas}
    for r in c.execute("SELECT fecha, estrategia_id, tipo, detalle FROM eventos ORDER BY id DESC LIMIT 200").fetchall():
        out["eventos"].append(dict(fecha=r[0], estrategia=nombres_id.get(r[1]), tipo=r[2], detalle=r[3]))
    for r in c.execute("SELECT inicio, fin, resumen, modo, origen FROM corridas ORDER BY id DESC LIMIT 60").fetchall():
        out["corridas"].append(dict(inicio=r[0], fin=r[1], resumen=r[2], modo=r[3] or "nocturno", origen=r[4] or "programada"))
    # lo que el generador está favoreciendo y las carteras por uso
    try:
        from .aprendizaje import cargar as _ap
        out["aprendizaje"] = _ap()
    except Exception:
        out["aprendizaje"] = None
    try:
        from .cartera import cargar as _ca
        out["carteras"] = _ca()
    except Exception:
        out["carteras"] = None

    from .config import SPECS as _SP
    try:
        from .trabajador import cfg as _cfgd
        _syms = _cfgd().get("datos", {}).get("simbolos") or list(_SP)
    except Exception:
        _syms = list(_SP)
    for sym in _syms:
        p = STORE_DIR / f"{sym}_meta.json"
        if p.exists():
            mt = json.loads(p.read_text(encoding="utf-8"))
            out["datos"].append(dict(sym=sym, clase=_SP.get(sym, {}).get("clase", "indices"), desde=mt.get("desde"), hasta=mt.get("hasta"), filas=mt.get("filas"),
                                     sesiones=mt.get("sesiones"), actualizaciones=len(mt["actualizaciones"]) if isinstance(mt.get("actualizaciones"), list) else mt.get("actualizaciones")))
    # biblioteca: todo lo aprobado, puntuado por uso, con rankings y representantes por familia
    try:
        from . import biblioteca as bib
        items = bib.listar(c)
        for x in items:
            try:
                x["reglas"] = describir(x["spec"])
            except Exception:
                x["reglas"] = None
            x["estadisticos"] = bloques_estadisticos(x["spec"])
            x["titulo"] = titulos.get(x["nombre"], x["nombre"])
            x["ops_semana"] = round(bib.ops_semana(x), 2)
            x["pine"] = _pine(x["nombre"], breve=True)
            x["validacion_limpia"] = _validacion_limpia(x["nombre"])
            x.pop("spec", None)
        out["biblioteca"] = dict(items=items, rankings=bib.rankings(items))
    except Exception as ex:
        log(f"panel: biblioteca no se pudo exportar ({ex})")
        out["biblioteca"] = dict(items=[], rankings={})
    # modo afinar: estado de cada estrategia de la cola y la versión final contra la original
    out["afinar"] = []
    try:
        from .trabajador import cfg as _cfg
        from .afinar import cargar_estado
        conf_a = _cfg().get("afinar", {})
        for n in conf_a.get("cola", []):
            ea = cargar_estado(n)
            if not ea:
                out["afinar"].append(dict(base=n, estado="en cola", ensayos_total=0))
                continue
            fa = dict(ea.get("final") or {})
            if fa.get("spec"):
                try:
                    perfil_a = profiles.cargar(ea.get("perfil", "dinero_real"))
                    tr_a = backtest(fa["spec"], perfil=perfil_a)
                    fa["equity"] = np.round(np.cumsum(diario_en(tr_a, ses).values)).astype(int).tolist()
                    fa["reglas"] = describir(fa["spec"])
                    fa["estadisticos"] = bloques_estadisticos(fa["spec"])
                except Exception as ex:
                    log(f"panel: afinado de {n} no se pudo simular ({ex})")
            ea["final"] = fa
            ea["meta"] = dict(total=conf_a.get("total"), por_noche=conf_a.get("por_noche"), estable_corridas=conf_a.get("estable_corridas"))
            out["afinar"].append(ea)
    except Exception as ex:
        log(f"panel: afinar no se pudo exportar ({ex})")
    try:
        from .trabajador import cfg
        out["config"] = cfg()
        # de la IA el panel solo muestra si está activa: no se exportan url, modelo ni el nombre de la variable de la clave
        out["config"]["ia"] = {"proveedor": (out["config"].get("ia") or {}).get("proveedor", "ninguno")}
    except Exception as ex:
        log(f"panel: la configuración no se pudo exportar ({ex})")
    # precio actual de NQ para el encabezado
    try:
        df = m1("NQ")
        ult = df.tail(1).iloc[0]
        dia = df[df.tday == ult["tday"]]
        out["mercado"] = dict(sym="NQ", ts=str(ult["ts"]), precio=float(ult["raw_c"] if "raw_c" in df else ult["c"]),
                              cambio=float(dia["c"].iloc[-1] / dia["o"].iloc[0] - 1) * 100,
                              intradia=[round(float(x), 2) for x in dia["c"].values[::15]])
    except Exception as ex:
        log(f"panel: el precio de NQ no se pudo exportar ({ex})")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(_limpio(out), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"panel: {SALIDA} ({SALIDA.stat().st_size // 1024} KB) en {time.time() - t0:.0f} s")
    return SALIDA


if __name__ == "__main__":
    exportar()
