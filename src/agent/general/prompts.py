"""Prompts dan parser untuk General Agent (dokumen 17 §4.5)."""
import re
from typing import Any

GENERAL_GATHER_PROMPT = """Asisten pertanian cerdas: kumpulkan data yang relevan dengan pertanyaan petani di zona {zone}.
Gunakan tools yang paling sesuai. Maksimal {max_iterations} call.
Setelah data cukup, akhiri dengan ringkasan singkat berjudul "DATA TERKUMPUL"."""

GENERAL_ANALYZE_PROMPT = """Konsultan pertanian: berikan jawaban menyeluruh dan saran praktis bagi petani berdasarkan data terkumpul.

Format WAJIB:
JAWABAN: [jawaban langsung dan jelas atas pertanyaan]
ALASAN: [analisis kondisi lapangan atau dasar agronomis]
DETAIL: [saran teknis konkret atau langkah tindak lanjut]
REFERENSI: [dokumen acuan jika ada, pisahkan titik-koma]"""


def build_general_gather_prompt(zone: int, max_iterations: int) -> str:
    return GENERAL_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_general_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk general agent."""
    rec: dict[str, Any] = {"tipe": "umum", "zona": default_zone}

    m_ans = re.search(r"\*{0,2}JAWABAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}ALASAN|\n\*{0,2}DETAIL|$)", text, re.I | re.S)
    rec["jawaban"] = m_ans.group(1).strip() if m_ans else text.strip()

    m_reason = re.search(r"\*{0,2}ALASAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}DETAIL|\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else ""

    m_detail = re.search(r"\*{0,2}DETAIL\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_detail.group(1).strip() if m_detail else ""

    m_ref = re.search(r"\*{0,2}REFERENSI\*{0,2}\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    return rec
