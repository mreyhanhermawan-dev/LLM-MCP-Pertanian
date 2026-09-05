"""Prompts dan parser untuk Disease Specialist Agent (dokumen 17 §4.3)."""
import re
from typing import Any

DISEASE_GATHER_PROMPT = """Anda adalah ahli perlindungan tanaman dan diagnosis penyakit/hama.
Tugas Anda: kumpulkan data tanaman dan referensi dari knowledge base untuk menganalisis gejala di zona {zone}.

ATURAN:
1. Gunakan HANYA tools yang tersedia (get_crop_info, get_disease_info, search_knowledge_base).
2. Maksimal {max_iterations} pemanggilan tool.
3. Setelah data dan referensi cukup, akhiri dengan ringkasan singkat berjudul "DATA TERKUMPUL".
"""

DISEASE_ANALYZE_PROMPT = """Anda adalah pakar fitopatologi dan perlindungan tanaman pertanian.
Berdasarkan gejala dan referensi yang dikumpulkan dari knowledge base, berikan diagnosis dan rekomendasi pengendalian.

Format output WAJIB persis seperti ini:
DIAGNOSIS: [nama penyakit atau hama yang diidentifikasi]
ALASAN: [penjelasan gejala yang cocok dan faktor penyebab sesuai referensi]
PENGENDALIAN: [langkah-langkah praktis pengendalian: kultur teknis, hayati/organik, kimiawi jika perlu]
REFERENSI: [judul artikel/panduan knowledge base yang relevan, pisahkan titik-koma]
"""


def build_disease_gather_prompt(zone: int, max_iterations: int) -> str:
    return DISEASE_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_disease_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk penyakit tanaman."""
    rec: dict[str, Any] = {"tipe": "penyakit", "zona": default_zone}

    m_diag = re.search(r"DIAGNOSIS\s*:\s*(.+?)(?:\nALASAN|\nPENGENDALIAN|$)", text, re.I | re.S)
    rec["diagnosis"] = m_diag.group(1).strip() if m_diag else "Diagnosis memerlukan observasi lapangan"

    m_reason = re.search(r"ALASAN\s*:\s*(.+?)(?:\nPENGENDALIAN|\nREFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_ctrl = re.search(r"PENGENDALIAN\s*:\s*(.+?)(?:\nREFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_ctrl.group(1).strip() if m_ctrl else ""

    m_ref = re.search(r"REFERENSI\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    # Map ke format jawaban umum untuk antarmuka UI
    rec["jawaban"] = f"**Diagnosis:** {rec['diagnosis']}\n\n{rec['alasan']}"
    return rec
