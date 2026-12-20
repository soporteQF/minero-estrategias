"""Descarga los datos crudos gratis (una vez). Necesita git instalado.

  python -m minero.data.descargar
"""
import subprocess
import urllib.request
from ..config import RAW_DIR

USIDX = "https://github.com/yakki-minati/US.Index.Futures.Data.git"
BARS = "https://raw.githubusercontent.com/kfccolonel1/BARS/main/"
ARCHIVOS_BARS = ["NQ/1min/NQ_1min_continuous.csv.gz", "ES/1min/ES_1min_2025-06-20_2026-10-09_stitched.csv"]


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    destino = RAW_DIR / "usidx"
    if not (destino / "NQ").exists():
        print("Clonando contratos 2017-2024 (unos 700 MB)...")
        subprocess.run(["git", "clone", "--depth", "1", USIDX, str(destino)], check=True)
    (RAW_DIR / "bars").mkdir(exist_ok=True)
    for a in ARCHIVOS_BARS:
        p = RAW_DIR / "bars" / a.split("/")[-1]
        if not p.exists():
            print("Descargando", a)
            urllib.request.urlretrieve(BARS + a, p)
    print("Datos crudos listos en", RAW_DIR)


if __name__ == "__main__":
    main()
