"""Koneksi & helper SQLite (history irigasi, info tanaman, override skenario)."""
import sqlite3
from contextlib import contextmanager
from datetime import date

from src.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS soils (
    soil_type   TEXT PRIMARY KEY,
    fc_volumetric REAL NOT NULL,
    pwp_volumetric REAL NOT NULL,
    sumber      TEXT NOT NULL DEFAULT 'FAO Irrigation & Drainage Paper 56 Tab.19'
);

CREATE TABLE IF NOT EXISTS crops (
    crop        TEXT PRIMARY KEY,
    variety     TEXT,
    cycle_days  INTEGER NOT NULL,
    kc_initial  REAL NOT NULL,
    kc_mid      REAL NOT NULL,
    kc_late     REAL NOT NULL,
    root_depth_m REAL NOT NULL,
    depletion_p REAL NOT NULL,
    fase_veg_end  INTEGER NOT NULL,
    fase_gen_end  INTEGER NOT NULL,
    sumber      TEXT NOT NULL DEFAULT 'FAO Irrigation & Drainage Paper 56 Tab.11-22'
);

CREATE TABLE IF NOT EXISTS zones (
    zone_id     INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    area_m2     REAL NOT NULL,
    soil_type   TEXT NOT NULL REFERENCES soils(soil_type),
    crop        TEXT NOT NULL REFERENCES crops(crop),
    planted_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS irrigation_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id     INTEGER NOT NULL REFERENCES zones(zone_id),
    date_time   TEXT NOT NULL,
    action      TEXT NOT NULL,
    duration_min INTEGER,
    volume_liters REAL,
    source      TEXT NOT NULL DEFAULT 'agent'
);

CREATE TABLE IF NOT EXISTS scenario_overrides (
    scope TEXT NOT NULL,
    key   TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (scope, key)
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id  TEXT PRIMARY KEY,
    title   TEXT NOT NULL,
    topic   TEXT NOT NULL,
    content TEXT NOT NULL
);
"""


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        # FTS5 knowledge base (sinkron dengan tabel documents)
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5("
            "title, content, content='documents', content_rowid='rowid', tokenize='unicode61')"
        )
        conn.executescript(
            """
            CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
                INSERT INTO documents_fts(rowid, title, content)
                VALUES (new.rowid, new.title, new.content);
            END;
            CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
                INSERT INTO documents_fts(documents_fts, rowid, title, content)
                VALUES ('delete', old.rowid, old.title, old.content);
            END;
            """
        )


def list_zones() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT z.*, c.crop, c.variety, c.cycle_days FROM zones z
               JOIN crops c ON c.crop = z.crop ORDER BY z.zone_id"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_zone(zone_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT z.*, c.crop, c.variety, c.cycle_days, c.kc_initial, c.kc_mid,
                      c.kc_late, c.root_depth_m, c.depletion_p, c.fase_veg_end,
                      c.fase_gen_end, c.sumber AS crop_sumber
               FROM zones z JOIN crops c ON c.crop = z.crop WHERE z.zone_id = ?""",
            (zone_id,),
        ).fetchone()
        return dict(row) if row else None


def get_soil_params(soil_type: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM soils WHERE soil_type = ?", (soil_type,)
        ).fetchone()
        return dict(row) if row else None


def log_irrigation(zone_id: int, action: str, duration_min: int | None,
                   volume_liters: float | None, source: str = "agent",
                   date_time: str | None = None):
    """Catat event irigasi. `date_time` opsional utk injeksi skenario."""
    from datetime import datetime
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO irrigation_log (zone_id, date_time, action, "
            "duration_min, volume_liters, source) VALUES (?, ?, ?, ?, ?, ?)",
            (zone_id, date_time or datetime.now().isoformat(timespec="seconds"),
             action, duration_min, volume_liters, source),
        )


def get_irrigation_history(zone_id: int, days: int = 7) -> list[dict]:
    cutoff = date.today().toordinal() - days
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM irrigation_log WHERE zone_id = ? ORDER BY date_time DESC",
            (zone_id,),
        ).fetchall()
        result = []
        for r in rows:
            d = r["date_time"][:10]
            if date.fromisoformat(d).toordinal() >= cutoff:
                result.append(dict(r))
        return result


def set_override(scope: str, key: str, value: str):
    """Dipakai evaluator untuk injeksi kondisi deterministik per skenario."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO scenario_overrides (scope, key, value) "
            "VALUES (?, ?, ?)", (scope, key, value),
        )


def clear_overrides():
    with get_connection() as conn:
        conn.execute("DELETE FROM scenario_overrides")


def get_override(scope: str, key: str) -> str | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM scenario_overrides WHERE scope = ? AND key = ?",
            (scope, key),
        ).fetchone()
        return row["value"] if row else None
