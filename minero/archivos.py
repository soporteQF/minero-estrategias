"""Escrituras atómicas: se escribe a un archivo temporal en la misma carpeta y se reemplaza de una vez.
Si la corrida se corta a mitad de una escritura, queda el archivo anterior entero y no uno cortado."""
import os
from pathlib import Path


def _tmp(p):
    p = Path(p)
    return p.with_name(p.name + ".tmp")


def texto(p, contenido):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    t = _tmp(p)
    t.write_text(contenido, encoding="utf-8")
    os.replace(t, p)


def binario(p, contenido):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    t = _tmp(p)
    t.write_bytes(contenido)
    os.replace(t, p)


def parquet(df, p):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    t = _tmp(p)
    df.to_parquet(t, index=False)
    os.replace(t, p)
