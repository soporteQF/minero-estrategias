"""Carga y revisa las reglas de cada prop firm (un JSON por firma/programa/tamaño en reglas/).

Cada archivo guarda las fuentes (URL y fecha de lectura) y la lista `no_verificado` con lo que no se pudo
confirmar en la web de la firma. El simulador avisa de esos campos en cada informe.
"""
import json
from pathlib import Path

CARPETA = Path(__file__).resolve().parents[2] / "reglas"
TIPOS_DD = {"estatico": 0, "eod_trailing": 1, "intradia_trailing": 2}
TIPOS_DIARIA = {"pausa": 0, "falla": 1}
TRAS_PAGO = {"nada": 0, "lock": 1, "piso_a_cero": 2}


def lista():
    return sorted(p.stem for p in CARPETA.glob("*.json"))


def cargar(rid: str) -> dict:
    r = json.loads((CARPETA / f"{rid}.json").read_text(encoding="utf-8"))
    revisar(r)
    return r


def revisar(r: dict):
    """Errores de forma: lanza ValueError si falta algo que el simulador necesita."""
    for k in ("id", "firma", "programa", "mercado", "tamano", "fases", "fuentes"):
        if k not in r:
            raise ValueError(f"{r.get('id')}: falta '{k}'")
    if not r["fuentes"]:
        raise ValueError(f"{r['id']}: sin fuentes")
    for f in r["fuentes"]:
        if not f.get("url") or not f.get("leido"):
            raise ValueError(f"{r['id']}: cada fuente necesita url y fecha de lectura")
    for fase in r["fases"] + ([r["fondeada"]] if r.get("fondeada") else []):
        if fase["drawdown"]["tipo"] not in TIPOS_DD:
            raise ValueError(f"{r['id']}: tipo de drawdown desconocido")
        pd_ = fase.get("perdida_diaria")
        if pd_ and pd_["tipo"] not in TIPOS_DIARIA:
            raise ValueError(f"{r['id']}: tipo de pérdida diaria desconocido")
    if r.get("fondeada") and r["fondeada"]["pago"].get("tras_pago", "nada") not in TRAS_PAGO:
        raise ValueError(f"{r['id']}: tras_pago desconocido")


def avisos(r: dict) -> list:
    return [f"{x['campo']}: {x['nota']}" for x in r.get("no_verificado", [])]
