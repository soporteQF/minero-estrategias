"""Las velas propias van en este repositorio con candado: cualquiera ve los archivos, nadie los abre sin la clave.

La clave es una contraseña larga y al azar que el dueño guarda una sola vez en GitHub (secreto VELAS_CLAVE). De ella sale
(Argon2id) un par de llaves X25519: la pública se publica en estado/velas/llave.json y con ella se CIERRA desde cualquier
computadora; solo quien tiene la contraseña puede ABRIR. Todo es libsodium (PyNaCl, SealedBox), nada propio.

  estado/velas/busqueda/     velas limpias desde sep-2016: las usa el almacén de siempre (minero.data.build)
  estado/velas/importados/   lo importado con minero.data.importar
  estado/velas/examen/       2014 a jul-2016: solo minero.examen_limpio, una vez por estrategia
  estado/velas/reserva/      2011 a 2013: NADIE la abre; este programa se niega

  python -m minero.data.candado_velas llave            # con VELAS_CLAVE: publica la llave pública (flujo "Velas", en GitHub)
  python -m minero.data.candado_velas cerrar CARPETA   # CARPETA tiene busqueda/ importados/ examen/ reserva/
  python -m minero.data.candado_velas abrir            # con VELAS_CLAVE: deja las velas en MINERO_PRIVADO
  python -m minero.data.candado_velas quitar           # con VELAS_CLAVE y solo si el repositorio es privado: quita el candado
  python -m minero.data.candado_velas revisar          # antes de subir estado/: que no salga ninguna vela abierta

Sin la clave no se rompe nada: el minero sigue con las fuentes públicas y lo avisa en la corrida.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..config import ESTADO_DIR, PRIVADO_DIR

GRUPOS = ("busqueda", "importados", "examen", "reserva")
SE_ABREN = ("busqueda", "importados", "examen")       # la reserva (2011 a 2013) no está y no debe estar
SAL = b"velas-minero-v1!"                               # fija a propósito: la fuerza está en la contraseña, que es al azar
FIN = ".cerrado"


class ClaveMala(Exception):
    pass


def carpeta():
    return ESTADO_DIR / "velas"


def _privada(clave):
    from nacl.public import PrivateKey
    from nacl.pwhash import argon2id
    clave = (clave or "").strip()
    if len(clave) < 40 or len(set(clave)) < 15:
        raise ClaveMala("la clave tiene que ser al azar y de 40 caracteres o más (mejor 64)")
    return PrivateKey(argon2id.kdf(32, clave.encode(), SAL, opslimit=argon2id.OPSLIMIT_MODERATE, memlimit=argon2id.MEMLIMIT_MODERATE))


def _publica():
    from nacl.public import PublicKey
    try:
        return PublicKey(base64.b64decode(json.loads((carpeta() / "llave.json").read_text(encoding="utf-8"))["publica"]))
    except (OSError, ValueError, KeyError):
        return None


def publicar_llave(clave):
    p = _privada(clave).public_key; vieja = _publica()
    if vieja and bytes(vieja) == bytes(p):
        return False
    if any(carpeta().rglob("*" + FIN)):
        raise ClaveMala("la clave cambió y ya hay velas cerradas con la anterior: hay que volver a cerrarlas (borra estado/velas y empieza de nuevo)")
    carpeta().mkdir(parents=True, exist_ok=True)
    (carpeta() / "llave.json").write_text(json.dumps(dict(tipo="X25519, SealedBox de libsodium", publica=base64.b64encode(bytes(p)).decode()), indent=1), encoding="utf-8")
    return True


def cerrar(origen):
    from nacl.public import SealedBox
    pub = _publica()
    if pub is None:
        raise ClaveMala("falta la llave pública (estado/velas/llave.json): corre primero el flujo Velas con la acción llave")
    caja, out = SealedBox(pub), []
    for g in GRUPOS:
        for f in sorted((Path(origen) / g).glob("*")):
            datos = f.read_bytes()
            if len(datos) > 95e6:
                raise ValueError(f"{f.name} pesa más de 95 MB y GitHub no lo acepta")
            d = carpeta() / g / (f.name + FIN); d.parent.mkdir(parents=True, exist_ok=True)
            d.write_bytes(caja.encrypt(datos)); out.append(f"{g}/{f.name}")
    return out


def hay():
    return any(p.suffix == FIN for g in SE_ABREN for p in (carpeta() / g).glob("*")) or (carpeta() / "abiertas").exists()


def abrir(clave, destino=None, grupos=SE_ABREN):
    """Deja las velas abiertas en destino (fuera del repositorio). Devuelve lo que abrió."""
    from nacl.exceptions import CryptoError
    from nacl.public import SealedBox
    if set(grupos) - set(SE_ABREN):
        raise PermissionError("la reserva de 2011 a 2013 no se abre")
    destino = Path(destino or PRIVADO_DIR); out = []
    libres = carpeta() / "abiertas"
    if libres.exists():                       # repositorio privado y sin candado: solo se copian
        for g in grupos:
            for f in sorted((libres / g).glob("*")):
                (destino / g).mkdir(parents=True, exist_ok=True); shutil.copy2(f, destino / g / f.name); out.append(f"{g}/{f.name}")
        return out
    llave = _privada(clave); caja = SealedBox(llave)
    for g in grupos:
        for f in sorted((carpeta() / g).glob("*" + FIN)):
            try:
                datos = caja.decrypt(f.read_bytes())
            except CryptoError:
                raise ClaveMala("la clave guardada no abre las velas") from None
            d = destino / g / f.name[: -len(FIN)]; d.parent.mkdir(parents=True, exist_ok=True)
            tmp = d.with_name(d.name + ".part"); tmp.write_bytes(datos); os.replace(tmp, d); out.append(f"{g}/{d.name}")
    return out


def quitar(clave, visibilidad):
    if visibilidad != "private":
        raise PermissionError(f"no se quita el candado: el repositorio no figura como privado ({visibilidad or 'no se sabe'})")
    libres = carpeta() / "abiertas"
    if libres.exists():
        return []
    tmp = carpeta() / "abiertas.part"; shutil.rmtree(tmp, ignore_errors=True)
    out = abrir(clave, tmp)
    os.replace(tmp, libres)
    for g in SE_ABREN:
        shutil.rmtree(carpeta() / g, ignore_errors=True)       # la reserva sigue cerrada
    return out


def aviso():
    """Texto para la corrida si hay velas cerradas y no se pudieron abrir. None si todo está bien."""
    if hay() and not any((PRIVADO_DIR / "busqueda").glob("*.parquet")):
        return "tus velas siguen cerradas (falta la clave VELAS_CLAVE en GitHub o no es la correcta); esta corrida usó solo las fuentes públicas"
    return None


# estaban abiertas desde antes del candado; se toleran solo hasta que sus copias cerradas estén en estado/velas/importados
DE_ANTES = {"estado/datos/importados/ES_20240226_20250627.parquet", "estado/datos/importados/NQ_20240226_20261014.parquet"}


def visibles(rutas, privado=False):
    """De una lista de rutas del repositorio, las que parecen velas abiertas."""
    malas = []
    for r in rutas:
        n = r.split("/")[-1]
        es_vela = n.endswith((".parquet", ".parquet.part", ".feather", ".csv.gz", ".zip", ".pkl", ".npy", ".npz"))
        permitida = r.startswith("estado/datos/") and r.count("/") == 2 and "_extra" in n and n.endswith(".parquet")    # lo de cada noche, de fuentes públicas
        permitida |= r.startswith("estado/afinar/") and n == "ensayos.csv.gz"                                          # parámetros probados, sin precios
        if (es_vela and not permitida and not (privado and r.startswith("estado/velas/abiertas/"))) or n.endswith("_M1.parquet"):
            malas.append(r)
    return malas


def _revisar():
    raiz = Path(__file__).resolve().parents[2]
    g = lambda *a: subprocess.run(["git", "-c", "core.quotepath=off", *a], cwd=raiz, capture_output=True, text=True, check=True).stdout.splitlines()
    return visibles(set(g("ls-files")) | set(g("ls-files", "-o", "estado")), os.environ.get("VISIBILIDAD") == "private")


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    clave = os.environ.get("VELAS_CLAVE", "")
    accion = a[0] if a else ""
    try:
        if accion == "llave":
            print("llave pública publicada" if publicar_llave(clave) else "la llave pública ya era esa")
        elif accion == "cerrar" and len(a) == 2:
            print("cerrados:", ", ".join(cerrar(a[1])))
        elif accion == "abrir":
            if not hay():
                print("no hay velas cerradas en estado/velas"); return 0
            if not clave.strip() and not (carpeta() / "abiertas").exists():
                print("::warning::Falta la clave VELAS_CLAVE: la corrida sigue solo con las fuentes públicas"); return 0
            try:
                print("abiertas:", ", ".join(abrir(clave)))
            except ClaveMala as e:
                shutil.rmtree(PRIVADO_DIR, ignore_errors=True)
                print(f"::warning::{e}: la corrida sigue solo con las fuentes públicas")
        elif accion == "quitar":
            print("sin candado:", ", ".join(quitar(clave, os.environ.get("VISIBILIDAD"))))
        elif accion == "revisar":
            m = _revisar()
            if not (carpeta() / "importados").exists():
                m = [x for x in m if x not in DE_ANTES]
            if m:
                print("::error::Hay velas abiertas que no pueden subirse:", ", ".join(m)); return 1
            print("ninguna vela abierta en el repositorio")
        else:
            print(__doc__); return 2
    except (ClaveMala, PermissionError, ValueError) as e:
        print(f"::error::{e}"); return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
