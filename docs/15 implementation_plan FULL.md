# Implementation Plan: AI Agent Pertanian Cerdas
## LangGraph + MCP + Human-in-the-Loop + Knowledge Retrieval

> Dokumen ini merangkum seluruh keputusan dari 14 dokumen diskusi sebelumnya menjadi satu rencana implementasi yang actionable.

---

## 1. Judul Skripsi (Revisi Final)

> **"Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph dan Model Context Protocol untuk Sistem Asisten Pertanian Cerdas"**

### Perubahan dari Judul Sebelumnya

| Aspek | Judul Lama | Judul Baru | Alasan |
|---|---|---|---|
| Scope | "Irigasi" | **"Pertanian"** | Output bukan hanya siram/tidak, tapi juga info penyakit & pemupukan |
| Framework | Tidak disebut | **"LangGraph"** | Digunakan untuk orchestration + HITL |
| Framing | "Rekomendasi Irigasi" | **"Asisten Pertanian"** | Lebih mencakup seluruh fitur |

---

## 2. Hipotesis

> *"AI Agent berbasis LLM yang diorkestrasikan dengan LangGraph dan mengakses tools melalui Model Context Protocol mampu memberikan asistensi pertanian (rekomendasi irigasi, identifikasi penyakit, panduan pemupukan) yang lebih akurat dan explainable dibandingkan sistem rule-based, terutama pada skenario dengan faktor keputusan yang kompleks."*

---

## 3. Arsitektur Sistem

```
┌──────────────────────────────────────────────────────────────────┐
│                    LAPISAN 5: FRONTEND                            │
│   Web Dashboard (HTML + CSS + JS)                                │
│   • Input skenario / pertanyaan petani                           │
│   • Tampilan rekomendasi + penjelasan                            │
│   • Tombol [Setuju] / [Tolak] (Human-in-the-Loop)               │
│   • Visualisasi data sensor & riwayat                            │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP/WebSocket
┌──────────────────────────────┼───────────────────────────────────┐
│                    LAPISAN 4: ORCHESTRATION                       │
│                                                                  │
│   LangGraph (Custom StateGraph)                                  │
│   ┌────────────┐  ┌───────────┐  ┌─────────────┐  ┌──────────┐  │
│   │ Gather     │→ │ LLM       │→ │ Human       │→ │ Execute  │  │
│   │ Data       │  │ Analyze   │  │ Review      │  │ / Report │  │
│   │ (MCP tools)│  │ (Ollama)  │  │ (HITL PAUSE)│  │          │  │
│   └────────────┘  └───────────┘  └─────────────┘  └──────────┘  │
│                                                                  │
│   State: messages, sensor_data, recommendation, human_decision   │
└──────────────────────────────┬───────────────────────────────────┘
                               │
┌──────────────────────────────┼───────────────────────────────────┐
│                    LAPISAN 3: FRAMEWORK                           │
│   LangChain Core + langchain-mcp-adapters                        │
│   • ChatOllama (koneksi ke LLM lokal)                            │
│   • MCP Client (bridge ke MCP Server)                            │
└──────────────────────────────┬───────────────────────────────────┘
                               │ MCP Protocol (JSON-RPC 2.0)
┌──────────────────────────────┼───────────────────────────────────┐
│                    LAPISAN 2: MCP SERVER                          │
│                                                                  │
│   📊 DATA TOOLS (real-time):                                     │
│   ├── get_soil_moisture(zone)          → Water Balance Model     │
│   ├── get_weather(location)            → NASA POWER API          │
│   ├── predict_rain(hours_ahead)        → Historis NASA POWER     │
│   ├── get_irrigation_history(zone, days) → SQLite                │
│   ├── get_crop_info(zone)              → SQLite                  │
│   └── execute_irrigation(zone, duration) → Simulasi              │
│                                                                  │
│   📚 KNOWLEDGE TOOLS (dokumen):                                  │
│   ├── search_knowledge_base(query)     → SQLite FTS / ChromaDB  │
│   ├── get_disease_info(crop, symptoms) → Knowledge Base          │
│   └── get_fertilizer_guide(crop, phase)→ Knowledge Base          │
│                                                                  │
│   Implementasi: Python `mcp` SDK (FastMCP)                       │
└──────────────────────────────┬───────────────────────────────────┘
                               │
┌──────────────────────────────┼───────────────────────────────────┐
│                    LAPISAN 1: DATA SOURCES                        │
│                                                                  │
│   ├── NASA POWER API (data cuaca historis Indonesia)              │
│   ├── Water Balance Model (estimasi soil moisture via Hargreaves)│
│   ├── SQLite Database (history, crop info, irrigation log)       │
│   └── Knowledge Base (5-10 dokumen Kementan/FAO tentang          │
│       penyakit tanaman, pemupukan, pengelolaan air)              │
└──────────────────────────────────────────────────────────────────┘
```

---

## 4. Alur Kerja Agent (Custom StateGraph)

```
                        ┌──────────────┐
                        │    START     │
                        └──────┬───────┘
                               │
                               ▼
                     ┌───────────────────┐
                     │  Classify Query   │  ← Tentukan jenis pertanyaan
                     │  (LLM reasoning)  │
                     └──────┬────────────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
         Irigasi      Penyakit      Pemupukan/Lain
              │             │             │
              ▼             ▼             ▼
     ┌──────────────┐ ┌──────────┐ ┌──────────────┐
     │ Gather       │ │ Search   │ │ Search       │
     │ Sensor Data  │ │ Disease  │ │ Knowledge    │
     │ (3 MCP tools)│ │ Knowledge│ │ Base         │
     └──────┬───────┘ └────┬─────┘ └──────┬───────┘
            │              │              │
            └──────────────┼──────────────┘
                           │
                           ▼
                  ┌──────────────────┐
                  │   LLM Analyze    │  ← Reasoning + rekomendasi
                  │   (Ollama)       │
                  └──────┬───────────┘
                         │
                         ▼
                  ┌──────────────────┐
                  │  HUMAN REVIEW    │  ← ⏸️ PAUSE
                  │                  │
                  │  Petani melihat: │
                  │  • Data          │
                  │  • Rekomendasi   │
                  │  • Penjelasan    │
                  │                  │
                  │ [Setuju] [Tolak] │
                  └──────┬───────────┘
                         │
                   ┌─────┴─────┐
                   │           │
                Setuju       Tolak
                   │           │
                   ▼           ▼
            ┌──────────┐ ┌──────────┐
            │ Execute  │ │  Log &   │
            │ Action   │ │  Skip    │
            └──────┬───┘ └────┬─────┘
                   │          │
                   └────┬─────┘
                        ▼
                  ┌──────────┐
                  │   END    │
                  └──────────┘
```

> [!IMPORTANT]
> **Perbedaan dari ReAct loop sederhana:** Graph ini memiliki:
> 1. **Conditional branching** di awal (classify query)
> 2. **Human-in-the-loop pause** sebelum eksekusi
> 3. **Custom state** yang dibagikan antar semua node
> 
> Ini yang menjustifikasi penggunaan LangGraph.

---

## 5. Teknologi yang Digunakan

| Komponen | Teknologi | Versi | Alasan |
|---|---|---|---|
| Bahasa | Python | 3.11+ | Ekosistem AI terlengkap |
| LLM Runtime | Ollama (lokal) | Latest | Gratis, no API key, privasi data |
| Model LLM | Qwen2.5-7B atau Mistral-7B | — | Open-source, tool-calling support |
| Orchestration | **LangGraph** | Latest | Custom StateGraph + HITL support |
| Framework | **LangChain Core** | Latest | BaseTool, ChatModel adapters |
| MCP Bridge | **langchain-mcp-adapters** | Latest | Konversi MCP tools ↔ LangChain tools |
| MCP Server | **`mcp` Python SDK (FastMCP)** | Latest | SDK resmi spesifikasi MCP |
| Database | SQLite | Built-in | Ringan, no setup |
| Knowledge Store | SQLite FTS5 atau ChromaDB | — | Full-text search / vector search |
| Data Cuaca | NASA POWER API | — | Gratis, data Indonesia, bisa disitasi |
| Dashboard | HTML + CSS + JavaScript | — | Tanpa build step |
| Backend API | FastAPI | Latest | Menghubungkan frontend ↔ agent |

### Dependencies (requirements.txt)

```
langchain-core
langchain-ollama
langgraph
langchain-mcp-adapters
mcp
fastapi
uvicorn
httpx
sqlite3  # built-in
```

---

## 6. Sumber Data

### 6.1 Data Cuaca — NASA POWER API
- **URL:** https://power.larc.nasa.gov/
- **Cakupan:** Data harian per koordinat GPS Indonesia
- **Parameter:** Suhu, kelembaban relatif, curah hujan, radiasi matahari, kecepatan angin
- **Rencana:** Ambil data 1 tahun untuk 1 lokasi di Indonesia (misal: Jatinangor/Malang)

### 6.2 Soil Moisture — Water Balance Model
- Estimasi menggunakan: `SM(t) = SM(t-1) + Curah_Hujan(t) - ET(t) - Drainase(t)`
- Evapotranspirasi dihitung dengan **metode Hargreaves** (standar FAO)
- Input dari data NASA POWER (curah hujan + suhu)

### 6.3 Knowledge Base — Dokumen Pertanian
- **Sumber:** Pedoman Kementan, dokumen FAO, buku panduan pertanian
- **Jumlah:** 5-10 dokumen (cukup untuk demo)
- **Format:** PDF → di-parse jadi teks → disimpan di SQLite FTS5 atau ChromaDB
- **Topik:**
  - Penyakit tanaman padi/jagung/sayuran umum
  - Cara penanggulangan hama
  - Panduan pemupukan per fase pertumbuhan
  - Pengelolaan air irigasi

---

## 7. MCP Tools (9 Tools Total)

### 📊 Data Tools (6 tools — fokus utama)

| # | Tool | Parameter | Return | Data Source |
|---|---|---|---|---|
| 1 | `get_soil_moisture` | `zone: int` | `{moisture: float, unit: "%"}` | Water Balance Model |
| 2 | `get_weather` | `location: str` | `{temp, humidity, wind, rain}` | NASA POWER API |
| 3 | `predict_rain` | `hours_ahead: int` | `{probability: float}` | Historis NASA POWER |
| 4 | `get_irrigation_history` | `zone: int, days: int` | `[{time, action, volume}]` | SQLite |
| 5 | `get_crop_info` | `zone: int` | `{crop, phase, water_need}` | SQLite |
| 6 | `execute_irrigation` | `zone: int, duration: int` | `{status, volume}` | Simulasi |

### 📚 Knowledge Tools (3 tools — fitur pendukung)

| # | Tool | Parameter | Return | Data Source |
|---|---|---|---|---|
| 7 | `search_knowledge_base` | `query: str` | `{results: [text]}` | SQLite FTS / ChromaDB |
| 8 | `get_disease_info` | `crop: str, symptoms: str` | `{disease, cause, treatment}` | Knowledge Base |
| 9 | `get_fertilizer_guide` | `crop: str, phase: str` | `{fertilizer, dosage, timing}` | Knowledge Base |

---

## 8. Evaluasi & Pengujian

### 8.1 Sistem yang Dibandingkan

| Sistem | Deskripsi |
|---|---|
| **Rule-Based (Baseline)** | IF moisture < 30% AND rain_prob < 40% THEN siram |
| **AI Agent (LangGraph + MCP)** | LLM reasoning + tool-calling + HITL |

### 8.2 Skenario Uji Irigasi (Evaluasi Utama)

| Kategori | Jumlah | Contoh |
|---|---|---|
| **Sederhana** (2-3 faktor) | 15-20 | Tanah kering + cerah → siram |
| **Kompleks** (4+ faktor) | 15-20 | Tanah agak kering + mau hujan + baru disiram + fase generatif |
| **Total** | **30-40 skenario** | Dengan ground truth dari pedoman agronomis |

### 8.3 Skenario Uji Knowledge (Evaluasi Pendukung)

| Kategori | Jumlah | Contoh |
|---|---|---|
| Identifikasi penyakit | 5-10 | "Daun padi menguning, ada bercak coklat" |
| Panduan pemupukan | 5-10 | "Kapan pupuk urea untuk jagung fase vegetatif?" |

### 8.4 Metrik Evaluasi

| Metrik | Deskripsi | Target |
|---|---|---|
| **Decision Accuracy** | % keputusan sesuai ground truth | ≥ 85% |
| **Tool-Calling Success Rate** | % tool calls yang benar | ≥ 90%
 |
| **Latency** | Waktu input → output | < 30 detik |
| **Explainability Score** | Skor kualitas penjelasan (evaluator manusia, skala 1-5) | ≥ 3.5 |
| **Human Agreement Rate** | % rekomendasi yang disetujui evaluator | ≥ 80% |
| **Override Rate** | % evaluator menolak/mengubah rekomendasi | Dicatat |
| **Knowledge Relevance** | Relevansi jawaban knowledge tool (skala 1-5) | ≥ 3.5 |

### 8.5 Evaluator
- 3-5 orang (mahasiswa pertanian / agronomist / dosen terkait)
- Menilai: kejelasan, relevansi, kelengkapan, kegunaan penjelasan
- Instrumen: kuesioner skala Likert 1-5

---

## 9. Struktur File Proyek

```
PROJECT MCP PERTANIAN/
├── docs/                           # Dokumen diskusi (1-14)
│
├── src/
│   ├── mcp_server/
│   │   ├── server.py               # MCP Server utama (FastMCP)
│   │   ├── data_tools.py           # 6 data tools (sensor, weather, dll)
│   │   ├── knowledge_tools.py      # 3 knowledge tools (disease, fertilizer)
│   │   ├── water_balance.py        # Water Balance Model (estimasi moisture)
│   │   └── nasa_power.py           # NASA POWER API client
│   │
│   ├── agent/
│   │   ├── graph.py                # Custom LangGraph StateGraph
│   │   ├── state.py                # State definition (TypedDict)
│   │   ├── nodes.py                # Node functions (gather, analyze, review, execute)
│   │   └── prompts.py              # System prompts untuk LLM
│   │
│   ├── baseline/
│   │   └── rule_agent.py           # Rule-based agent (baseline pembanding)
│   │
│   ├── api/
│   │   └── main.py                 # FastAPI backend (frontend ↔ agent)
│   │
│   └── evaluation/
│       ├── scenarios.py            # 30-50 skenario uji
│       ├── evaluator.py            # Script evaluasi otomatis
│       └── results/                # Hasil evaluasi (JSON/CSV)
│
├── frontend/
│   ├── index.html                  # Dashboard utama
│   ├── style.css                   # Styling
│   └── app.js                      # Frontend logic
│
├── data/
│   ├── nasa_power/                 # Data cuaca dari NASA POWER
│   ├── knowledge_base/             # Dokumen pertanian (PDF → teks)
│   └── database.db                 # SQLite (history, crop info, dll)
│
├── requirements.txt
└── README.md
```

---

## 10. Timeline Pengerjaan

| Minggu | Aktivitas | Output |
|---|---|---|
| **1-2** | Setup environment + ambil data NASA POWER + kumpulkan dokumen pertanian | Python env, Ollama running, dataset cuaca 1 tahun, 5-10 dokumen pertanian |
| **3-4** | Bangun MCP Server: 6 data tools + Water Balance Model | MCP server berjalan, semua data tools bisa dipanggil |
| **5** | Bangun MCP Server: 3 knowledge tools + knowledge base | Knowledge tools berfungsi, dokumen bisa dicari |
| **6-7** | Bangun AI Agent: Custom LangGraph StateGraph + HITL | Agent bisa reasoning, panggil tools, pause untuk review |
| **8** | Bangun Rule-Based Agent + definisikan 30-50 skenario | Baseline ready, skenario dengan ground truth |
| **9** | Evaluasi: jalankan semua skenario + kuesioner evaluator | Data hasil pengujian lengkap |
| **10-11** | Web Dashboard + FastAPI backend | Demo visual interaktif |
| **12-16** | Penulisan skripsi | Draft skripsi |

**Total: ~4 bulan development + 1-1.5 bulan penulisan**

---

## 11. Pertanyaan untuk Dosen Pembimbing (Revisi)

> **Bawa dokumen ini saat konsultasi. Tanyakan:**

### Tentang Judul & Lingkup
1. Apakah judul **"Rancang Bangun AI Agent Berbasis LLM dengan LangGraph dan MCP untuk Sistem Asisten Pertanian Cerdas"** dapat diterima?
2. Apakah lingkup **irigasi (utama) + knowledge retrieval penyakit & pemupukan (pendukung)** cukup atau terlalu luas?

### Tentang Teknologi
3. Apakah penggunaan **LangGraph** (untuk orchestration + human-in-the-loop) dan **MCP** (untuk tool access) dapat diterima?
4. Apakah penggunaan **LLM open-source lokal (Ollama)** dapat diterima?
5. Apakah MCP dan LangGraph perlu dijelaskan lebih detail di proposal?

### Tentang Data
6. Apakah **data cuaca dari NASA POWER API** dapat diterima?
7. Apakah **estimasi soil moisture via Water Balance Model** dapat diterima?
8. Apakah **5-10 dokumen Kementan/FAO** cukup untuk knowledge base?

### Tentang Metodologi
9. Apakah perbandingan **AI Agent vs Rule-Based** pada **30-50 skenario** cukup?
10. Apakah **3-5 evaluator manusia** untuk menilai explainability dan HITL cukup?

---

## 12. Risiko & Mitigasi

| Risiko | Severity | Mitigasi |
|---|---|---|
| LangGraph breaking changes | 🟡 Sedang | Pin versi di requirements.txt, jangan upgrade sembarangan |
| LLM lambat di hardware terbatas | 🟡 Sedang | Mulai dengan model kecil (Qwen2.5-3B), upgrade jika hardware cukup |
| Scope creep (knowledge tools membengkak) | 🔴 Tinggi | **Batasi**: 5-10 dokumen, 3 knowledge tools, evaluasi knowledge bersifat demo |
| Pertanyaan sidang: "mana kontribusi Anda?" | 🟡 Sedang | Kontribusi = Custom StateGraph + arsitektur MCP untuk pertanian, bukan sekadar pakai library |
| Data NASA POWER tidak cukup detail | 🟢 Rendah | NASA POWER sudah mencakup parameter yang dibutuhkan, tambah estimasi |

---

## 13. Kontribusi Skripsi

1. **Arsitektur AI Agent + LangGraph + MCP untuk domain pertanian** — framework yang bisa digunakan peneliti selanjutnya
2. **Implementasi Human-in-the-Loop** — petani tetap punya kendali atas rekomendasi AI
3. **Evaluasi komparatif** — data empiris LLM agent vs rule-based pada berbagai kompleksitas
4. **Integrasi multi-sumber** — agent yang bisa akses sensor data DAN knowledge base melalui satu protokol (MCP)
5. **Identifikasi kapan LLM memberikan value tambah** — pada skenario sederhana vs kompleks

---

> [!IMPORTANT]
> **Langkah pertama setelah plan ini disetujui:** Konsultasi dosen pembimbing dengan membawa dokumen ini. Jangan mulai coding sebelum dosen approve arah dan scope proyek.
