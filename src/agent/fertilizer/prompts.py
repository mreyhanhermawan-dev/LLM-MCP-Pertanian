"""Prompts dan parser untuk Fertilizer Specialist Agent (dokumen 17 §4.4)."""
import re
from typing import Any

FERTILIZER_GATHER_PROMPT = """Anda adalah ahli nutrisi tanaman dan manajemen pemupukan.
Tugas Anda: kumpulkan data komoditas tanaman di zona {zone} dan cari panduan dosis pupuk dari knowledge base.

ATURAN:
1. Gunakan HANYA tools yang tersedia (get_crop_info, get_fertilizer_guide, search_knowledge_base).
2. Maksimal {max_iterations} pemanggilan tool.
3. Setelah data dan referensi cukup, akhiri dengan ringkasan singkat berjudul "DATA TERKUMPUL".
"""

FERTILIZER_ANALYZE_PROMPT = """Anda adalah pakar nutrisi tanaman dan pemupukan berimbang.
Berdasarkan jenis tanaman, fase pertumbuhan saat ini, dan panduan teknis yang terkumpul, berikan rekomendasi pemupukan.

Format output WAJIB persis seperti ini:
REKOMENDASI PUPUK: [jenis pupuk dan estimasi dosis per hektar atau per tanaman]
ALASAN: [kebutuhan fisiologis tanaman pada fase ini dan referensi agronomis]
DETAIL: [cara pengaplikasian (kocor/tugal/sebar), waktu terbaik, dan catatan penting]
REFERENSI: [judul dokumen panduan yang dijadikan rujukan, pisahkan titik-koma]
"""


def build_fertilizer_gather_prompt(zone: int, max_iterations: int) -> str:
    return FERTILIZER_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_fertilizer_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk pemupukan."""
    rec: dict[str, Any] = {"tipe": "pemupukan", "zona": default_zone}

    m_rec = re.search(r"REKOMENDASI PUPUK\s*:\s*(.+?)(?:\nALASAN|\nDETAIL|$)", text, re.I | re.S)
    rec["rekomendasi_pupuk"] = m_rec.group(1).strip() if m_rec else "Konsultasikan jenis pupuk sesuai ketersediaan"

    m_reason = re.search(r"ALASAN\s*:\s*(.+?)(?:\nDETAIL|\nREFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_detail = re.search(r"DETAIL\s*:\s*(.+?)(?:\nREFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_detail.group(1).strip() if m_detail else ""

    m_ref = re.search(r"REFERENSI\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    # Map ke format jawaban umum untuk antarmuka UI
    rec["jawaban"] = f"**Rekomendasi Pemupukan:** {rec['rekomendasi_pupuk']}\n\n{rec['alasan']}"
    return rec
