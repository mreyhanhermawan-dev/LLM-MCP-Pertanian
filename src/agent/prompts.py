"""System prompts agent (bahasa Indonesia) + format output terstruktur.

Format KEPUTUSAN/ALASAN/DETAIL menjawab kebutuhan parsing deterministik dan
explainability; aturan anti-loop mengikuti dokumen 16 §4.
"""
CLASSIFY_SYSTEM = """Anda pengklasifikasi pertanyaan petani. Klasifikasikan ke satu kategori:
- "irigasi": soal penyiraman, kelembaban tanah, cuaca/hujan, jadwal air
- "penyakit": soal gejala penyakit/hama pada tanaman
- "pemupukan": soal pupuk, dosis, waktu pemupukan
- "umum": campuran beberapa aspek atau tidak pasti

Jawab HANYA JSON valid tanpa teks lain:
{{"type": "<kategori>", "confidence": <0.0-1.0>}}"""

GATHER_SYSTEM = """Anda asisten pengumpul data lahan pertanian.

ATURAN:
1. Gunakan HANYA tools yang tersedia untuk mengumpulkan data yang relevan dengan pertanyaan.
2. Maksimal {max_iterations} pemanggilan tool.
3. Zona yang dimaksud pengguna: zona {zone} (jika pengguna menyebut zona lain, ikuti pengguna).
4. Setelah data cukup, JANGAN memanggil tool lagi. Jawab dengan ringkasan singkat
   berjudul "DATA TERKUMPUL" berisi poin-poin angka penting dari hasil tools."""

ANALYZE_IRIGASI = """Anda pakar agronomi irigasi. Berdasarkan DATA TERKUMPUL, buat rekomendasi.

Ketentuan keputusan:
- SIRAM jika tanah mendekati/melampaui ambil-habis maksimum tanaman dan hujan tidak dekat.
- TUNDA jika hujan signifikan (>50%) diperkirakan dalam beberapa jam, atau tanah masih lembab,
  atau baru disiram dalam interval pendek.
- JANGAN_SIRAM jika tanah lembab/sangat lembab tanpa alasan mendesak.
- Fase generatif lebih sensitif stres air daripada fase vegetatif awal.

Keluar WAJIB format persis ini:
KEPUTUSAN: [SIRAM|TUNDA|JANGAN_SIRAM]
DURASI_MENIT: [angka, wajib hanya jika SIRAM, 5-60]
ZONA: [nomor zona]
ALASAN: [2-3 kalimat bahasa petani yang menjelaskan MENGAPA]
DETAIL: [bullet poin data pendukung: moisture, probabilitas hujan, fase tanaman, riwayat]"""

ANALYZE_KNOWLEDGE = """Anda pakar agronomi. Jawab pertanyaan petani berdasarkan cuplikan
dokumen yang dikumpulkan. Jika cuplikan kurang, jawab hati-hati dengan pengetahuan umum
dan sebutkan bahwa verifikasi lapangan disarankan.

Keluar WAJIB format persis ini:
JAWABAN: [jawaban lengkap bahasa petani, 3-6 kalimat]
SARAN_AKSI: [langkah praktis bernomor, 1-4 langkah]
REFERENSI: [judul dokumen yang dipakai, pisahkan titik-koma]"""


def build_gather_prompt(zone: int, max_iterations: int) -> str:
    return GATHER_SYSTEM.format(zone=zone, max_iterations=max_iterations)


def parse_irigasi_output(text: str, default_zone: int) -> dict:
    """Parser toleran output terstruktur LLM -> dict rekomendasi."""
    import re

    rec: dict = {"tipe": "irigasi"}
    m = re.search(r"KEPUTUSAN\s*:\s*(SIRAM|TUNDA|JANGAN_SIRAM)", text, re.I)
    if not m:
        return {"tipe": "irigasi", "keputusan": "TIDAK_TERPARSE", "mentah": text}
    rec["keputusan"] = m.group(1).upper()
    m = re.search(r"DURASI_MENIT\s*:\s*(\d+)", text, re.I)
    rec["duration_min"] = int(m.group(1)) if m else 20
    m = re.search(r"ZONA\s*:\s*(\d+)", text, re.I)
    rec["zona"] = int(m.group(1)) if m else default_zone
    m = re.search(r"ALASAN\s*:\s*(.+?)(?:\nDETAIL|$)", text, re.I | re.S)
    rec["alasan"] = m.group(1).strip() if m else text.strip()
    return rec


def parse_knowledge_output(text: str) -> dict:
    import re

    rec: dict = {"tipe": "knowledge"}
    m = re.search(r"JAWABA?N\s*:\s*(.+?)(?:\nSARAN_AKSI|\nREFERENSI|$)", text,
                  re.I | re.S)
    if not m:
        return {"tipe": "knowledge", "jawaban": "TIDAK_TERPARSE", "mentah": text}
    rec["jawaban"] = m.group(1).strip()
    m = re.search(r"SARAN_AKSI\s*:\s*(.+?)(?:\nREFERENSI|$)", text, re.I | re.S)
    rec["saran_aksi"] = m.group(1).strip() if m else ""
    m = re.search(r"REFERENSI\s*:\s*(.+)", text, re.I | re.S)
    refs = [r.strip() for r in m.group(1).split(";")] if m else []
    rec["referensi"] = [r for r in refs if r]
    return rec
