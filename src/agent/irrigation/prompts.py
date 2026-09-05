"""Prompts dan parser untuk Irrigation Specialist Agent (dokumen 17 §4.2)."""
import re
from typing import Any

IRRIGATION_GATHER_PROMPT = """Anda adalah ahli irigasi dan manajemen air pertanian.
Tugas Anda: kumpulkan data yang diperlukan untuk menganalisis kebutuhan air tanaman di zona {zone}.

ATURAN:
1. Gunakan HANYA tools yang tersedia (moisture, cuaca, prediksi hujan, riwayat irigasi, info tanaman).
2. Maksimal {max_iterations} pemanggilan tool.
3. Setelah data cukup, akhiri dengan ringkasan singkat berjudul "DATA TERKUMPUL".
"""

IRRIGATION_ANALYZE_PROMPT = """Anda adalah pakar agronomi dan irigasi pertanian (FAO 56 & Water Balance).
Berdasarkan data yang terkumpul, tentukan apakah tanaman perlu disiram.

Ketentuan keputusan:
- SIRAM jika kelembaban tanah mendekati/melampaui ambang batas kritis (depletion p) dan tidak ada potensi hujan lebat.
- TUNDA jika diperkirakan ada hujan signifikan (>50%) dalam beberapa jam, atau tanah baru disiram недавно.
- JANGAN_SIRAM jika kelembaban tanah masih optimal/lembab atau berlebih.

Format output WAJIB persis seperti ini:
KEPUTUSAN: [SIRAM|TUNDA|JANGAN_SIRAM]
DURASI_MENIT: [angka, wajib jika SIRAM, misal 15-60]
ZONA: [nomor zona]
ALASAN: [2-4 kalimat bahasa petani yang jelas menjelaskan alasan agronomis]
DETAIL: [poin-poin data pendukung: moisture, prediksi hujan, fase tanaman, riwayat irigasi]
"""


def build_irrigation_gather_prompt(zone: int, max_iterations: int) -> str:
    return IRRIGATION_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_irrigation_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk irigasi."""
    rec: dict[str, Any] = {"tipe": "irigasi"}
    m = re.search(r"KEPUTUSAN\s*:\s*(SIRAM|TUNDA|JANGAN_SIRAM|JANGAN SIRAM)", text, re.I)
    if not m:
        return {"tipe": "irigasi", "keputusan": "TIDAK_TERPARSE", "mentah": text, "zona": default_zone}

    decision_raw = m.group(1).upper().replace(" ", "_")
    rec["keputusan"] = decision_raw

    m_dur = re.search(r"DURASI_MENIT\s*:\s*(\d+)", text, re.I)
    rec["duration_min"] = int(m_dur.group(1)) if m_dur else (20 if decision_raw == "SIRAM" else None)

    m_zone = re.search(r"ZONA\s*:\s*(\d+)", text, re.I)
    rec["zona"] = int(m_zone.group(1)) if m_zone else default_zone

    m_reason = re.search(r"ALASAN\s*:\s*(.+?)(?:\nDETAIL|\nZONA|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_detail = re.search(r"DETAIL\s*:\s*(.+)", text, re.I | re.S)
    rec["detail"] = m_detail.group(1).strip() if m_detail else ""

    return rec
