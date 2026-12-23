"""Perfiles de objetivo: costos, tamaño, reglas y filtros de aprobación. Son archivos JSON en profiles/."""
import json
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "profiles"


def cargar(nombre: str) -> dict:
    p = json.loads((CARPETA / f"{nombre}.json").read_text(encoding="utf-8"))
    if "hereda" in p:
        base = cargar(p["hereda"])
        base.update({k: v for k, v in p.items() if k != "hereda"})
        p = base
    return p
