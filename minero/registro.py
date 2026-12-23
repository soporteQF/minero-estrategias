"""Registro de estrategias en un archivo SQLite (DATA_DIR/registro.db). Portátil: funciona igual en tu PC.

Estados: incubando (en papel, todavía sin probar en vivo) -> viva (pasó la incubación) -> retirada.
"""
import json
import sqlite3
import time
from .config import ESTADO_DIR

ESQUEMA = """
CREATE TABLE IF NOT EXISTS estrategias (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nombre TEXT UNIQUE, huella TEXT, origen TEXT, perfil TEXT,
  estado TEXT, alta_tday INTEGER, creada TEXT, actualizada TEXT,
  spec TEXT, validacion TEXT, banda TEXT, nota TEXT
);
CREATE TABLE IF NOT EXISTS papel (
  estrategia_id INTEGER, tday INTEGER, pnl REAL, ops INTEGER,
  PRIMARY KEY (estrategia_id, tday)
);
CREATE TABLE IF NOT EXISTS eventos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, estrategia_id INTEGER, tipo TEXT, detalle TEXT
);
CREATE TABLE IF NOT EXISTS corridas (
  id INTEGER PRIMARY KEY AUTOINCREMENT, inicio TEXT, fin TEXT, resumen TEXT
);
"""


def ahora():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def conectar(ruta=None):
    ESTADO_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(ruta or ESTADO_DIR / "registro.db"))
    c.row_factory = sqlite3.Row
    c.executescript(ESQUEMA)
    cols = {r[1] for r in c.execute("PRAGMA table_info(estrategias)")}
    if "evidencia" not in cols:   # resultado de la prueba secuencial del papel
        c.execute("ALTER TABLE estrategias ADD COLUMN evidencia TEXT")
        c.commit()
    if "modo" not in {r[1] for r in c.execute("PRAGMA table_info(corridas)")}:   # nocturno o mediodía
        c.execute("ALTER TABLE corridas ADD COLUMN modo TEXT DEFAULT 'nocturno'")
    if "origen" not in {r[1] for r in c.execute("PRAGMA table_info(corridas)")}:   # programada, respaldo o manual
        c.execute("ALTER TABLE corridas ADD COLUMN origen TEXT DEFAULT 'programada'")
        c.commit()
    return c


def alta(c, spec, origen, perfil, alta_tday, validacion=None, banda=None, estado="incubando", huella=None):
    nombre = spec["nombre"]
    if c.execute("SELECT 1 FROM estrategias WHERE nombre=?", (nombre,)).fetchone():
        return None
    cur = c.execute(
        "INSERT INTO estrategias (nombre, huella, origen, perfil, estado, alta_tday, creada, actualizada, spec, validacion, banda) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (nombre, huella, origen, perfil, estado, int(alta_tday), ahora(), ahora(), json.dumps(spec, ensure_ascii=False),
         json.dumps(validacion, default=str, ensure_ascii=False) if validacion else None, json.dumps(banda) if banda else None))
    evento(c, cur.lastrowid, "alta", f"{origen}; papel desde {alta_tday}; estado {estado}")
    c.commit()
    return cur.lastrowid


def evento(c, eid, tipo, detalle):
    c.execute("INSERT INTO eventos (fecha, estrategia_id, tipo, detalle) VALUES (?,?,?,?)", (ahora(), eid, tipo, detalle))


def activas(c):
    return [dict(r) for r in c.execute("SELECT * FROM estrategias WHERE estado IN ('incubando','viva','confirmada') ORDER BY id")]


def todas(c):
    return [dict(r) for r in c.execute("SELECT * FROM estrategias ORDER BY id")]


def cambiar_estado(c, eid, estado, motivo):
    c.execute("UPDATE estrategias SET estado=?, actualizada=?, nota=? WHERE id=?", (estado, ahora(), motivo, eid))
    evento(c, eid, estado, motivo)
    c.commit()


def guardar_evidencia(c, eid, ev):
    c.execute("UPDATE estrategias SET evidencia=? WHERE id=?", (json.dumps(ev, default=float), eid))
    c.commit()


def guardar_papel(c, eid, dias):
    """dias: lista de (tday, pnl, ops)."""
    c.executemany("INSERT OR REPLACE INTO papel (estrategia_id, tday, pnl, ops) VALUES (?,?,?,?)",
                  [(eid, int(t), float(p), int(o)) for t, p, o in dias])
    c.commit()


def papel(c, eid):
    return [dict(r) for r in c.execute("SELECT tday, pnl, ops FROM papel WHERE estrategia_id=? ORDER BY tday", (eid,))]
