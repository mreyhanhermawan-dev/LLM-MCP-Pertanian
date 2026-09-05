# Panduan Reproducibility & Replikasi Eksperimen (Skripsi)

Dokumen ini menjelaskan langkah-langkah untuk mereplikasi seluruh lingkungan, data, dan model penelitian sistem **Multi-Agent Pertanian Cerdas** secara deterministik.

---

## 1. Konfigurasi Lingkungan & Parameter Deterministik

Sistem diatur agar menghasilkan inferensi yang konsisten dan dapat direplikasi:
- **Temperature**: `0.0` (ditetapkan di `.env` dan `src/config.py` sebagai `AGENT_TEMPERATURE=0`).
- **Context Window (`num_ctx`)**: `4096` untuk specialist agent dan `2048` untuk router fallback guna menjamin kecepatan inferensi CPU.
- **Python Environment**: Python 3.12 dengan dependensi tersemat di `requirements.txt`.

Inisialisasi environment:
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

---

## 2. Inisialisasi Database SQLite (`database.db`)

Basis data SQLite menyimpan parameter karakteristik tanah, komoditas lahan, konfigurasi zona, serta riwayat irigasi.

Untuk me-reset dan men-generate ulang database secara deterministik:
```bash
python scripts/seed_database.py
```
Hasil verifikasi tabel yang dibentuk:
- `soils`: 2 jenis tanah (Lempung Berliat & Lempung Berpasir).
- `crops`: 3 komoditas (Padi Sawah, Jagung Hibrida, Cabai Merah).
- `zones`: 3 zona lahan terkonfigurasi dengan sensor kelembaban.
- `irrigation_log`: Riwayat penyiraman awal untuk analisis FAO 56 Water Balance.

---

## 3. Ingest Dokumen Knowledge Base

Knowledge base digunakan oleh spesialis penyakit (`disease`) dan pemupukan (`fertilizer`):
```bash
python scripts/ingest_knowledge.py
```
Sumber dokumen terletak pada direktori `data/knowledge_base/` mencakup 8 dokumen panduan teknis Kementan dan Balitsereal.

---

## 4. Replikasi Model LLM (Ollama)

Penelitian ini menggunakan model lokal **Qwen2.5-3B-Instruct**:
- **Model Name**: `qwen2.5:3b`
- **Model Family**: Qwen 2.5
- **Parameter Size**: 3.09B
- **Quantization**: Q4_K_M (atau GGUF resmi)

Melihat informasi dan hash spesifik model yang aktif:
```bash
ollama show qwen2.5:3b --modelfile
```

Jika mendaftarkan GGUF manual dari HuggingFace (offline/air-gapped):
```bash
python scripts/register_model.py path/ke/qwen2.5-3b-instruct.Q4_K_M.gguf
```

Template Modelfile tersimpan di `scripts/Modelfile.template`:
```dockerfile
FROM <path_to_gguf>
PARAMETER temperature 0
PARAMETER num_ctx 4096
```

---

## 5. Verifikasi Otomatis Pengujian

Untuk memastikan seluruh komponen berjalan sesuai spesifikasi tanpa dependensi internet:
```bash
Seluruh 119 unit dan integration test harus berstatus **PASSED** (100%).

---

## 6. Replikasi Evaluasi Komparatif (Bab 4)

Jalankan evaluasi komparatif untuk mereplikasi metrik akademik (Akurasi, Wilson CI 95%, McNemar Test, Routing Accuracy):

```bash
# Evaluasi baseline (Rule-Simple vs Rule-Multi)
python -m src.evaluation.evaluator

# Evaluasi penuh dengan LLM Multi-Agent
python -m src.evaluation.evaluator --agent
```
File hasil tersimpan di `src/evaluation/results/eval_results.json` dan `eval_results.csv`.
