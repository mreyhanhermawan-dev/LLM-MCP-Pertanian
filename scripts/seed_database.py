"""Inisialisasi SQLite + data demo 3 zona (padi, jagung, sayuran).

Jalankan: python scripts/seed_database.py
Parameter agronomis bersumber FAO Irrigation & Drainage Paper 56.
Database dibangun ulang dari nol agar hasil selalu deterministik.
"""
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import DB_PATH  # noqa: E402
from src.mcp_server.database import init_db  # noqa: E402


def seed():
    if DB_PATH.exists():
        DB_PATH.unlink()  # reset total -> deterministik
    init_db()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    soils = [
        # (soil_type, fc, pwp) — FAO 56 Tab.19
        ("lempung", 0.32, 0.17),
        ("pasiran", 0.20, 0.07),
    ]
    crops = [
        # crop, variety, cycle, kc_i, kc_m, kc_l, zr_m, p, veg_end, gen_end
        ("padi", "Cihea", 110, 1.05, 1.20, 0.90, 0.50, 0.35, 55, 85),
        ("jagung", "Bisi-2", 100, 0.30, 1.20, 0.60, 0.50, 0.55, 50, 80),
        ("sawi", "Sawi Hijau", 45, 0.70, 1.05, 0.95, 0.30, 0.40, 25, 38),
    ]
    zones = [
        # zone_id, nama, area m2, soil, crop, umur tanam (hari)
        (1, "Zona Sawah Padi", 2000, "lempung", "padi", 40),
        (2, "Zona Ladang Jagung", 1500, "lempung", "jagung", 22),
        (3, "Zona Sayuran Sawi", 400, "pasiran", "sawi", 12),
    ]

    cur.executemany(
        "INSERT INTO soils VALUES (?, ?, ?, 'FAO I&D Paper 56 Tab.19')", soils)
    cur.executemany(
        "INSERT INTO crops VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
        "'FAO I&D Paper 56 Tab.11-22')",
        [(c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], c[9])
         for c in crops],
    )
    today = date.today()
    for zid, nama, area, soil, crop, umur in zones:
        planted = (today - timedelta(days=umur)).isoformat()
        cur.execute(
            "INSERT INTO zones VALUES (?, ?, ?, ?, ?, ?)",
            (zid, nama, area, soil, crop, planted),
        )

    # riwayat irigasi demo 14 hari terakhir
    demo_log = [
        (1, 12, "irigasi", 20), (1, 8, "irigasi", 15),
        (2, 10, "irigasi", 25), (2, 4, "hujan_efektif", None),
        (3, 6, "irigasi", 10), (3, 3, "irigasi", 10),
    ]
    for zid, days_ago, action, dur in demo_log:
        ts = (today - timedelta(days=days_ago)).isoformat() + "T07:00:00"
        vol = dur * 20 if dur else None
        cur.execute(
            "INSERT INTO irrigation_log (zone_id, date_time, action, duration_min, "
            "volume_liters, source) VALUES (?, ?, ?, ?, ?, 'seed_demo')",
            (zid, ts, action, dur, vol),
        )

    conn.commit()
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("soils", "crops", "zones", "irrigation_log")}
    conn.close()
    print(f"Database siap: {DB_PATH}")
    print("Isi:", counts)


if __name__ == "__main__":
    seed()
