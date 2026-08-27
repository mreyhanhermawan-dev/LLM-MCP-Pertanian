"""Injeksi kondisi deterministik per skenario ke lapisan data.

Prinsip (dokumen 16 §8): tools TIDAK diubah perilaku normalnya — evaluator
me-reset DB per skenario lalu menulis `scenario_overrides` + event irigasi
buatan, sehingga agent membaca dunia yang sama dengan baseline.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.mcp_server import database as db  # noqa: E402
from src.evaluation.scenarios import GEN_KRITIS  # noqa: E402


def apply_scenario(sc) -> None:
    """Tulis override untuk satu skenario (DB sudah di-seed ulang sebelumnya)."""
    z = sc.zona
    db.set_override("soil_moisture", f"zone_{z}", str(sc.env["moisture_pct"]))
    db.set_override("rain_probability", "global",
                    str(sc.env["rain_probability"]))
    if "phase" in sc.env:
        db.set_override("crop_phase", f"zone_{z}", sc.env["phase"])
    for k in ("temp_c", "humidity_pct"):
        db.set_override("weather", k, str(sc.env[k]))
    hs = float(sc.env["hours_since_irrigation"])
    if hs < 48:
        ts = (datetime.now() - timedelta(hours=hs)).isoformat(timespec="seconds")
        dur = 20
        db.log_irrigation(z, "irigasi", dur, dur * 20,
                          source="eval_inject", date_time=ts)


def gen_kritis_for(zona: int) -> bool:
    return GEN_KRITIS[db.get_zone(zona)["crop"]]


def reset_environment():
    """Seed ulang DB + ingest KB agar tiap skenario mulai dari kondisi bersih."""
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    py = sys.executable
    import subprocess
    subprocess.run([py, str(scripts / "seed_database.py")], check=True,
                   capture_output=True)
    subprocess.run([py, str(scripts / "ingest_knowledge.py")], check=True,
                   capture_output=True)
