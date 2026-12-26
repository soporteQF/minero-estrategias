"""Copia tus velas limpias a estado/datos/limpias/ para que las use GitHub Actions. Solo si el repositorio es PRIVADO.

  python scripts/velas_al_repo.py CARPETA      # CARPETA tiene {SYM}_limpias.parquet (los hace minero.data.limpias)

Pregunta a GitHub si el repositorio es privado y, si no lo es o no se puede saber, no copia nada. Tampoco acepta velas
de antes de sep-2016 (años del examen y de reserva) ni archivos de más de 95 MB. No hace commit ni push: dice qué falta.
Si algún día vuelve a ser público, saca antes esos archivos; el historial los conserva.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "estado" / "datos" / "limpias"


def visibilidad():
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.strip()
        repo = "/".join(url.removesuffix(".git").replace(":", "/").split("/")[-2:])
        return json.loads(subprocess.run(["gh", "api", f"repos/{repo}"], capture_output=True, text=True, check=True).stdout).get("visibility")
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None


def main(argv=None):
    import pandas as pd
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 1:
        sys.exit(__doc__)
    v = visibilidad()
    if v != "private":
        sys.exit(f"No copié nada: el repositorio no figura como privado ({v or 'no pude comprobarlo'}).")
    archivos = sorted(Path(a[0]).glob("*_limpias.parquet"))
    if not archivos:
        sys.exit(f"No hay archivos _limpias.parquet en {a[0]}")
    for f in archivos:
        if f.stat().st_size > 95e6:
            sys.exit(f"{f.name} pesa más de 95 MB y GitHub no lo acepta")
        if pd.read_parquet(f, columns=["ts"])["ts"].min() < pd.Timestamp("2016-08-31"):
            sys.exit(f"{f.name} trae años del examen o de reserva: no entra")
    DESTINO.mkdir(parents=True, exist_ok=True)
    for f in archivos:
        shutil.copy2(f, DESTINO / f.name)
        print("copiado", f.name)
    print("Ahora: git add -f estado/datos/limpias && git commit && git push, y una corrida completa.")


if __name__ == "__main__":
    main()
