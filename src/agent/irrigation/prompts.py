"""Prompts dan parser untuk Irrigation Specialist Agent (dokumen 17 §4.2)."""
import re
from typing import Any

IRRIGATION_GATHER_PROMPT = """Ahli irigasi: kumpulkan data air tanah & cuaca di zona {zone}.
Gunakan tools yang tersedia. Maksimal {max_iterations} call.
Setelah data cukup, akhiri dengan teks berjudul "DATA TERKUMPUL"."""

IRRIGATION_ANALYZE_PROMPT = """Pakar irigasi pertanian (FAO 56 & Water Balance).
Berdasarkan data terkumpul, tentukan apakah tanaman perlu disiram:
- SIRAM jika tanah kering/kritis dan tidak ada hujan lebat.
- TUNDA jika peluang hujan tinggi (>50%) atau baru saja disiram.
- JANGAN_SIRAM jika kelembaban tanah optimal atau cukup.

Format WAJIB:
KEPUTUSAN: [SIRAM|TUNDA|JANGAN_SIRAM]
DURASI_MENIT: [angka, wajib jika SIRAM, misal 15-60]
ZONA: [nomor zona]
ALASAN: [2-3 kalimat penjelasan agronomis ringkas]
DETAIL: [poin ringkas: kelembaban, prediksi hujan, fase tanaman]"""


def build_irrigation_gather_prompt(zone: int, max_iterations: int) -> str:
    return IRRIGATION_GATHER_PROMPT.format(zone=zone, max_iterations=max_iterations)


def parse_irrigation_output(text: str, default_zone: int = 1) -> dict[str, Any]:
    """Parser output terstruktur untuk irigasi."""
    rec: dict[str, Any] = {"tipe": "irigasi"}
    m = re.search(r"\*{0,2}KEPUTUSAN\*{0,2}\s*:\s*\[?(SIRAM|TUNDA|JANGAN_SIRAM|JANGAN SIRAM)\]?", text, re.I)
    if not m:
        m_fallback = re.search(r"\b(SIRAM|TUNDA|JANGAN_SIRAM)\b", text, re.I)
        if m_fallback:
            decision_raw = m_fallback.group(1).upper()
        else:
            return {"tipe": "irigasi", "keputusan": "TIDAK_TERPARSE", "mentah": text, "zona": default_zone}
    else:
        decision_raw = m.group(1).upper().replace(" ", "_")
    rec["keputusan"] = decision_raw

    m_dur = re.search(r"\*{0,2}DURASI_MENIT\*{0,2}\s*:\s*\[?(\d+)\]?", text, re.I)
    rec["duration_min"] = int(m_dur.group(1)) if m_dur else (20 if decision_raw == "SIRAM" else None)

    m_zone = re.search(r"\*{0,2}ZONA\*{0,2}\s*:\s*\[?(\d+)\]?", text, re.I)
    rec["zona"] = int(m_zone.group(1)) if m_zone else default_zone

    m_reason = re.search(r"\*{0,2}ALASAN\*{0,2}\s*:\s*(.+?)(?:\n\*{0,2}DETAIL|\n\*{0,2}ZONA|$)", text, re.I | re.S)
    rec["alasan"] = m_reason.group(1).strip() if m_reason else text.strip()

    m_detail = re.search(r"\*{0,2}DETAIL\*{0,2}\s*:\s*(.+)", text, re.I | re.S)
    rec["detail"] = m_detail.group(1).strip() if m_detail else ""

    return rec
