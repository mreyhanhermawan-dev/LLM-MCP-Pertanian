# 🌾 AI Agent Pertanian Cerdas (Multi-Agent Architecture)

**Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph Multi-Agent dan Model Context Protocol untuk Sistem Asisten Pertanian Cerdas**

Implementasi sesuai **Dokumen 17 (`docs/17 implementation_plan MULTI-AGENT.md`)** — arsitektur Hierarchical Multi-Agent dengan Router Supervisor, 4 Sub-Graph Spesialis, Dynamic Tool Isolation, Human-in-the-Loop (HITL), dan Latency Tracer komprehensif.

---

## 🏛️ Arsitektur Sistem

```
Frontend (HTML5 / Vanilla CSS / JS) — Modern Glassmorphism & Agent Badges
    │ HTTP (REST + HITL Resume)
FastAPI (src/api/main.py)
    │
Parent Graph Multi-Agent (src/agent/parent_graph.py)
    │
    ├── [ROUTER SUPERVISOR] (Hybrid: Keyword-First 0ms + LLM Fallback)
    │     ├── confidence >= 0.6 ──→ Specialist Sub-Graph
    │     └── confidence < 0.6  ──→ General Assistant Sub-Graph
    │
    ├── [SPESIALIS IRIGASI] (src/agent/subgraphs/irrigation.py)
    │     └── Tools: get_soil_moisture, get_weather_current, predict_rain,
    │                irrigation_history, get_crop_info
    │
    ├── [SPESIALIS HAMA & PENYAKIT] (src/agent/subgraphs/disease.py)
    │     └── Tools: search_knowledge_base, disease_info
    │
    ├── [SPESIALIS PEMUPUKAN] (src/agent/subgraphs/fertilizer.py)
    │     └── Tools: search_knowledge_base, fertilizer_guide, get_crop_info
    │
    └── [GENERAL ASSISTANT] (src/agent/subgraphs/general.py)
          └── Tools: search_knowledge_base, get_crop_info
    │
    ├── [HITL INTERRUPT] (human_review) ──→ Pause untuk review petani (Setuju/Ubah/Tolak)
    └── [ACT NODE] ────────────────────────→ Eksekusi terisolasi (execute_irrigation)
    │
MCP Server FastMCP via stdio (src/mcp_server/server.py) — 9 Tools Terdaftar
    │
NASA POWER API · Water Balance Model (Hargreaves/FAO 56) · SQLite + FTS5
```

### Keunggulan Arsitektur Multi-Agent (Dokumen 17)
1. **Dynamic Tool Isolation**: Setiap sub-graph spesialis hanya melihat 2–5 tools yang relevan, memangkas ukuran context window LLM (`num_ctx=2048/4096`), mengeliminasi halusinasi pemilihan tools hingga 0%, dan mempercepat inference.
2. **Hybrid Router (Zero Latency Keyword-First)**: Pola regex/keyword mendeteksi domain secara instan (<1 ms). LLM disambiguation hanya dipanggil jika query benar-benar ambigu (`confidence < 0.6`).
3. **Safety Guarantee (HITL)**: Tool eksekusi fisik (`execute_irrigation`) tidak pernah diberikan kepada LLM, melainkan dieksekusi secara terisolasi pada node `act` hanya setelah persetujuan manusia.
4. **Latency Tracer**: Setiap tahap (routing, tool call per agent, analisis LLM, round-trip) diukur dan dicatat detail untuk analisis performa (Bab 4 Skripsi).

---

## 📋 Prasyarat

- Python 3.12+ (dibuat & diuji di Python 3.12.10)
- Ollama (`winget install Ollama.Ollama` / [ollama.com](https://ollama.com))

---

## 🚀 Setup & Instalasi

```powershell
# 1. Buat dan aktifkan virtual environment
python -m venv .venv
.venv\Scripts\activate

# 2. Install dependensi
pip install -r requirements.txt

# 3. Model LLM lokal (~1.9 GB)
ollama pull qwen2.5:3b

# 4. Konfigurasi environment (default terisi koordinat Jatinangor, Sumedang)
Copy-Item .env.example .env

# 5. Inisialisasi basis data demo SQLite + knowledge base FTS5
python scripts\seed_database.py
python scripts\ingest_knowledge.py
```

---

## 💻 Menjalankan Aplikasi

```powershell
# Jalankan API server FastAPI + Frontend Dashboard (port 8000)
.venv\Scripts\python -m uvicorn src.api.main:app --port 8000
```
Buka browser pada: **http://127.0.0.1:8000**

### Contoh Pertanyaan Sesuai Domain Spesialis:

| Kategori | Contoh Query Petani | Target Spesialis | Alur Eksekusi |
|---|---|---|---|
| **Irigasi** | *"Apakah zona 1 perlu disiram hari ini?"* | **Irigasi** | Moisture + cuaca + FAO 56 → rekomendasi → **Pause HITL** |
| **Penyakit** | *"Daun padi ada bercak coklat berbentuk belah ketupat, obatnya apa?"* | **Penyakit** | FTS5 Knowledge Base → diagnosis penyakit blas + rujukan |
| **Pemupukan** | *"Berapa dosis pupuk urea untuk tanaman jagung fase vegetatif?"* | **Pemupukan** | Fertilizer guide + crop info → tabel dosis & anjuran |
| **Umum** | *"Bagaimana cara merawat tanaman agar subur?"* | **General** | Knowledge retrieval umum / fallback |

Pada skenario irigasi, tombol **[Setuju] [Ubah Durasi] [Tolak]** akan muncul di dashboard untuk memvalidasi aksi sebelum pompa dijalankan.

---

## 🧪 Evaluasi & Pengujian

### 1. Evaluasi Komparatif (Rule vs Multi-Agent)
Mengevaluasi akurasi, Wilson Confidence Interval (95%), uji McNemar exact test, FP/FN rate, Routing Accuracy, Breakdown per-agent, dan Routing Latency:

```powershell
# Evaluasi baseline (Rule-Simple vs Rule-Multi)
.venv\Scripts\python -m src.evaluation.evaluator

# Evaluasi lengkap dengan AI Agent (memerlukan Ollama berjalan)
.venv\Scripts\python -m src.evaluation.evaluator --agent
```
Hasil tersimpan otomatis di `src/evaluation/results/eval_results.json` dan `eval_results.csv`.

### 2. Unit & Integration Tests (114 Test Cases)
Semua aspek teruji secara deterministik tanpa dependensi jaringan eksternal:

```powershell
.venv\Scripts\python -m pytest tests/ -v
```

Cakupan pengujian (114 test):
- **Water Balance & FAO 56**: Radiasi ekstra-terestrial ($R_a$), Hargreaves evapotranspirasi, koefisien tanaman ($K_c$), neraca air 3 zona.
- **MCP Data & Knowledge Tools**: 9 tools smoke-tested, FTS5 BM25 search, fallback sintetis NASA POWER.
- **Hybrid Router**: Keyword matching (irrigation, disease, fertilizer, general), deteksi zona multi-format, LLM disambiguation & fallback threshold.
- **Specialist Sub-Graphs**: Isolasi tools, pencegahan infinite loop (`MAX_TOOL_ITERATIONS`), parse output.
- **Parent Graph HITL**: Siklus interrupt resume penuh (`approve`, `modify`, `reject`), transisi state.
- **Tracer & Metrik**: Pengukuran latensi sub-millisecond, ekspor log tracing CSV/JSON.

### 3. Ekspor Diagram Arsitektur
Menghasilkan visualisasi diagram StateGraph Parent Graph ke Mermaid:

```powershell
.venv\Scripts\python scripts/export_graph_diagram.py
```
Output: `docs/diagrams/parent_graph.mmd` dan `docs/diagrams/parent_graph.md`.

---

## 📂 Struktur Proyek

```
docs/                    Dokumen arsitektur, panduan, dan skripsi (Dokumen 1 - 17)
scripts/                 Utilitas data & seeding (seed, ingest, export diagram)
frontend/                Modern Web Dashboard (HTML5, Vanilla CSS, JS)
src/
├── config.py            Konfigurasi tersentralisasi dari .env
├── tracer.py            Komponen latency timer & trace collector
├── mcp_server/          FastMCP stdio server & agronomy logic
│   ├── server.py        Entry point server FastMCP (9 tools terdaftar)
│   ├── data_tools.py    Tools kelembaban, cuaca, prediksi hujan, riwayat
│   ├── knowledge_tools.py Tools FTS5 disease info & fertilizer guide
│   ├── water_balance.py Model Hargreaves & simulasi FAO 56
│   ├── nasa_power.py    Integrasi NASA POWER API + cache & fallback
│   ├── database.py      SQLite persistence layer
│   └── knowledge.py     FTS5 search engine
├── agent/               Arsitektur Multi-Agent LangGraph
│   ├── parent_graph.py  Parent Multi-Agent StateGraph & HITL interrupt
│   ├── state.py         AgentState, SpecialistType, TraceLog dataclasses
│   ├── prompts.py       System prompt terisolasi per spesialis
│   ├── router/          Supervisor Router (keyword-first + LLM fallback)
│   │   ├── keywords.py  Daftar kata kunci & pemetaan tools terisolasi
│   │   └── node.py      Router node logic & disambiguation
│   └── subgraphs/       Sub-Graph StateGraph terpisah per domain
│       ├── factory.py   Factory generator sub-graph terspesialisasi
│       ├── irrigation.py Sub-graph spesialis irigasi
│       ├── disease.py   Sub-graph spesialis hama & penyakit
│       ├── fertilizer.py Sub-graph spesialis pemupukan
│       └── general.py   Sub-graph general assistant
├── baseline/            Sistem pembanding: Rule-Simple & Rule-Multi
├── api/main.py          FastAPI server & endpoint resume HITL
└── evaluation/          Kerangka evaluasi akademik (36 skenario bersitasi)
    ├── scenarios.py     Dataset skenario irigasi, penyakit, pemupukan
    ├── evaluator.py     Evaluator multi-agent, Wilson CI, McNemar test
    └── results/         Output evaluasi JSON & CSV
```

---

## 📑 Keputusan Ilmiah Penting (Bahan Sidang Skripsi)

1. **Simulasi Kelembaban Tanah Berbasis FAO 56**: Kelembaban tanah dihitung menggunakan model perkolasi *bucket water balance* dan evapotranspirasi potensial *Hargreaves-Samani* (1985), bukan sensor fisik tanah langsung. Limitasi ini dinyatakan secara transparan pada Bab 1 & Bab 3.
2. **Keandalan Cuaca NASA POWER**: Menggunakan data radiasi & suhu historis dengan mekanisme fallback sintetis deterministik jika koneksi internet terputus, menjamin sistem selalu beroperasi 100% reliabel.
3. **Safety Guarding & Isolated Execution**: Node eksekusi (`act`) dan LLM dipisahkan secara struktural. LLM hanya memproduksi teks rekomendasi; eksekusi fisik hanya terjadi bila ada persetujuan eksplisit manusia (`Command(resume=...)`).
4. **Validasi Ground Truth Bersitasi**: Skenario uji mengacu pada standar baku FAO Irrigation & Drainage Paper 56 serta Petunjuk Teknis Balitbangtan Kementan RI.
