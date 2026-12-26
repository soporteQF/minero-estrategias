"""Descarga los datos crudos gratis (una vez). Necesita git instalado.

  python -m minero.data.descargar

Las fuentes son repositorios de terceros: se fijan en un commit y cada archivo se verifica con su sha256,
así un cambio aguas arriba (o una descarga cortada) no cambia los datos en silencio. Cada archivo se baja
a un .part y solo se renombra cuando llegó completo y su sha256 coincide; un archivo a medias o distinto se
vuelve a bajar.
"""
import hashlib
import os
import subprocess
import time
import urllib.request
from ..config import RAW_DIR

USIDX = "https://github.com/yakki-minati/US.Index.Futures.Data.git"
USIDX_COMMIT = "180fb127d0249827d415a3f5d298006a08ff7a31"
BARS_COMMIT = "b8f2d8ab36e44c289036ce093bf7c9f04073a7d9"
BARS = f"https://raw.githubusercontent.com/kfccolonel1/BARS/{BARS_COMMIT}/"
ARCHIVOS_BARS = {
    "NQ/1min/NQ_1min_continuous.csv.gz": "77641a522d8aed138505b947e9d7d1d5020bd99ee08688e963a0894812514e66",
    "ES/1min/ES_1min_2025-06-20_2026-10-09_stitched.csv": "36baf1581b5a7ea2533812c101b7057cc6166162e14e089cb699650fd5c7635d",
    # ES de 3 minutos de TradingView (2024-01 a 2025-12): rellena el hueco de ES de mar 2024 a jun 2025.
    # Coincide con nuestras velas de 1 minuto en el 99 % de los cierres a 3 minutos donde se solapan.
    "ES/3min/ES_3min_2024-01-01_2025-12-19_tradingview.csv": "4f1ebcb0c7e6e2cf9eb89e13b6ab2ea81994d5465cffbbc126c257c23a3c8418",
}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def bajar_verificado(url, destino, esperado):
    """Baja url a destino pasando por destino.part; solo queda si el sha256 coincide. Devuelve si bajó."""
    if destino.exists() and sha256(destino) == esperado:
        return False
    parte = destino.with_name(destino.name + ".part")
    for intento in range(4):          # la fuente a veces responde 503 un momento: sin esto se perdía la corrida
        try:
            urllib.request.urlretrieve(url, parte); break
        except OSError:
            if intento == 3:
                raise
            time.sleep(10 * 3 ** intento)
    real = sha256(parte)
    if real != esperado:
        parte.unlink(missing_ok=True)
        raise RuntimeError(f"{destino.name}: sha256 {real} no coincide con el esperado {esperado}")
    os.replace(parte, destino)
    return True


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    destino = RAW_DIR / "usidx"
    if not (destino / "NQ").exists():
        print("Clonando contratos 2017-2024 (unos 700 MB)...")
        subprocess.run(["git", "clone", "--depth", "1", USIDX, str(destino)], check=True)
    # el clon tiene que estar en el commit fijado (si el repositorio de origen cambia, se avisa)
    r = subprocess.run(["git", "-C", str(destino), "rev-parse", "HEAD"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip() != USIDX_COMMIT:
        print(f"Aviso: raw/usidx está en {r.stdout.strip()[:10]} y no en el commit fijado {USIDX_COMMIT[:10]}")
    (RAW_DIR / "bars").mkdir(exist_ok=True)
    for a, esperado in ARCHIVOS_BARS.items():
        p = RAW_DIR / "bars" / a.split("/")[-1]
        if bajar_verificado(BARS + a, p, esperado):
            print("Descargado y verificado", a)
    print("Datos crudos listos en", RAW_DIR)


if __name__ == "__main__":
    main()
