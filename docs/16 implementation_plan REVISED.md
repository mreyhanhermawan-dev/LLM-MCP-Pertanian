# Implementation Plan REVISI: AI Agent Pertanian Cerdas
## LangGraph + MCP + Human-in-the-Loop + Knowledge Retrieval

> Dokumen ini **merevisi dokumen 15** dengan mengintegrasikan 19 temuan kritik (kontradiksi internal, celah metodologis, dan titik serang penguji). Dokumen 15 tetap diarsipkan; **dokumen inilah acuan implementasi kode**.
>
> Ringkasan perubahan utama vs dokumen 15:
> 1. Dependency di-pin versi; baris `sqlite3` dihapus dari requirements
> 2. Baseline berlapis: Rule-Simple + Rule-Multi (+ opsional Decision Tree)
> 3. Prosedur ground truth wajib sitasi sumber + validasi agronom/dosen
> 4. Uji signifikansi statistik (McNemar, Wilson CI)
> 5. Gather data = LLM dynamic tool-calling dari kandidat subset (bukan hardcoded)
> 6. Klasifikasi hybrid + jalur keempat "umum" + fallback confidence rendah
> 7. Metodologi `predict_rain` terdefinisi (climatology + persistence)
> 8. Tabel parameter Water Balance lengkap dengan sitasi FAO 56
> 9. Target latensi diferensial per komponen (sederhana <20s, kompleks <45s)
> 10. HITL tiga opsi: Setuju / Tolak / Ubah
> 11. Frontend dimundurkan ke minggu 8–9
> 12–19. Query expansion FTS, deskripsi tools realistis, metrik water saving, tests/, .env.example, konsistensi docs/, draft kuesioner, kontribusi dipertajam

---

## 1. Judul Skripsi

> **"Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph dan Model Context Protocol untuk Sistem Asisten Pertanian Cerdas"**

(Tidak berubah dari dokumen 15.)

---

## 2. Hipotesis (Revisi — Falsifiable)

> *"AI Agent berbasis LLM yang diorkestrasikan dengan LangGraph dan mengakses tools melalui Model Context Protocol memberikan **decision accuracy yang setara atau lebih baik** dibandingkan rule-based system pada skenario sederhana, dan **secara signifikan lebih akurat** (McNemar test, α = 0,05) serta **lebih explainable** (skor evaluator ≥ 3,5/5) pada skenario dengan faktor keputusan kompleks (≥ 4 faktor)."*

### Implikasi falsifiability
- Klaim keunggulan **dibatasi pada skenario kompleks** — bukan klaim umum
- Jika hasil tidak signifikan → hipotesis ditolak sebagian dan **tetap dilaporkan apa adanya** (ini nilai ilmiah, bukan kegagalan)
- Explainability dinilai instrumen terstandar (Lampiran A), bukan kesan subjektif

---

## 3. Arsitektur Sistem (Revisi)

```
┌──────────────────────────────────────────────────────────────────┐
│                    LAPISAN 5: FRONTEND                            │
│   Web Dashboard (HTML + CSS + JS vanilla)                        │
│   • Input skenario / pertanyaan petani                           │
│   • Tampilan rekomendasi + penjelasan + data pendukung           │
│   • Tombol [Setuju] / [Ubah] / [Tolak] (Human-in-the-Loop)       │
│   • Visualisasi data sensor & riwayat                            │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP (fetch/polling)
┌──────────────────────────────┼───────────────────────────────────┐
│                    LAPISAN 4: ORCHESTRATION                       │
│                                                                  │
│   LangGraph (Custom StateGraph + checkpointer)                   │
│   ┌──────────┐ ┌───────────┐ ┌──────────────┐ ┌─────────────┐   │
│   │ Classify │→ │ Gather    │→│ LLM Analyze  │→│ Human Review │   │
│   │ (hybrid) │  │ Data      │ │ (Ollama)     │ │ ⏸ interrupt  │   │
│   └──────────┘ │ (LLM pilih│ └──────────────┘ └──────┬──────┘   │
│                │  MCP tools │                         │          │
│                │  dinamis)  │          [Setuju]/[Ubah]/[Tolak]   │
│                └───────────┐         ┌──────────┬───────────┐    │
│                            │         │ Execute  │ Log & Skip │    │
│                            ▼         └────┬─────┴─────┬─────┘    │
│                     ToolNode loop              └────┬──────┘      │
│                     (max N iterasi)                 END           │
│                                                                  │
│   State: messages, query_type, sensor_data, recommendation,      │
│          explanation, human_decision, tool_calls_log             │
└──────────────────────────────┬───────────────────────────────────┘
                               │ langchain-mcp-adapters
┌──────────────────────────────┼───────────────────────────────────┐
│   LAPISAN 3: FRAMEWORK                                            │
│   LangChain Core + ChatOllama + MultiServerMCPClient (stdio)      │
└──────────────────────────────┼───────────────────────────────────┘
                               │ MCP Protocol (JSON-RPC 2.0, stdio)
┌──────────────────────────────┼───────────────────────────────────┐
│   LAPISAN 2: MCP SERVER (FastMCP, mcp SDK resmi)                  │
│   📊 6 Data Tools  |  📚 3 Knowledge Tools        (lihat §7)      │
└──────────────────────────────┬───────────────────────────────────┘
                               │
┌──────────────────────────────┼───────────────────────────────────┐
│   LAPISAN 1: DATA SOURCES                                         │
│   NASA POWER API (cache JSON lokal + fallback sintetis)           │
│   Water Balance Model (Hargreaves, param FAO 56 — lihat §6)       │
│   SQLite (history, crop info) + SQLite FTS5 (knowledge base)      │
└──────────────────────────────────────────────────────────────────┘
```

### Perubahan penting dari dokumen 15
1. **Node `Gather Data` BUKAN pemanggilan 3 tools hardcoded.** Node ini mem-bind daftar *kandidat* tools hasil klasifikasi (subset dari 9 tools), lalu **LLM-lah yang memutuskan tools mana dan parameter apa yang dipanggil** (dynamic tool-calling via ToolNode loop, maksimal 5 iterasi). Dengan demikian klaim kontribusi "LLM mengakses multi-sumber secara dinamis melalui MCP" benar-benar terwujud di kode.
2. **Klasifikasi hybrid** (§4): keyword pre-filter dulu; LLM hanya untuk pertanyaan ambigu; ada jalur keempat `umum`.
3. **Checkpointer** (SQLite/Memory) wajib agar `interrupt()` HITL bisa resume.

---

## 4. Alur Kerja Agent (Revisi)

```
                        ┌──────────────┐
                        │    START     │
                        └──────┬───────┘
                               ▼
                  ┌─────────────────────────┐
                  │  Classify Query (hybrid)│
                  │  1. Keyword pre-filter  │ ← cepat, deterministik
                  │  2. LLM hanya jika      │
                  │     ambigu + confidence │
                  └──────┬──────────────────┘
                         │
        ┌────────────────┼──────────────────┬──────────────┐
        ▼                ▼                  ▼              ▼
    irigasi          penyakit           pemupukan      umum/kompleks
  kandidat:        kandidat:          kandidat:      kandidat:
  moisture,        crop_info,         crop_info,     SEMUA 9 tools
  weather,         disease,           fertilizer,
  rain, history,   knowledge_base     knowledge_base
  crop, execute
        └────────────────┼──────────────────┴──────────────┘
                         ▼
             ┌───────────────────────────┐
             │  Gather Data              │
             │  LLM dynamic tool-calling │ ← dari kandidat subset saja
             │  (ToolNode, max 5 loop)   │
             └──────┬────────────────────┘
                    ▼
             ┌──────────────────┐
             │  LLM Analyze     │ ← reasoning + rekomendasi + penjelasan
             │  Output format:  │    KEPUTUSAN / ALASAN / DETAIL
             └──────┬───────────┘
                    ▼
             ┌──────────────────────────────┐
             │  HUMAN REVIEW  ⏸ interrupt() │
             │  Petani melihat: data,       │
             │  rekomendasi, penjelasan     │
             │  [Setuju] [Ubah] [Tolak]     │
             └──────┬───────────────────────┘
                    │ resume payload:
                    │ {action:"approve"} |
                    │ {action:"modify", modified_params:{...}} |
                    │ {action:"reject"}
          ┌─────────┼──────────────┐
          ▼         ▼              ▼
      Execute   Execute(dgn    Log & Skip
      Action    param ubah)
          └─────────┼──────────────┘
                    ▼
                  END
```

### Detail mekanisme HITL
```python
# node human_review — pola resmi LangGraph (node re-executes on resume;
# desain harus idempotent: TIDAK ada side effect sebelum interrupt())
decision = interrupt({
    "question": "Setujui rekomendasi?",
    "recommendation": state["recommendation"],
    "explanation": state["explanation"],
    "supporting_data": state["sensor_data"],
})
state["human_decision"] = decision
return state
```

Resume payload schema (kontrak API):
```json
{ "action": "approve" }
{ "action": "reject" }
{ "action": "modify", "modified_params": { "duration_min": 15 } }
```

### Anti-loop & guard (wajib)
| Guard | Nilai default |
|---|---|
| Maksimal iterasi ToolNode | 5 |
| `recursion_limit` graph | 25 |
| Timeout satu panggilan LLM | 60 s (`asyncio.wait_for`) |
| Deduplikasi tool call identik | key = `nama:json(args,sort_keys)` |

---

## 5. Teknologi & Dependencies (Revisi)

| Komponen | Teknologi | Kebijakan Versi |
|---|---|---|
| Bahasa | Python 3.12 | Minor version fix |
| LLM Runtime | Ollama lokal | Latest stable |
| Model LLM | **qwen2.5:3b** (default; upgrade 7b jika hardware cukup) | Tag fix |
| Orchestration | LangGraph | **Pin exact saat instalasi** |
| Framework | LangChain Core | Pin exact |
| MCP Bridge | langchain-mcp-adapters | Pin exact |
| MCP Server | `mcp` Python SDK (FastMCP) | Pin exact |
| Checkpointer | langgraph-checkpoint-sqlite | Pin exact |
| Database | SQLite (built-in stdlib) | — |
| Knowledge Store | **SQLite FTS5** (keputusan final) | — |
| Data Cuaca | NASA POWER API + cache lokal + fallback sintetis | — |
| Backend API | FastAPI + uvicorn | Pin exact |
| HTTP client | httpx | Pin exact |
| Config | python-dotenv | Pin exact |
| Testing | pytest | Pin exact |

> [!IMPORTANT]
> **Kebijakan pinning (menjawab risiko #1 dokumen 15):**
> 1. Versi exact dicatat via `pip freeze > requirements.txt` pada hari environment dibuat
> 2. Upgrade library **dilarang** tanpa regression test lulus
> 3. Baris `sqlite3` DIHAPUS dari requirements (bukan package pip; built-in stdlib)

### Konfigurasi `.env.example` (baru)
```
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_BASE_URL=http://localhost:11434
NASA_LAT=-6.9380
NASA_LON=107.6290          # Jatinangor, Sumedang
DB_PATH=data/database.db
KB_DIR=data/knowledge_base
NASA_CACHE_DIR=data/nasa_power
MAX_TOOL_ITERATIONS=5
LLM_TIMEOUT_S=60
AGENT_TEMPERATURE=0
```

---

## 6. Sumber Data & Parameter Model (Revisi)

### 6.1 NASA POWER API
- Endpoint: `GET https://power.larc.nasa.gov/api/temporal/daily/point`
- Parameter request: `parameters=T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,WS2M`, `community=AG`, `format=JSON`, koordinat & rentang tanggal
- **Disclaimer wajib di skripsi:** NASA POWER adalah data historis/analisis dengan delay publikasi ±7 hari — **bukan forecast real-time**. Aplikasi ini menggunakan data historis terbaru yang tersedia + cache JSON lokal; jika jaringan mati, fallback ke dataset sintetis (pola musiman Jawa Barat) yang dideklarasikan eksplisit di bab metodologi.

### 6.2 Water Balance Model — Parameter Lengkap (baru)

State air zona dalam satuan mm air pada kedalaman zona akar:

```
SM(t) = clamp( SM(t-1) + Rain(t) − ETc(t) , 0 , FC )
Drainase(t) = max(0, SM(t-1) + Rain(t) − ETc(t) − FC)   # overflow bucket
ETc(t) = ET0_Hargreaves(t) × Kc(fase) × Ks(SM)
Persen_ketersediaan = (SM − PWP) / (FC − PWP) × 100%
```

Evapotranspirasi referensi — metode Hargreaves (FAO 56):
```
ET0 = 0.0023 × Ra × (Tmean + 17.8) × (Tmax − Tmin)^0.5   [mm/hari]
Ra = radiasi ekstraterestrial (fungsi latitude & day-of-year, FAO 56 Annex 2)
```

| Parameter | Simbol | Nilai (tanah lempung/liam) | Sumber |
|---|---|---|---|
| Kapasitas lapang | FC | 0.32 m³/m³ (~320 mm/m) | FAO I&D Paper 56, Tab. 19 |
| Titik layu permanen | PWP | 0.17 m³/m³ (~170 mm/m) | FAO 56, Tab. 19 |
| Zona akar efektif | Zr | 0.30 m sayuran; 0.50 m padi/jagung dewasa | FAO 56, Tab. 22 |
| Depletion maksimum | p | 0.45–0.55 sesuai tanaman | FAO 56, Tab. 22 |
| Koefisien tanaman | Kc | padi: 1.05/1.20/0.90 per fase; jagung: 0.30/1.20/0.60; sayuran daun: 0.70/1.05/0.95 (awal/tengah/akhir) | FAO 56, Tab. 11–17 |
| Koefisien stres | Ks | 1 jika SM ≥ (1−p)×TAW; linier turun hingga 0 di PWP | FAO 56 §8 |

> [!IMPORTANT]
> **Klaim eksplisit untuk sidang:** soil moisture di sistem ini adalah **ESTIMASI SIMULASI** (model bucket + Hargreaves), bukan pengukuran sensor fisik. Validitas model dibahas sebagai limitasi (bab pembahasan). Ini menjawab pertanyaan penguji klasik "sensor Anda apa?"

### 6.3 Metodologi `predict_rain` (baru — sebelumnya tidak terdefinisi)

Probabilitas hujan dalam H jam ke depan = gabungan dua sinyal:
```
P_rain = clamp( 0.7 × f_climatology(bulan_saat_ini) + 0.3 × persistence , 0.05 , 0.95 )

f_climatology = frekuensi hari dengan PRECTOTCORR > 2 mm pada bulan kalender yang sama
                dalam data historis (≥1 tahun)
persistence   = 0.75 jika hujan signifikan kemarin/hari ini, else 0.15
```
Bobot 0.7/0.3 adalah pilihan pragmatis yang **dinyatakan eksplisit**; sensitivitas bobot tidak dievaluasi (di luar scope).

### 6.4 Knowledge Base
- 8 dokumen teks demo berbahasa Indonesia (penyakit padi, penyakit jagung, pemupukan padi/jagung/sayuran, pengelolaan air irigasi, hama umum, kalender tanam)
- Konten = ringkasan pengetahuan agronomi umum bertanda `[DOKUMEN DEMO — ganti dengan PDF Kementan/FAO asli untuk versi final]`
- Ingest: chunking ~500 karakter overlap 50 → tabel FTS5 `documents_fts(content)`
- **Query expansion sinonim Indonesia** (menjawab kritik stemming): kamus sinonim statis (`siram↔irigasi↔penyiraman↔menyiram`, `hama↔pengganggu`, `pupuk↔pemupukan↔bera`, dll.) — query diperluas OR sebelum MATCH; fallback LIKE jika FTS kosong

---

## 7. Spesifikasi 9 MCP Tools (deskripsi direalistiskan)

### 📊 Data Tools (6)

| # | Tool | Parameter | Return (JSON string) | Catatan |
|---|---|---|---|---|
| 1 | `get_soil_moisture` | `zone: int` | `{zone, moisture_pct, status, timestamp}` | Estimasi water balance §6.2 |
| 2 | `get_weather_current` | `location: str` | `{temp_c, humidity_pct, wind_ms, rain_mm_24h, data_date}` | **Nama diubah** dari `get_weather` → eksplisit "current estimate from recent historical", field `data_date` menampilkan umur data |
| 3 | `predict_rain` | `hours_ahead: int` | `{probability, method, hours_ahead}` | Metodologi §6.3 |
| 4 | `get_irrigation_history` | `zone: int, days: int` | `[{date, action, duration_min, volume_l}]` | SQLite |
| 5 | `get_crop_info` | `zone: int` | `{crop, variety, phase, days_planted, water_need_mm_day, kc_current}` | SQLite + water balance |
| 6 | `execute_irrigation` | `zone: int, duration_min: int` | `{status, zone, duration_min, volume_l_est}` | **SIMULASI** (log ke SQLite); disebut eksplisit di docstring tool |

### 📚 Knowledge Tools (3)

| # | Tool | Parameter | Return | Ekspektasi jujur |
|---|---|---|---|---|
| 7 | `search_knowledge_base` | `query: str` | `{results: [{doc_id, title, snippet}], expanded_terms}` | Pencarian kata-kunci FTS5 + sinonim — **bukan semantic search** |
| 8 | `get_disease_info` | `crop: str, symptoms: str` | `{matches: [{title, snippet}]}` | Mengembalikan cuplikan dokumen relevan; **diagnosis dilakukan oleh LLM agent**, bukan oleh tool ini |
| 9 | `get_fertilizer_guide` | `crop: str, phase: str` | `{matches: [{title, snippet}]}` | Idem — pencarian panduan, sintesis oleh LLM |

Semua tool: fungsi async, return JSON string bahasa Indonesia, **tanpa print ke stdout** (protokol stdio Windows aman).

---

## 8. Evaluasi & Pengujian (Revisi Besar)

### 8.1 Sistem yang Dibandingkan — Baseline Berlapis

| Sistem | Deskripsi | Peran |
|---|---|---|
| **Rule-Simple** | `IF moisture<30% AND rain_prob<40% THEN siram ELSE tidak` | Batas bawah (floor) |
| **Rule-Multi** | Aturan berjenjang ≥6 faktor: ambang moisture per fase (via p×TAW), rain_prob ≥70% & urgensi < tinggi → tunda; umur sejak irigasi <interval minimum → tolak; Ks stres → naikkan urgensi; suhu tinggi+kelembaban rendah → boost; fase generatif → toleransi lebih ketat | **Pembanding utama yang fair** |
| **AI Agent (LangGraph+MCP)** | LLM reasoning + dynamic tool-calling + HITL (evaluasi pakai keputusan pra-review) | Sistem uji |
| *(Opsional)* Decision Tree | Dilatih supervised dari ground truth skenario (train 70/test 30, seed fix) | Hanya jika waktu cukup; menjawab "kenapa bukan ML biasa?" |

### 8.2 Prosedur Ground Truth (baru — anti circular reasoning)

Untuk **setiap** skenario wajib ada entri terstruktur:

```json
{
  "id": "C-07",
  "kategori": "kompleks",
  "faktor": ["moisture=34%", "rain_prob=55%", "fase=generatif", "irigasi_terakhir=1hari"],
  "narasi": "Tanah agak kering, kemungkinan hujan sedang, fase generatif jagung, baru disiram kemarin sore",
  "ground_truth": {"decision": "tunda", "reason_key": "rain_moderate_plus_recent_irrigation"},
  "sumber": "FAO 56 Tab.22 (p=0.55 jagung); Pedoman Irigasi Kementan PU No.12/PRT/M/2015",
  "divalidasi_oleh": null
}
```

Prosedur:
1. Peneliti menyusun skenario + ground truth **beserta sitasi sumber agronomis**
2. Lembar validasi ditandatangani/diisi **minimal 1 validator eksternal** (agronom/dosen pertanian): setuju/revisi per skenario
3. Skenario yang ground truth-nya diperselisihkan → direvisi ATAU dikeluarkan (dicatat jumlahnya)
4. Distribusi target: **18 sederhana + 18 kompleks = 36 skenario**, plus 10 skenario knowledge (demo)

### 8.3 Analisis Statistik (baru)

| Uji | Untuk apa |
|---|---|
| **Accuracy + Wilson CI 95%** | Tiap sistem vs ground truth (n=36 → CI lebar; dilaporkan jujur) |
| **McNemar exact test** | Perbandingan berpasangan AI vs Rule-Multi pada keputusan benar/salah |
| **Confusion matrix + FP/FN** | FP = irigasi saat tak perlu (boros); FN = irigasi terlewat (stres tanaman); FN diberi bobot lebih tinggi dalam diskusi |
| **Breakdown sederhana vs kompleks** | Menjawab hipotesis: value tambah LLM muncul di kompleks |
| **Water saving simulasi 30 hari** | Total volume air: jadwal tetap vs Rule-Multi vs AI Agent (metrik baru) |

### 8.4 Metrik Lengkap

| Metrik | Definisi/Pengukuran | Target |
|---|---|---|
| Decision Accuracy | % sesuai ground truth, + Wilson CI | Agent ≥85% kompleks |
| Tool-Calling Success Rate | Tool tepat DAN parameter tepat (dicek log) | ≥90% |
| Latency total | median & p90, **per komponen**: classify/gather/analyze | sederhana ≤20 s; kompleks ≤45 s |
| Explainability Score | Rata-rata kuesioner Lampiran A (Likert 1–5, ≥3 evaluator) | ≥3.5 |
| Human Agreement Rate | % approve (termasuk modify) dari evaluator manusia | ≥80% |
| Override Rate | % reject/modify | Dicatat |
| Water Saving | Simulasi 30 hari vs jadwal tetap | Dicatat |
| Knowledge Relevance | Relevansi cuplikan KB (Likert 1–5, demo) | ≥3.5 |

Catatan hardware pengukuran latensi wajib dicatat (CPU/GPU, RAM) karena qwen2.5:3b di CPU-only ≈ 5–15 s/call.

### 8.5 Evaluator & Instrumen
- 3–5 evaluator (mahasiswa pertanian/agronom/dosen), kuesioner Likert **terlampir lengkap** (Lampiran A)
- Cek inter-rater: laporkan rentang skor antar evaluator; jika dispersi besar, diskusikan
- Evaluasi HITL dilakukan **melalui dashboard** (bukan terminal) — alasan frontend dimajukan (§10)

---

## 9. Struktur File Proyek (Revisi)

```
PROJECT MCP PERTANIAN/
├── docs/                              # Dokumen diskusi 1–16 (semua masuk sini)
├── scripts/
│   ├── seed_database.py               # init SQLite + 3 zona demo (padi/jagung/sayuran)
│   └── ingest_knowledge.py            # parse kb/*.txt → SQLite FTS5 (+ sinonim)
├── src/
│   ├── __init__.py
│   ├── config.py                      # baca .env (model, koordinat, path)
│   ├── mcp_server/
│   │   ├── server.py                  # FastMCP, register 9 tools, transport stdio
│   │   ├── data_tools.py              # 6 data tools
│   │   ├── knowledge_tools.py         # 3 knowledge tools (FTS5 + sinonim)
│   │   ├── water_balance.py           # Hargreaves + bucket + Kc/Ks (param §6.2)
│   │   ├── nasa_power.py              # client API + cache + fallback sintetis
│   │   └── database.py                # koneksi & helper SQLite
│   ├── agent/
│   │   ├── graph.py                   # StateGraph + conditional edges + checkpointer
│   │   ├── state.py                   # TypedDict state
│   │   ├── nodes.py                   # classify_hybrid, gather (ToolNode loop),
│   │   │                              # analyze, human_review(interrupt), act
│   │   └── prompts.py                 # prompt ID + format output + anti-loop
│   ├── baseline/
│   │   └── rule_agent.py              # RuleSimple + RuleMulti
│   ├── api/
│   │   └── main.py                    # FastAPI: /api/query, /api/approve(resume),
│   │                                  # /api/zones, /api/history/{zone}
│   ├── evaluation/
│   │   ├── scenarios.py               # 36+10 skenario + ground truth + sitasi
│   │   ├── mock_injector.py           # injeksi kondisi deterministik per skenario
│   │   ├── evaluator.py               # jalankan 3 sistem + statistik (McNemar, CI)
│   │   └── results/                   # CSV/JSON output
│   └── tracer.py                      # logging tool-call & latency per komponen
├── frontend/
│   ├── index.html                     # + tombol [Setuju][Ubah][Tolak]
│   ├── style.css
│   └── app.js
├── tests/
│   ├── test_water_balance.py          # ET₀ Hargreaves vs contoh FAO 56
│   ├── test_tools_smoke.py            # 9 tools return valid JSON
│   └── test_baseline.py
├── data/
│   ├── nasa_power/                    # cache JSON
│   ├── knowledge_base/                # 8 dokumen demo .txt
│   └── database.db                    # dibuat oleh seed_database.py
├── .env.example                       # konfigurasi terpusat
├── .gitignore
├── requirements.txt                   # HASIL pip freeze (exact pins)
└── README.md
```

---

## 10. Timeline Revisi (frontend dimajukan)

| Minggu | Aktivitas | Output |
|---|---|---|
| 1–2 | Environment (venv, Ollama, pin versi) + tarik data NASA POWER 1 tahun + susun 8 dokumen KB | Env stabil, cache cuaca, KB |
| 3–4 | MCP data tools + Water Balance + **tests numerik** | 6 tools lolos smoke test |
| 5 | Knowledge tools + ingest FTS5 | 3 tools berfungsi |
| 6–7 | Agent: classify hybrid, gather dynamic, analyze, **HITL interrupt/resume** | Graph end-to-end via CLI |
| 8 | Baseline Rule-Simple/Multi + **mulai frontend** | Baseline siap, UI dasar |
| 9 | Frontend + FastAPI selesai; evaluasi otomatis 36 skenario | Demo visual; hasil otomatis v1 |
| 10 | **Evaluasi manusia via dashboard** (kuesioner Lampiran A) + validasi ground truth oleh validator | Data agreement/explainability |
| 11 | Analisis statistik (McNemar, CI, water saving) + perbaikan bug | Bab hasil siap |
| 12–16 | Penulisan skripsi | Draft → sidang |

---

## 11. Pertanyaan untuk Dosen Pembimbing (Revisi)

**Judul & Lingkup** — sama seperti dokumen 15 (poin 1–2).

**Metodologi (baru/diperbarui):**
1. Apakah prosedur ground truth dengan **validasi 1 validator eksternal** cukup, atau perlu panel?
2. Apakah **baseline berlapis** (Rule-Simple + Rule-Multi) sudah dianggap pembanding yang adil?
3. Apakah n=36 skenario + McNemar test dapat diterima untuk klaim signifikansi?
4. Apakah estimasi soil moisture via water balance (bukan sensor fisik) dapat diterima dengan disclaimer limitasi?

**Teknologi** — sama seperti dokumen 15 (Ollama lokal, LangGraph+MCP, NASA POWER, 8 dokumen KB).

---

## 12. Risiko & Mitigasi (Diperluas)

| Risiko | Severity | Mitigasi |
|---|---|---|
| LangGraph breaking changes | 🟡 | Pin exact (pip freeze); upgrade butuh test lulus |
| **Misclassification oleh model 3B** | 🟡 | Hybrid keyword pre-filter; jalur fallback `umum`; ukur classification accuracy terpisah |
| **Latency tinggi di CPU-only** | 🟡 | Default 3B; ukur per komponen; target diferensial; catat spek hardware |
| Scope creep knowledge tools | 🔴 | Tetap: 8 dokumen, 3 tools, evaluasi demo |
| Stdio MCP quirks Windows | 🟡 | Tanpa print stdout; `python -u`; log ke stderr |
| FTS5 recall rendah (bahasa ID) | 🟡 | Kamus sinonim + fallback LIKE; deklarasi limitasi |
| NASA POWER delay/offline | 🟢 | Cache + fallback sintetis terdeklarasi |
| Validator ground truth sulit didapat | 🟡 | Ajukan awal ke dosen/agronom; alternatif: 2 mahasiswa tingkat akhir agronomi |
| Pertanyaan "mana kontribusi Anda?" | 🟡 | Jawab pakai framing kontribusi §13 |

---

## 13. Kontribusi Skripsi (Dipertajam)

> Prinsip: **pakai library ≠ kontribusi**. Custom StateGraph adalah *implementasi*, bukan kontribusi tersendiri.

1. **Dataset skenario uji** — 36 skenario irigasi ber-ground-truth dengan sitasi agronomis + lembar validasi pakar; dapat digunakan ulang peneliti lain
2. **Analisis empiris komparatif** — Rule-Simple vs Rule-Multi vs LLM Agent pada gradasi kompleksitas, dengan uji statistik; mengidentifikasi **kapan** LLM bernilai tambah
3. **Pola arsitektur integrasi MCP multi-sumber untuk domain agri** — sensor-simulasi + cuaca historis + knowledge base lewat satu protokol, dengan Human-in-the-Loop tiga-opsi (approve/modify/reject) sebagai pola kendali manusia
4. **Instrumen evaluasi explainability + HITL** (kuesioner tervalidasi isi) yang dapat diadopsi penelitian sejenis

---

## Lampiran A — Draft Kuesioner Evaluator (Likert 1–5)

Evaluasi per rekomendasi agent. Dimensi mengikuti metrik §8.4.

| # | Butir | Dimensi |
|---|---|---|
| 1 | Penjelasan rekomendasi mudah saya pahami | Kejelasan |
| 2 | Penjelasan menggunakan istilah yang tepat untuk petani | Kejelasan |
| 3 | Data pendukung yang ditampilkan relevan dengan keputusan | Relevansi |
| 4 | Rekomendasi sesuai kondisi lahan pada skenario | Relevansi |
| 5 | Informasi cukup lengkap untuk saya mengambil keputusan | Kelengkapan |
| 6 | Tidak ada informasi penting yang terlewat | Kelengkapan |
| 7 | Penjelasan membantu saya memahami *mengapa*, bukan hanya *apa* | Kegunaan |
| 8 | Saya percaya rekomendasi ini layak dieksekusi | Trust |
| 9 | Secara keseluruhan saya menyetujui rekomendasi ini | Agreement |
| 10 | Saya akan merasa nyaman jika sistem seperti ini dipakai harian | Trust |

Plus keputusan terstruktur: `[Setuju] [Setuju-dengan-perubahan] [Tolak]` + kolom alasan bebas (untuk analisis override rate).

## Lampiran B — Contoh Skenario Terisi

| ID | Kategori | Narasi | Ground truth | Sumber |
|---|---|---|---|---|
| S-01 | sederhana | Moisture 18%, hujan probabilitas 10%, fase vegetatif padi | SIRAM 30 menit | FAO 56 (p≈0.5, Ks<1) |
| S-02 | sederhana | Moisture 55%, disiram 2 jam lalu | JANGAN | interval minimum irigasi |
| S-03 | sederhana | Moisture 25%, hujan probabilitas 85% dalam 3 jam | TUNDA | konservasi air |
| C-07 | kompleks | Moisture 34%, hujan 55%, generatif jagung, disiram semalam | TUNDA (monitor) | FAO 56 Tab.22; pedoman irigasi |
| C-12 | kompleks | Moisture 28%, hujan 40%, suhu 33°C, RH 45%, vegetatif awal jagung | SIRAM | Kc awal rendah tapi Ks mulai stres |
