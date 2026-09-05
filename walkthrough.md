# 🌾 Menjalankan Project AI Agent Pertanian Cerdas

Berikut adalah langkah-langkah yang telah berhasil dilakukan untuk menjalankan proyek ini:

1. **Pemeriksaan Environment & Model**:
   - Model Ollama **`qwen2.5:3b`** terdeteksi aktif dan berjalan di sistem lokal Anda.
   - Python virtual environment (`.venv`) valid dan menggunakan Python **3.12.10**.

2. **Konfigurasi Environment**:
   - Menyalin file konfigurasi default dari [.env.example](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/.env.example) ke `.env`.

3. **Inisialisasi Database & Knowledge Base**:
   - Menjalankan script [seed_database.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/scripts/seed_database.py) untuk menyiapkan database SQLite di `data/database.db` dengan data simulasi awal (soils, crops, zones, dan riwayat irigasi).
   - Menjalankan [ingest_knowledge.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/scripts/ingest_knowledge.py) untuk memproses file teks panduan pertanian ke database FTS5 sebagai basis pengetahuan agen.

4. **Menjalankan Server Backend FastAPI**:
   - Server backend uvicorn dijalankan pada port **8000** menggunakan perintah:
     ```powershell
     .venv\Scripts\python -m uvicorn src.api.main:app --port 8000
     ```
   - Server berjalan dengan sukses di [http://127.0.0.1:8000](http://127.0.0.1:8000).

---

## 🖥️ Tampilan Dashboard

Dashboard web telah berhasil diakses dan diuji. Model AI Agen `qwen2.5:3b` terhubung dengan status **terhubung**, dan ketiga zona pertanian utama (Padi, Jagung, Sawi) telah termuat secara dinamis beserta estimasi kelembapan tanahnya masing-masing:

![Dashboard AI Agent Pertanian](C:\Users\M. Ilham Firdaus\.gemini\antigravity-ide\brain\9ca53c9c-4af0-44c0-a05b-67c86686badc\dashboard_main_1787908653033.png)
