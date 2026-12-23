"""Vigilante del trabajador: decide si esta ejecución del workflow corre el ciclo o no hace nada.

GitHub atrasa o salta a veces los horarios programados. Por eso el workflow tiene, además del horario
principal de cada corrida, dos o tres horarios de respaldo. Cada vez que arranca por horario, este script
mira en estado/ultimas.json cuándo terminó la última corrida de ese modo: si ya hubo una dentro de la
ventana de hoy (programada, de respaldo o lanzada a mano), no hace nada; si no, corre el ciclo.
Las ejecuciones a mano siempre corren.
"""
import datetime as dt
import json
import os
from pathlib import Path

PRINCIPAL = {"30 1 * * *": "nocturno", "0 17 * * *": "mediodia"}
RESPALDO = {"17 3 * * *": "nocturno", "47 5 * * *": "nocturno", "13 8 * * *": "nocturno",
            "23 18 * * *": "mediodia", "41 20 * * *": "mediodia"}
INICIO_VENTANA = {"nocturno": (0, 45), "mediodia": (16, 30)}   # hora UTC desde la que cuenta "la corrida de hoy"


def decidir(evento, horario, modo_manual, ultimas, ahora):
    if evento != "schedule":
        return True, (modo_manual or "nocturno"), "manual", "ejecución a mano"
    if horario in PRINCIPAL:
        modo, origen = PRINCIPAL[horario], "programada"
    elif horario in RESPALDO:
        modo, origen = RESPALDO[horario], "respaldo"
    else:
        return False, "nocturno", "programada", f"horario desconocido: {horario}"
    h, m = INICIO_VENTANA[modo]
    inicio = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
    if ahora < inicio:
        inicio -= dt.timedelta(days=1)
    fin = (ultimas.get(modo) or {}).get("fin")
    if fin:
        t = dt.datetime.strptime(fin, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if t >= inicio:
            return False, modo, origen, f"la corrida {modo} de esta ventana ya corrió ({fin}, {ultimas[modo].get('origen')})"
    return True, modo, origen, f"no hay corrida {modo} desde {inicio:%Y-%m-%d %H:%M} UTC"


if __name__ == "__main__":
    ruta = Path(__file__).resolve().parent.parent / "estado" / "ultimas.json"
    try:
        ultimas = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        ultimas = {}
    correr, modo, origen, motivo = decidir(os.environ.get("EVENTO", ""), os.environ.get("HORARIO", ""),
                                           os.environ.get("MODO_MANUAL", ""), ultimas, dt.datetime.now(dt.timezone.utc))
    print(f"vigilante: {'corre' if correr else 'no hace nada'} · modo {modo} · origen {origen} · {motivo}")
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a", encoding="utf-8") as f:
        f.write(f"correr={'true' if correr else 'false'}\nmodo={modo}\norigen={origen}\n")
