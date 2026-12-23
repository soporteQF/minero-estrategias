"""Avisos de errores que no detienen nada pero no deben pasar en silencio (salen en el registro de la
corrida, por la salida de errores)."""
import sys

CONTEO = {}


def aviso(donde, error):
    CONTEO[donde] = CONTEO.get(donde, 0) + 1
    if CONTEO[donde] <= 3:   # los tres primeros de cada lugar; después solo se cuentan
        print(f"aviso [{donde}]: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
