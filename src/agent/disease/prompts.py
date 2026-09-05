"""Prompts dan parser untuk Disease Specialist Agent (dokumen 17 §4.3)."""
import re
from typing import Any

DISEASE_GATHER_PROMPT = """Ahli proteksi tanaman: kumpulkan info tanaman & penyakit dari knowledge base di zona {zone}.
Gunakan tools yang tersedia. Maksimal {max_iterations} call.
Setelah data cukup, akhiri dengan teks berjudul "DATA TERKUMPUL"."""

DISEASE_ANALYZE_PROMPT = """Pakar perlindungan tanaman: tentukan diagnosis dan pengendalian berdasarkan data gejala & referensi.

Format WAJIB:
DIAGNOSIS: [nama penyakit/hama teridentifikasi]
ALASAN: [penjelasan gejala dan faktor penyebab]
PENGENDALIAN: [langkah praktis: kultur teknis, organik/hayati, kimiawi jika perlu]
REFERENSI: [judul panduan referensi, pisahkan titik-koma]"""


def build_disease_gather_prompt(zone: int, max_iterations: int) -> str:
    return DISEASE_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_disease_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk penyakit tanaman."""
    rec: dict[str, Any] = {"tipe": "penyakit", "zona": default_zone}

    m_diag = re.search(r"\*{0,2}DIAGNOSIS\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}ALASAN|\n\*{0,2}PENGENDALIAN|$)", text, re.I | re.S)
    rec["diagnosis"] = m_diag.group(1).strip() if m_diag else "Diagnosis memerlukan observasi lapangan"

    m_reason = re.search(r"\*{0,2}ALASAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}PENGENDALIAN|\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_ctrl = re.search(r"\*{0,2}PENGENDALIAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_ctrl.group(1).strip() if m_ctrl else ""

    m_ref = re.search(r"\*{0,2}REFERENSI\*{0,2}\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    # Map ke format jawaban umum untuk antarmuka UI
    rec["jawaban"] = f"**Diagnosis:** {rec['diagnosis']}\n\n{rec['alasan']}"
    return rec
