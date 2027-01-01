"""Rutas y especificaciones de instrumentos."""
import os
from pathlib import Path

# Carpeta de datos persistente (en la nube del proyecto). Se puede cambiar con MINERO_DATA.
DATA_DIR = Path(os.environ.get("MINERO_DATA", "/mnt/project-files/minero"))
RAW_DIR = DATA_DIR / "raw"
STORE_DIR = DATA_DIR / "store"
# Velas propias ya abiertas (minero/data/candado_velas.py). Fuera de raw/, que en GitHub queda en una caché pública, y del repo.
PRIVADO_DIR = Path(os.environ.get("MINERO_PRIVADO", DATA_DIR / "privado"))
# Estado compartido entre GitHub Actions y tu PC: registro, datos nuevos y resúmenes. Vive en el repo (carpeta estado/).
ESTADO_DIR = Path(os.environ.get("MINERO_ESTADO", Path(__file__).resolve().parent.parent / "estado"))
RESULTS_DIR = ESTADO_DIR / "resultados"
EXTRA_DIR = ESTADO_DIR / "datos"

# Especificaciones. pv = USD por punto del contrato MICRO (MNQ, MES, MYM) que es lo que se opera.
# Índices: pv = USD por punto del contrato MICRO (MNQ, MES, MYM), que es lo que se opera.
# Cripto y forex: 1 unidad = 10.000 USD de nocional a precio de hoy (en cripto, un perpetuo de 10.000 USD;
# en forex, un minilote aproximado). comm = comisión de ida y vuelta por unidad, en USD; slip_ticks =
# deslizamiento por lado en ticks (incluye la mitad del spread en forex).
SPECS = {
    "NQ": dict(tick=0.25, pv=2.0, micro="MNQ", comm=1.50, clase="indices"),
    "ES": dict(tick=0.25, pv=5.0, micro="MES", comm=1.50, clase="indices"),
    "YM": dict(tick=1.0, pv=0.5, micro="MYM", comm=1.50, clase="indices"),
    # Binance: comisión de taker de perpetuos ~0,04 % por lado -> 8 USD ida y vuelta por 10.000 USD
    "BTC": dict(tick=1.0, nocional=10000, micro="BTC 10k", comm=8.0, slip_ticks=1, clase="cripto", par="BTCUSDT", desde="2017-08"),
    "ETH": dict(tick=0.1, nocional=10000, micro="ETH 10k", comm=8.0, slip_ticks=3, clase="cripto", par="ETHUSDT", desde="2017-08"),
    # Dukascopy (precio BID): comisión ECN ~7 USD por 100.000 ida y vuelta -> 0,7 por 10.000; 0,3 pips por lado
    "EURUSD": dict(tick=0.00001, nocional=10000, micro="minilote", comm=0.7, slip_ticks=3, clase="forex", decimales=5),
    "GBPUSD": dict(tick=0.00001, nocional=10000, micro="minilote", comm=0.7, slip_ticks=4, clase="forex", decimales=5),
    "USDJPY": dict(tick=0.001, nocional=10000, micro="minilote", comm=0.7, slip_ticks=3, clase="forex", decimales=3),
}
CLASES = {"indices": ["NQ", "ES", "YM"], "cripto": ["BTC", "ETH"], "forex": ["EURUSD", "GBPUSD", "USDJPY"]}
NOMBRE_CLASE = {"indices": "Índices de EE. UU.", "cripto": "Cripto", "forex": "Forex"}


def clase_de(sym):
    return SPECS.get(sym, {}).get("clase", "indices")

TIMEFRAMES = {"M1": 1, "M3": 3, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D": 1440}   # H4 y D: operaciones de varios días
RTH_OPEN = 9 * 60 + 30   # 9:30 ET en minutos del día
RTH_CLOSE = 16 * 60      # 16:00 ET
