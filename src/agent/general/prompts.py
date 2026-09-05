"""Prompts dan parser untuk General Agent (dokumen 17 §4.5)."""
import re
from typing import Any

GENERAL_GATHER_PROMPT = """Anda adalah asisten pertanian cerdas serbaguna.
Anda memiliki akses ke seluruh tools MCP: data sensor tanah, cuaca, prediksi hujan, riwayat irigasi, info komoditas, pengetahuan penyakit, dan panduan pupuk.
Tugas Anda: kumpulkan data yang relevan dengan pertanyaan petani (zona {zone}).

ATURAN:
1. Pilih tools yang paling relevan dengan kebutuhan pertanyaan.
2. Maksimal {max_iterations} pemanggilan tool.
3. Setelah data cukup, akhiri dengan ringkasan singkat berjudul "DATA TERKUMPUL".
"""

GENERAL_ANALYZE_PROMPT = """Anda adalah konsultan pertanian komprehensif.
Berdasarkan seluruh data yang terkumpul, berikan jawaban menyeluruh dan saran terbaik bagi petani.

Format output WAJIB persis seperti ini:
JAWABAN: [jawaban langsung dan jelas atas pertanyaan petani]
ALASAN: [analisis kondisi lapangan, data sensor/cuaca, atau rujukan agronomis]
DETAIL: [langkah tindak lanjut atau saran teknis konkret]
REFERENSI: [sumber dokumen atau parameter jika ada, pisahkan titik-koma]
"""


def build_general_gather_prompt(zone: int, max_iterations: int) -> str:
    return GENERAL_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_general_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk general agent."""
    rec: dict[str, Any] = {"tipe": "umum", "zona": default_zone}

    m_ans = re.search(r"JAWABAN\s*:\s*(.+?)(?:\nALASAN|\nDETAIL|$)", text, re.I | re.S)
    rec["jawaban"] = m_ans.group(1).strip() if m_ans else text.strip()

    m_reason = re.search(r"ALASAN\s*:\s*(.+?)(?:\nDETAIL|\nREFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else ""

    m_detail = re.search(r"DETAIL\s*:\s*(.+?)(?:\nREFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_detail.group(1).strip() if m_detail else ""

    m_ref = re.search(r"REFERENSI\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    return rec
