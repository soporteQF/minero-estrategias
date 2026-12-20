"""Rutas y especificaciones de instrumentos."""
import os
from pathlib import Path

# Carpeta de datos persistente (en la nube del proyecto). Se puede cambiar con MINERO_DATA.
DATA_DIR = Path(os.environ.get("MINERO_DATA", "/mnt/project-files/minero"))
RAW_DIR = DATA_DIR / "raw"
STORE_DIR = DATA_DIR / "store"
# Estado compartido entre GitHub Actions y tu PC: registro, datos nuevos y resúmenes. Vive en el repo (carpeta estado/).
ESTADO_DIR = Path(os.environ.get("MINERO_ESTADO", Path(__file__).resolve().parent.parent / "estado"))
RESULTS_DIR = ESTADO_DIR / "resultados"
EXTRA_DIR = ESTADO_DIR / "datos"

# Especificaciones. pv = USD por punto del contrato MICRO (MNQ, MES, MYM) que es lo que se opera.
SPECS = {
    "NQ": dict(tick=0.25, pv=2.0, micro="MNQ", comm=1.50),
    "ES": dict(tick=0.25, pv=5.0, micro="MES", comm=1.50),
    "YM": dict(tick=1.0, pv=0.5, micro="MYM", comm=1.50),
}

TIMEFRAMES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60}
RTH_OPEN = 9 * 60 + 30   # 9:30 ET en minutos del día
RTH_CLOSE = 16 * 60      # 16:00 ET
