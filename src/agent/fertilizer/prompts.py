"""Prompts dan parser untuk Fertilizer Specialist Agent (dokumen 17 §4.4)."""
import re
from typing import Any

FERTILIZER_GATHER_PROMPT = """Ahli pemupukan: kumpulkan info komoditas & panduan dosis pupuk di zona {zone}.
Gunakan tools yang tersedia. Maksimal {max_iterations} call.
Setelah data cukup, akhiri dengan teks berjudul "DATA TERKUMPUL"."""

FERTILIZER_ANALYZE_PROMPT = """Pakar nutrisi tanaman: berikan rekomendasi dosis dan cara pemupukan berimbang.

Format WAJIB:
REKOMENDASI PUPUK: [jenis pupuk dan dosis rekomendasi]
ALASAN: [kebutuhan hara dan fase fisiologis tanaman]
DETAIL: [cara aplikasi (tugal/kocor/sebar), waktu, dan catatan penting]
REFERENSI: [judul panduan referensi, pisahkan titik-koma]"""


def build_fertilizer_gather_prompt(zone: int, max_iterations: int) -> str:
    return FERTILIZER_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_fertilizer_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk pemupukan."""
    rec: dict[str, Any] = {"tipe": "pemupukan", "zona": default_zone}

    m_rec = re.search(r"\*{0,2}REKOMENDASI PUPUK\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}ALASAN|\n\*{0,2}DETAIL|$)", text, re.I | re.S)
    rec["rekomendasi_pupuk"] = m_rec.group(1).strip() if m_rec else "Konsultasikan jenis pupuk sesuai ketersediaan"

    m_reason = re.search(r"\*{0,2}ALASAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}DETAIL|\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_detail = re.search(r"\*{0,2}DETAIL\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}REFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m_detail.group(1).strip() if m_detail else ""

    m_ref = re.search(r"\*{0,2}REFERENSI\*{0,2}\s*:\s*(.+)", text, re.I | re.S)
    if m_ref:
        refs = [r.strip() for r in m_ref.group(1).split(";") if r.strip()]
        rec["referensi"] = refs
    else:
        rec["referensi"] = []

    # Map ke format jawaban umum untuk antarmuka UI
    rec["jawaban"] = f"**Rekomendasi Pemupukan:** {rec['rekomendasi_pupuk']}\n\n{rec['alasan']}"
    return rec
