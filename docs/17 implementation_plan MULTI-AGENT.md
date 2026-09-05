# Implementation Plan REVISI v2: AI Agent Pertanian Cerdas — Multi-Agent
## LangGraph + MCP + Multi-Agent Domain Spesialisasi + Human-in-the-Loop

> Dokumen ini **merevisi dokumen 16** dengan satu perubahan arsitektural fundamental: **migrasi dari single agent monolitik ke arsitektur multi-agent berbasis domain spesialisasi**. Dokumen 16 tetap diarsipkan; **dokumen inilah acuan implementasi kode**.
>
> Ringkasan perubahan utama vs dokumen 16:
> 1. Arsitektur berubah dari 1 agent monolitik → **5 agent** (1 Router + 4 Specialist)
> 2. Setiap specialist agent punya **system prompt domain-specific** dan **tool subset tersendiri**
> 3. Router Agent menggunakan **hybrid classification** (keyword first, LLM fallback) untuk delegasi
> 4. LangGraph `StateGraph` di-refactor menjadi **parent graph + 4 sub-graph** (pola supervisor)
> 5. HITL tetap shared di layer atas (setelah specialist agent selesai)
> 6. Struktur file proyek di-reorganisasi per-agent
> 7. Evaluasi diperkaya: **routing accuracy** + **per-agent accuracy breakdown**
> 8. Kontribusi skripsi diperkuat: pola multi-agent domain spesialisasi
>
> Semua aspek lain (teknologi, dependencies, data sources, water balance, MCP tools, baseline, ground truth, statistik, kuesioner) **TIDAK BERUBAH** dari dokumen 16.

---

## 1. Judul Skripsi

> **"Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph dan Model Context Protocol untuk Sistem Asisten Pertanian Cerdas"**

(Tidak berubah dari dokumen 16.)

---

## 2. Hipotesis (Diperkuat — Falsifiable)

> *"AI Agent **multi-domain** berbasis LLM yang diorkestrasikan dengan LangGraph dan mengakses tools melalui Model Context Protocol memberikan **decision accuracy yang setara atau lebih baik** dibandingkan rule-based system pada skenario sederhana, dan **secara signifikan lebih akurat** (McNemar test, α = 0,05) serta **lebih explainable** (skor evaluator ≥ 3,5/5) pada skenario dengan faktor keputusan kompleks (≥ 4 faktor)."*

### Perubahan dari dokumen 16
- Ditambahkan kata **"multi-domain"** untuk mencerminkan arsitektur multi-agent
- Implikasi falsifiability tetap sama (lihat dokumen 16 §2)

---

## 3. Arsitektur Sistem (REVISI BESAR — Multi-Agent)

```
┌──────────────────────────────────────────────────────────────────┐
│                    LAPISAN 5: FRONTEND                            │
│   Web Dashboard (HTML + CSS + JS vanilla)                        │
│   • Input skenario / pertanyaan petani                           │
│   • Tampilan rekomendasi + penjelasan + data pendukung           │
│   • Tombol [Setuju] / [Ubah] / [Tolak] (Human-in-the-Loop)       │
│   • Visualisasi data sensor & riwayat                            │
│   • Indikator agent aktif (misal: "🌾 Irrigation Agent")          │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP (fetch/polling)
┌──────────────────────────────┼───────────────────────────────────┐
│                LAPISAN 4: ORCHESTRATION (Multi-Agent)              │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │              PARENT GRAPH (Supervisor)                       │ │
│  │                                                             │ │
│  │  ┌──────────────────┐                                       │ │
│  │  │  ROUTER AGENT    │  ← Hybrid classify: keyword + LLM     │ │
│  │  │  Tugas: tentukan │     fallback untuk query ambigu        │ │
│  │  │  domain query    │                                       │ │
│  │  └────────┬─────────┘                                       │ │
│  │     ┌─────┼──────────┬──────────────┬──────────────┐        │ │
│  │     ▼     ▼          ▼              ▼              │        │ │
│  │  ┌──────────┐ ┌───────────┐ ┌────────────┐ ┌──────────┐    │ │
│  │  │IRRIGATION│ │ DISEASE   │ │FERTILIZER  │ │ GENERAL  │    │ │
│  │  │ AGENT    │ │ AGENT     │ │ AGENT      │ │ AGENT    │    │ │
│  │  │          │ │           │ │            │ │          │    │ │
│  │  │ Sub-graph│ │ Sub-graph │ │ Sub-graph  │ │Sub-graph │    │ │
│  │  │ gather → │ │ gather →  │ │ gather →   │ │gather →  │    │ │
│  │  │ analyze  │ │ analyze   │ │ analyze    │ │analyze   │    │ │
│  │  └────┬─────┘ └─────┬─────┘ └─────┬──────┘ └────┬─────┘    │ │
│  │       └──────────────┼─────────────┼─────────────┘          │ │
│  │                      ▼                                      │ │
│  │            ┌──────────────────────────────┐                 │ │
│  │            │  HUMAN REVIEW  ⏸ interrupt() │  ← Shared node  │ │
│  │            │  [Setuju] [Ubah] [Tolak]     │                 │ │
│  │            └──────────┬───────────────────┘                 │ │
│  │              ┌────────┼──────────┐                          │ │
│  │              ▼        ▼          ▼                          │ │
│  │          Execute   Execute    Log & Skip                    │ │
│  │          Action    (modified)                               │ │
│  │              └────────┼──────────┘                          │ │
│  │                       ▼                                     │ │
│  │                     END                                     │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                  │
│   Shared State: messages, query_type, routed_to, sensor_data,    │
│          recommendation, explanation, human_decision,             │
│          tool_calls_log, agent_trace                              │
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

### Perbedaan arsitektural dari dokumen 16

| Aspek | Dokumen 16 (Single Agent) | Dokumen 17 (Multi-Agent) |
|---|---|---|
| Jumlah agent | 1 graph monolitik | **5 agent**: 1 Router + 4 Specialist |
| Klasifikasi | Node dalam graph yang sama | **Router Agent** tersendiri |
| Tool binding | Kandidat subset di-filter per query | **Setiap specialist agent sudah punya tool subset permanen** |
| Prompt | 1 system prompt besar untuk semua tugas | **5 prompt terfokus per domain** |
| LLM calls per query | classify(1) + gather(1–5) + analyze(1) = 3–7 | router(0–1) + gather(1–5) + analyze(1) = 2–7 |
| State | Shared | **Shared** (sama — TypedDict tunggal) |
| HITL | Node dalam graph | **Shared node di parent graph** (sama posisi) |
| Debugging | 1 graph besar | **Per sub-graph terpisah** (lebih mudah isolasi) |

### Mengapa multi-agent (bukan hanya multi-node)?
1. **Prompt isolation** — setiap specialist punya system prompt yang hanya berisi konteks domainnya → LLM kecil (3B) lebih efektif karena tidak dibebani instruksi semua domain sekaligus
2. **Tool scope reduction** — specialist hanya "melihat" tools yang relevan → mengurangi hallucinated tool-calls
3. **Independent testability** — setiap sub-graph bisa di-test tanpa menjalankan keseluruhan sistem
4. **Extensibility** — menambah domain baru = menambah agent baru tanpa mengubah agent lain

---

## 4. Spesifikasi 5 Agent (BARU)

### 4.1 Router Agent (Supervisor)

| Atribut | Detail |
|---|---|
| **Peran** | Menerima query user, menentukan domain, mendelegasikan ke specialist agent yang tepat |
| **Metode routing** | **Hybrid** (sama seperti klasifikasi dok 16, tapi di-encapsulate sebagai agent tersendiri): |
| | 1. **Keyword pre-filter** (cepat, deterministik): regex/keyword matching |
| | 2. **LLM classification** hanya jika keyword ambigu/tidak match + confidence score |
| **Output** | `routed_to: "irrigation" | "disease" | "fertilizer" | "general"` |
| **Tools** | Tidak punya tools — hanya logika routing |
| **Fallback** | Jika confidence < threshold → route ke `General Agent` |

Logika routing keyword:

```python
ROUTING_KEYWORDS = {
    "irrigation": [
        "siram", "irigasi", "air", "kering", "basah", "moisture",
        "kelembaban tanah", "penyiraman", "genangan", "debit"
    ],
    "disease": [
        "penyakit", "hama", "busuk", "layu", "bercak", "kuning",
        "wereng", "ulat", "jamur", "virus", "bakteri", "gejala"
    ],
    "fertilizer": [
        "pupuk", "pemupukan", "NPK", "urea", "kompos", "nutrisi",
        "unsur hara", "defisiensi", "kekurangan", "dosis"
    ],
}
# Jika tidak ada match atau multi-match → LLM disambiguasi
# Jika LLM confidence < 0.6 → route ke general
```

### 4.2 Irrigation Agent (Specialist)

| Atribut | Detail |
|---|---|
| **Domain** | Keputusan irigasi, manajemen air, kelembaban tanah |
| **System prompt** | Ahli irigasi pertanian; fokus pada water balance, jadwal siram, kondisi cuaca |
| **Tool subset** | `get_soil_moisture`, `get_weather_current`, `predict_rain`, `get_irrigation_history`, `get_crop_info`, `execute_irrigation` (6 tools) |
| **Output format** | KEPUTUSAN: [siram/tunda/jangan] / ALASAN: ... / DETAIL: durasi, volume, jadwal |
| **Sub-graph nodes** | `gather_data` (ToolNode loop, max 5) → `analyze` (LLM reasoning) |

System prompt inti:
```
Anda adalah ahli irigasi pertanian. Tugas Anda:
1. Kumpulkan data terkait dari tools yang tersedia (moisture, cuaca, prediksi hujan, riwayat irigasi, info tanaman)
2. Analisis kondisi berdasarkan water balance model dan prinsip FAO 56
3. Berikan rekomendasi irigasi yang jelas dengan format:
   KEPUTUSAN: [SIRAM / TUNDA / JANGAN SIRAM]
   ALASAN: [penjelasan mengapa, referensi data]
   DETAIL: [durasi, volume estimasi, jadwal]

Pertimbangkan: kelembaban tanah, prediksi hujan, fase tanaman, irigasi terakhir,
koefisien stres (Ks), suhu & kelembaban udara. Jelaskan dengan bahasa petani.
```

### 4.3 Disease Agent (Specialist)

| Atribut | Detail |
|---|---|
| **Domain** | Identifikasi penyakit & hama, rekomendasi pengendalian |
| **System prompt** | Ahli perlindungan tanaman; fokus pada gejala, diagnosa, dan pengendalian |
| **Tool subset** | `get_crop_info`, `get_disease_info`, `search_knowledge_base` (3 tools) |
| **Output format** | DIAGNOSIS: ... / ALASAN: ... / PENGENDALIAN: langkah-langkah |
| **Sub-graph nodes** | `gather_data` (ToolNode loop, max 5) → `analyze` (LLM reasoning) |

System prompt inti:
```
Anda adalah ahli perlindungan tanaman. Tugas Anda:
1. Identifikasi informasi tanaman dari tools yang tersedia
2. Cari referensi penyakit/hama di knowledge base berdasarkan gejala yang dilaporkan
3. Berikan diagnosis dan rekomendasi pengendalian dengan format:
   DIAGNOSIS: [nama penyakit/hama yang diduga]
   ALASAN: [gejala yang cocok, referensi knowledge base]
   PENGENDALIAN: [langkah pengendalian — kultur teknis, biologis, kimia jika perlu]

Gunakan bahasa yang mudah dipahami petani. Jelaskan tingkat keparahan dan urgensi.
```

### 4.4 Fertilizer Agent (Specialist)

| Atribut | Detail |
|---|---|
| **Domain** | Pemupukan, dosis, jadwal, kebutuhan nutrisi tanaman |
| **System prompt** | Ahli nutrisi tanaman; fokus pada pemupukan tepat guna |
| **Tool subset** | `get_crop_info`, `get_fertilizer_guide`, `search_knowledge_base` (3 tools) |
| **Output format** | REKOMENDASI PUPUK: ... / ALASAN: ... / DETAIL: dosis, jadwal, cara aplikasi |
| **Sub-graph nodes** | `gather_data` (ToolNode loop, max 5) → `analyze` (LLM reasoning) |

System prompt inti:
```
Anda adalah ahli nutrisi tanaman dan pemupukan. Tugas Anda:
1. Identifikasi kondisi tanaman saat ini (fase pertumbuhan, jenis tanaman)
2. Cari panduan pemupukan dari knowledge base
3. Berikan rekomendasi pemupukan dengan format:
   REKOMENDASI PUPUK: [jenis pupuk dan dosis]
   ALASAN: [kebutuhan fase saat ini, referensi knowledge base]
   DETAIL: [cara aplikasi, jadwal, catatan penting]

Sesuaikan rekomendasi dengan fase pertumbuhan. Jelaskan dengan bahasa petani.
```

### 4.5 General Agent (Specialist + Fallback)

| Atribut | Detail |
|---|---|
| **Domain** | Query umum, campuran, atau yang tidak bisa di-route secara spesifik |
| **System prompt** | Asisten pertanian umum; bisa menjawab berbagai topik |
| **Tool subset** | **SEMUA 9 tools** (akses penuh) |
| **Output format** | JAWABAN: ... / ALASAN: ... / DETAIL: ... |
| **Sub-graph nodes** | `gather_data` (ToolNode loop, max 5) → `analyze` (LLM reasoning) |
| **Kapan dipakai** | 1) Query lintas domain, 2) Router tidak confident, 3) Pertanyaan informasi umum |

System prompt inti:
```
Anda adalah asisten pertanian cerdas serba guna. Anda memiliki akses ke semua tools:
data sensor, cuaca, prediksi hujan, riwayat irigasi, info tanaman, eksekusi irigasi,
knowledge base, informasi penyakit, dan panduan pemupukan.

Tugas Anda: jawab pertanyaan petani secara komprehensif.
Format output:
   JAWABAN: [jawaban utama]
   ALASAN: [data & logika pendukung]
   DETAIL: [informasi tambahan yang relevan]

Jika pertanyaan melibatkan keputusan (siram/pupuk/pengendalian), berikan rekomendasi
eksplisit. Jelaskan dengan bahasa petani.
```

---

## 5. Alur Kerja Multi-Agent (REVISI)

```
                        ┌──────────────┐
                        │    START     │
                        └──────┬───────┘
                               ▼
                  ┌─────────────────────────┐
                  │    ROUTER AGENT          │
                  │  1. Keyword pre-filter   │ ← cepat, deterministik
                  │  2. LLM hanya jika       │
                  │     ambigu + confidence   │
                  │  Output: routed_to        │
                  └──────┬──────────────────┘
                         │
        ┌────────────────┼──────────────────┬──────────────┐
        ▼                ▼                  ▼              ▼
  ┌───────────┐   ┌───────────┐    ┌────────────┐   ┌───────────┐
  │IRRIGATION │   │ DISEASE   │    │FERTILIZER  │   │ GENERAL   │
  │ AGENT     │   │ AGENT     │    │ AGENT      │   │ AGENT     │
  │           │   │           │    │            │   │           │
  │ tools:    │   │ tools:    │    │ tools:     │   │ tools:    │
  │ moisture, │   │ crop_info,│    │ crop_info, │   │ SEMUA     │
  │ weather,  │   │ disease,  │    │ fertilizer,│   │ 9 tools   │
  │ rain,     │   │ knowledge │    │ knowledge  │   │           │
  │ history,  │   └─────┬─────┘    └──────┬─────┘   └─────┬─────┘
  │ crop,     │         │                 │               │
  │ execute   │         │                 │               │
  └─────┬─────┘         │                 │               │
        │               │                 │               │
        │  Setiap specialist agent menjalankan:            │
        │  ┌────────────────────────────────────────┐      │
        │  │ gather_data (ToolNode, max 5 loop)     │      │
        │  │   ↓                                    │      │
        │  │ analyze (LLM reasoning + rekomendasi)  │      │
        │  └────────────────────────────────────────┘      │
        │               │                 │               │
        └───────────────┼─────────────────┼───────────────┘
                        ▼
             ┌──────────────────────────────┐
             │  HUMAN REVIEW  ⏸ interrupt() │  ← di parent graph
             │  Petani melihat:             │
             │  • Agent yang menjawab       │
             │  • Data pendukung            │
             │  • Rekomendasi + penjelasan  │
             │  [Setuju] [Ubah] [Tolak]     │
             └──────────┬───────────────────┘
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

### Implementasi LangGraph — Parent Graph + Sub-Graphs

```python
# === Parent Graph (Supervisor) ===
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command

class AgriState(TypedDict):
    messages: Annotated[list, add_messages]
    query: str
    query_type: str                    # "irrigation" | "disease" | "fertilizer" | "general"
    routed_to: str                     # nama agent yang dipilih router
    routing_method: str                # "keyword" | "llm" — untuk logging
    routing_confidence: float          # 0.0–1.0
    sensor_data: dict                  # data dari tools
    recommendation: str               # rekomendasi final dari specialist
    explanation: str                   # penjelasan untuk petani
    human_decision: dict               # payload HITL
    tool_calls_log: list               # log semua tool calls
    agent_trace: list                  # [{"agent": "router", "duration_ms": ...}, ...]

# Parent graph
parent = StateGraph(AgriState)

parent.add_node("router", router_agent)              # Router Agent
parent.add_node("irrigation", irrigation_subgraph)    # Sub-graph
parent.add_node("disease", disease_subgraph)          # Sub-graph
parent.add_node("fertilizer", fertilizer_subgraph)    # Sub-graph
parent.add_node("general", general_subgraph)          # Sub-graph
parent.add_node("human_review", human_review_node)    # Shared HITL
parent.add_node("act", act_node)                      # Execute/Skip

parent.add_edge(START, "router")
parent.add_conditional_edges("router", route_to_specialist, {
    "irrigation": "irrigation",
    "disease": "disease",
    "fertilizer": "fertilizer",
    "general": "general",
})
parent.add_edge("irrigation", "human_review")
parent.add_edge("disease", "human_review")
parent.add_edge("fertilizer", "human_review")
parent.add_edge("general", "human_review")
parent.add_edge("human_review", "act")
parent.add_edge("act", END)

graph = parent.compile(checkpointer=checkpointer)
```

```python
# === Contoh Sub-Graph (Irrigation Agent) ===
def build_irrigation_subgraph():
    sg = StateGraph(AgriState)

    # Bind LLM with irrigation-specific tools only
    irrigation_tools = [
        get_soil_moisture, get_weather_current, predict_rain,
        get_irrigation_history, get_crop_info, execute_irrigation
    ]
    llm_with_tools = llm.bind_tools(irrigation_tools)

    sg.add_node("gather", create_gather_node(llm_with_tools, IRRIGATION_SYSTEM_PROMPT))
    sg.add_node("tools", ToolNode(irrigation_tools))
    sg.add_node("analyze", create_analyze_node(llm, IRRIGATION_ANALYZE_PROMPT))

    sg.add_edge(START, "gather")
    sg.add_conditional_edges("gather", should_continue_tools, {
        "tools": "tools",
        "analyze": "analyze",
    })
    sg.add_edge("tools", "gather")  # loop back
    sg.add_edge("analyze", END)

    return sg.compile()
```

### Detail mekanisme HITL (TIDAK BERUBAH dari dokumen 16)
```python
# node human_review — di parent graph, shared oleh semua specialist
decision = interrupt({
    "question": "Setujui rekomendasi?",
    "agent_used": state["routed_to"],              # BARU: petani tahu agent mana
    "recommendation": state["recommendation"],
    "explanation": state["explanation"],
    "supporting_data": state["sensor_data"],
})
state["human_decision"] = decision
return state
```

Resume payload schema (kontrak API — sama seperti dokumen 16):
```json
{ "action": "approve" }
{ "action": "reject" }
{ "action": "modify", "modified_params": { "duration_min": 15 } }
```

### Anti-loop & guard (wajib — TIDAK BERUBAH)
| Guard | Nilai default |
|---|---|
| Maksimal iterasi ToolNode per specialist | 5 |
| `recursion_limit` parent graph | 30 (naik dari 25 karena ada sub-graph) |
| Timeout satu panggilan LLM | 60 s (`asyncio.wait_for`) |
| Deduplikasi tool call identik | key = `nama:json(args,sort_keys)` |

---

## 6. Tool Assignment per Agent (BARU)

Tabel berikut menunjukkan distribusi 9 MCP tools ke setiap specialist agent:

| Tool | Irrigation | Disease | Fertilizer | General |
|---|---|---|---|---|
| `get_soil_moisture` | ✅ | — | — | ✅ |
| `get_weather_current` | ✅ | — | — | ✅ |
| `predict_rain` | ✅ | — | — | ✅ |
| `get_irrigation_history` | ✅ | — | — | ✅ |
| `get_crop_info` | ✅ | ✅ | ✅ | ✅ |
| `execute_irrigation` | ✅ | — | — | ✅ |
| `search_knowledge_base` | — | ✅ | ✅ | ✅ |
| `get_disease_info` | — | ✅ | — | ✅ |
| `get_fertilizer_guide` | — | — | ✅ | ✅ |
| **Total tools** | **6** | **3** | **3** | **9** |

> [!NOTE]
> Prinsip: specialist agent hanya melihat tools yang relevan dengan domainnya → mengurangi risiko hallucinated tool-calls dan mempercepat reasoning LLM karena konteks tools lebih kecil.
>
> **General Agent** memiliki akses ke SEMUA 9 tools karena berfungsi sebagai fallback untuk query lintas domain.

---

## 7. Teknologi & Dependencies (TIDAK BERUBAH dari dokumen 16)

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
> **Kebijakan pinning (tidak berubah):**
> 1. Versi exact dicatat via `pip freeze > requirements.txt` pada hari environment dibuat
> 2. Upgrade library **dilarang** tanpa regression test lulus
> 3. Baris `sqlite3` DIHAPUS dari requirements (bukan package pip; built-in stdlib)

### Konfigurasi `.env.example` (diperluas)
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
ROUTER_CONFIDENCE_THRESHOLD=0.6    # BARU: batas confidence routing ke general
```

---

## 8. Sumber Data & Parameter Model (TIDAK BERUBAH dari dokumen 16)

### 8.1 NASA POWER API
- Endpoint: `GET https://power.larc.nasa.gov/api/temporal/daily/point`
- Parameter request: `parameters=T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,WS2M`, `community=AG`, `format=JSON`, koordinat & rentang tanggal
- **Disclaimer wajib di skripsi:** NASA POWER adalah data historis/analisis dengan delay publikasi ±7 hari — **bukan forecast real-time**. Aplikasi ini menggunakan data historis terbaru yang tersedia + cache JSON lokal; jika jaringan mati, fallback ke dataset sintetis (pola musiman Jawa Barat) yang dideklarasikan eksplisit di bab metodologi.

### 8.2 Water Balance Model — Parameter Lengkap
(Identik dengan dokumen 16 §6.2 — lihat referensi)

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
> **Klaim eksplisit untuk sidang:** soil moisture di sistem ini adalah **ESTIMASI SIMULASI** (model bucket + Hargreaves), bukan pengukuran sensor fisik. Validitas model dibahas sebagai limitasi (bab pembahasan).

### 8.3 Metodologi `predict_rain`
(Identik dengan dokumen 16 §6.3)

```
P_rain = clamp( 0.7 × f_climatology(bulan_saat_ini) + 0.3 × persistence , 0.05 , 0.95 )

f_climatology = frekuensi hari dengan PRECTOTCORR > 2 mm pada bulan kalender yang sama
                dalam data historis (≥1 tahun)
persistence   = 0.75 jika hujan signifikan kemarin/hari ini, else 0.15
```

### 8.4 Knowledge Base
(Identik dengan dokumen 16 §6.4)
- 8 dokumen teks demo berbahasa Indonesia
- Ingest: chunking ~500 karakter overlap 50 → tabel FTS5
- Query expansion sinonim Indonesia + fallback LIKE

---

## 9. Spesifikasi 9 MCP Tools (TIDAK BERUBAH dari dokumen 16)

### 📊 Data Tools (6)

| # | Tool | Parameter | Return (JSON string) | Catatan |
|---|---|---|---|---|
| 1 | `get_soil_moisture` | `zone: int` | `{zone, moisture_pct, status, timestamp}` | Estimasi water balance §8.2 |
| 2 | `get_weather_current` | `location: str` | `{temp_c, humidity_pct, wind_ms, rain_mm_24h, data_date}` | Data historis terbaru |
| 3 | `predict_rain` | `hours_ahead: int` | `{probability, method, hours_ahead}` | Metodologi §8.3 |
| 4 | `get_irrigation_history` | `zone: int, days: int` | `[{date, action, duration_min, volume_l}]` | SQLite |
| 5 | `get_crop_info` | `zone: int` | `{crop, variety, phase, days_planted, water_need_mm_day, kc_current}` | SQLite + water balance |
| 6 | `execute_irrigation` | `zone: int, duration_min: int` | `{status, zone, duration_min, volume_l_est}` | **SIMULASI** |

### 📚 Knowledge Tools (3)

| # | Tool | Parameter | Return | Ekspektasi jujur |
|---|---|---|---|---|
| 7 | `search_knowledge_base` | `query: str` | `{results: [{doc_id, title, snippet}], expanded_terms}` | FTS5 + sinonim — **bukan semantic search** |
| 8 | `get_disease_info` | `crop: str, symptoms: str` | `{matches: [{title, snippet}]}` | Diagnosis oleh LLM, bukan tool |
| 9 | `get_fertilizer_guide` | `crop: str, phase: str` | `{matches: [{title, snippet}]}` | Pencarian panduan, sintesis oleh LLM |

Semua tool: fungsi async, return JSON string bahasa Indonesia, **tanpa print ke stdout**.

---

## 10. Evaluasi & Pengujian (DIPERKAYA)

### 10.1 Sistem yang Dibandingkan — Baseline Berlapis (TIDAK BERUBAH)

| Sistem | Deskripsi | Peran |
|---|---|---|
| **Rule-Simple** | `IF moisture<30% AND rain_prob<40% THEN siram ELSE tidak` | Batas bawah (floor) |
| **Rule-Multi** | Aturan berjenjang ≥6 faktor | **Pembanding utama yang fair** |
| **AI Agent (Multi-Agent LangGraph+MCP)** | Router + Specialist agents + HITL | Sistem uji |
| *(Opsional)* Decision Tree | Supervised dari ground truth | Jika waktu cukup |

### 10.2 Prosedur Ground Truth (TIDAK BERUBAH dari dokumen 16 §8.2)

Untuk **setiap** skenario wajib ada entri terstruktur:

```json
{
  "id": "C-07",
  "kategori": "kompleks",
  "faktor": ["moisture=34%", "rain_prob=55%", "fase=generatif", "irigasi_terakhir=1hari"],
  "narasi": "Tanah agak kering, kemungkinan hujan sedang, fase generatif jagung, baru disiram kemarin sore",
  "ground_truth": {"decision": "tunda", "reason_key": "rain_moderate_plus_recent_irrigation"},
  "sumber": "FAO 56 Tab.22 (p=0.55 jagung); Pedoman Irigasi Kementan PU No.12/PRT/M/2015",
  "domain": "irrigation",
  "divalidasi_oleh": null
}
```

> [!NOTE]
> **Perubahan minor**: ditambahkan field `"domain"` di setiap skenario untuk memvalidasi routing accuracy.

Prosedur:
1. Peneliti menyusun skenario + ground truth **beserta sitasi sumber agronomis**
2. Lembar validasi ditandatangani/diisi **minimal 1 validator eksternal**
3. Skenario yang ground truth-nya diperselisihkan → direvisi ATAU dikeluarkan
4. Distribusi target: **18 sederhana + 18 kompleks = 36 skenario**, plus 10 skenario knowledge (demo)
5. **BARU**: setiap skenario diberi label `domain` untuk validasi routing

### 10.3 Analisis Statistik (DIPERKAYA)

| Uji | Untuk apa |
|---|---|
| **Accuracy + Wilson CI 95%** | Tiap sistem vs ground truth (n=36) |
| **McNemar exact test** | Perbandingan berpasangan AI vs Rule-Multi |
| **Confusion matrix + FP/FN** | FP = irigasi tak perlu; FN = irigasi terlewat |
| **Breakdown sederhana vs kompleks** | Value tambah LLM di skenario kompleks |
| **Water saving simulasi 30 hari** | Volume air: jadwal tetap vs Rule-Multi vs AI Agent |
| **🆕 Routing Accuracy** | % query di-route ke agent yang benar (vs label `domain` di ground truth) |
| **🆕 Per-Agent Accuracy Breakdown** | Accuracy dipisah per specialist agent — identifikasi agent mana paling/kurang akurat |

### 10.4 Metrik Lengkap (DIPERKAYA)

| Metrik | Definisi/Pengukuran | Target |
|---|---|---|
| Decision Accuracy | % sesuai ground truth, + Wilson CI | Agent ≥85% kompleks |
| **🆕 Routing Accuracy** | % query di-route ke specialist yang benar | ≥90% |
| **🆕 Per-Agent Accuracy** | Accuracy breakdown per specialist agent | Dicatat |
| Tool-Calling Success Rate | Tool tepat DAN parameter tepat (dicek log) | ≥90% |
| Latency total | median & p90, **per komponen**: route/gather/analyze | sederhana ≤20 s; kompleks ≤45 s |
| **🆕 Routing Latency** | Waktu Router Agent menentukan domain (keyword vs LLM) | keyword <0.1s; LLM <5s |
| Explainability Score | Rata-rata kuesioner Lampiran A (Likert 1–5, ≥3 evaluator) | ≥3.5 |
| Human Agreement Rate | % approve (termasuk modify) dari evaluator manusia | ≥80% |
| Override Rate | % reject/modify | Dicatat |
| Water Saving | Simulasi 30 hari vs jadwal tetap | Dicatat |
| Knowledge Relevance | Relevansi cuplikan KB (Likert 1–5, demo) | ≥3.5 |

Catatan hardware pengukuran latensi wajib dicatat (CPU/GPU, RAM) karena qwen2.5:3b di CPU-only ≈ 5–15 s/call.

### 10.5 Evaluator & Instrumen (TIDAK BERUBAH)
- 3–5 evaluator, kuesioner Likert terlampir (Lampiran A)
- Cek inter-rater: laporkan rentang skor
- Evaluasi HITL dilakukan **melalui dashboard**

---

## 11. Struktur File Proyek (REVISI — Per-Agent)

```
PROJECT MCP PERTANIAN/
├── docs/                              # Dokumen diskusi 1–17 (semua masuk sini)
├── scripts/
│   ├── seed_database.py               # init SQLite + 3 zona demo (padi/jagung/sayuran)
│   └── ingest_knowledge.py            # parse kb/*.txt → SQLite FTS5 (+ sinonim)
├── src/
│   ├── __init__.py
│   ├── config.py                      # baca .env (model, koordinat, path, threshold)
│   ├── mcp_server/
│   │   ├── server.py                  # FastMCP, register 9 tools, transport stdio
│   │   ├── data_tools.py              # 6 data tools
│   │   ├── knowledge_tools.py         # 3 knowledge tools (FTS5 + sinonim)
│   │   ├── water_balance.py           # Hargreaves + bucket + Kc/Ks (param §8.2)
│   │   ├── nasa_power.py              # client API + cache + fallback sintetis
│   │   └── database.py                # koneksi & helper SQLite
│   ├── agent/
│   │   ├── state.py                   # AgriState TypedDict (shared oleh semua agent)
│   │   ├── parent_graph.py            # Parent StateGraph — routing + HITL + act
│   │   ├── router/
│   │   │   ├── __init__.py
│   │   │   ├── node.py                # router_agent node: keyword → LLM fallback
│   │   │   ├── keywords.py            # ROUTING_KEYWORDS dictionary
│   │   │   └── prompts.py             # prompt klasifikasi domain
│   │   ├── irrigation/
│   │   │   ├── __init__.py
│   │   │   ├── graph.py               # Sub-graph: gather → tools loop → analyze
│   │   │   └── prompts.py             # system prompt irigasi
│   │   ├── disease/
│   │   │   ├── __init__.py
│   │   │   ├── graph.py               # Sub-graph: gather → tools loop → analyze
│   │   │   └── prompts.py             # system prompt penyakit
│   │   ├── fertilizer/
│   │   │   ├── __init__.py
│   │   │   ├── graph.py               # Sub-graph: gather → tools loop → analyze
│   │   │   └── prompts.py             # system prompt pemupukan
│   │   ├── general/
│   │   │   ├── __init__.py
│   │   │   ├── graph.py               # Sub-graph: gather → tools loop → analyze
│   │   │   └── prompts.py             # system prompt umum
│   │   └── shared/
│   │       ├── __init__.py
│   │       ├── human_review.py        # HITL interrupt() node (shared)
│   │       ├── act.py                 # Execute/Skip node (shared)
│   │       └── subgraph_factory.py    # Factory function untuk build sub-graph
│   │                                  # (menghindari duplikasi kode gather+tools+analyze)
│   ├── baseline/
│   │   └── rule_agent.py              # RuleSimple + RuleMulti
│   ├── api/
│   │   └── main.py                    # FastAPI: /api/query, /api/approve(resume),
│   │                                  # /api/zones, /api/history/{zone}
│   ├── evaluation/
│   │   ├── scenarios.py               # 36+10 skenario + ground truth + domain label
│   │   ├── mock_injector.py           # injeksi kondisi deterministik per skenario
│   │   ├── evaluator.py               # jalankan 3 sistem + statistik + routing accuracy
│   │   └── results/                   # CSV/JSON output
│   └── tracer.py                      # logging tool-call & latency per agent per komponen
├── frontend/
│   ├── index.html                     # + tombol [Setuju][Ubah][Tolak] + indikator agent
│   ├── style.css
│   └── app.js
├── tests/
│   ├── test_water_balance.py          # ET₀ Hargreaves vs contoh FAO 56
│   ├── test_tools_smoke.py            # 9 tools return valid JSON
│   ├── test_baseline.py
│   ├── test_router.py                 # 🆕 Test routing keyword + LLM fallback
│   ├── test_irrigation_agent.py       # 🆕 Test sub-graph irigasi
│   ├── test_disease_agent.py          # 🆕 Test sub-graph penyakit
│   └── test_fertilizer_agent.py       # 🆕 Test sub-graph pemupukan
├── data/
│   ├── nasa_power/                    # cache JSON
│   ├── knowledge_base/                # 8 dokumen demo .txt
│   └── database.db                    # dibuat oleh seed_database.py
├── .env.example                       # konfigurasi terpusat + ROUTER_CONFIDENCE_THRESHOLD
├── .gitignore
├── requirements.txt                   # HASIL pip freeze (exact pins)
└── README.md
```

### Catatan penting tentang `subgraph_factory.py`

Keempat specialist agent (irrigation, disease, fertilizer, general) memiliki **pola sub-graph yang identik**: `gather → tools → analyze`. Perbedaannya hanya pada:
1. Tool subset yang di-bind
2. System prompt

Untuk menghindari duplikasi kode, `subgraph_factory.py` menyediakan factory function:

```python
def build_specialist_subgraph(
    tools: list,
    gather_prompt: str,
    analyze_prompt: str,
    max_iterations: int = 5,
) -> CompiledGraph:
    """Factory yang membangun sub-graph specialist agent.

    Pola: gather (LLM + tools) → ToolNode loop → analyze (LLM reasoning)
    Setiap specialist hanya perlu menyediakan tools dan prompts-nya.
    """
    sg = StateGraph(AgriState)

    llm_with_tools = llm.bind_tools(tools)

    sg.add_node("gather", create_gather_node(llm_with_tools, gather_prompt))
    sg.add_node("tools", ToolNode(tools))
    sg.add_node("analyze", create_analyze_node(llm, analyze_prompt))

    sg.add_edge(START, "gather")
    sg.add_conditional_edges("gather", should_continue_tools, {
        "tools": "tools",
        "analyze": "analyze",
    })
    sg.add_edge("tools", "gather")
    sg.add_edge("analyze", END)

    return sg.compile()
```

Maka setiap specialist cukup memanggil:
```python
# irrigation/graph.py
irrigation_subgraph = build_specialist_subgraph(
    tools=IRRIGATION_TOOLS,
    gather_prompt=IRRIGATION_GATHER_PROMPT,
    analyze_prompt=IRRIGATION_ANALYZE_PROMPT,
)
```

---

## 12. Timeline Revisi (disesuaikan untuk multi-agent)

| Minggu | Aktivitas | Output | Δ dari dok 16 |
|---|---|---|---|
| 1–2 | Environment (venv, Ollama, pin versi) + tarik data NASA POWER 1 tahun + susun 8 dokumen KB | Env stabil, cache cuaca, KB | — |
| 3–4 | MCP data tools + Water Balance + **tests numerik** | 6 tools lolos smoke test | — |
| 5 | Knowledge tools + ingest FTS5 | 3 tools berfungsi | — |
| 6 | **Router Agent** (keyword + LLM fallback) + `subgraph_factory.py` + `test_router.py` | Router lolos test | 🆕 Dedicated week |
| 7 | **4 Specialist sub-graphs** (irrigation, disease, fertilizer, general) + parent graph assembly | Multi-agent end-to-end via CLI | Restructured |
| 8 | **HITL interrupt/resume** di parent graph + test per-agent | HITL berfungsi | Restructured |
| 9 | Baseline Rule-Simple/Multi + **mulai frontend** (+ indikator agent aktif) | Baseline siap, UI dasar | — |
| 10 | Frontend + FastAPI selesai; evaluasi otomatis 36 skenario **+ routing accuracy** | Demo visual; hasil otomatis v1 | 🆕 routing eval |
| 11 | **Evaluasi manusia via dashboard** + validasi ground truth | Data agreement/explainability | — |
| 12 | Analisis statistik (McNemar, CI, water saving, **per-agent breakdown**) + perbaikan bug | Bab hasil siap | 🆕 per-agent stats |
| 13–16 | Penulisan skripsi | Draft → sidang | — |

> [!NOTE]
> Timeline tetap 16 minggu. Reorganisasi minggu 6–8: Router Agent dan sub-graph factory dibangun terlebih dahulu (minggu 6), lalu specialist agents di-assemble (minggu 7), dan HITL diintegrasikan (minggu 8). Ini lebih terstruktur dibanding dokumen 16 yang mencampur semua di minggu 6–7.

---

## 13. Pertanyaan untuk Dosen Pembimbing (Revisi)

**Judul & Lingkup:**
1. Apakah judul masih sesuai dengan arsitektur multi-agent, atau perlu penyesuaian kata?
2. Apakah **5 agent (1 router + 4 specialist)** dianggap cukup untuk mendemonstrasikan pola multi-agent?

**Arsitektur (baru):**
3. Apakah pembagian domain (irigasi, penyakit, pemupukan, umum) sudah tepat untuk konteks pertanian?
4. Apakah perlu ditambah domain lain (misal: pasca-panen)?
5. Apakah pola **Router + Specialist** sudah cukup kontribusinya, atau perlu ditambah interaksi antar-agent?

**Metodologi:**
6. Apakah prosedur ground truth dengan **validasi 1 validator eksternal** cukup?
7. Apakah **routing accuracy** sebagai metrik tambahan menambah nilai penelitian?
8. Apakah n=36 skenario + McNemar test dapat diterima untuk klaim signifikansi?

---

## 14. Risiko & Mitigasi (DIPERLUAS)

| Risiko | Severity | Mitigasi |
|---|---|---|
| LangGraph breaking changes | 🟡 | Pin exact (pip freeze); upgrade butuh test lulus |
| **Misrouting oleh Router Agent** | 🟡 | **BARU**: Hybrid keyword pre-filter menangani mayoritas kasus; LLM hanya untuk ambigu; fallback ke General Agent; ukur routing accuracy terpisah |
| **Model 3B kurang cakap sebagai router** | 🟡 | **BARU**: Keyword-first approach meminimalkan ketergantungan pada LLM untuk routing; hanya ~20-30% query diestimasi butuh LLM routing |
| **Latensi bertambah karena 2-step (router→specialist)** | 🟡 | **BARU**: Router keyword <0.1s; overhead minimal vs single-agent; LLM routing hanya jika ambigu (~5s) |
| Misclassification oleh model 3B (di specialist) | 🟡 | Specialist prompt lebih fokus → akurasi lebih tinggi; fallback ke General Agent |
| Latency tinggi di CPU-only | 🟡 | Default 3B; ukur per komponen per agent; target diferensial; catat spek hardware |
| Scope creep knowledge tools | 🔴 | Tetap: 8 dokumen, 3 tools, evaluasi demo |
| Stdio MCP quirks Windows | 🟡 | Tanpa print stdout; `python -u`; log ke stderr |
| FTS5 recall rendah (bahasa ID) | 🟡 | Kamus sinonim + fallback LIKE; deklarasi limitasi |
| NASA POWER delay/offline | 🟢 | Cache + fallback sintetis terdeklarasi |
| Validator ground truth sulit didapat | 🟡 | Ajukan awal ke dosen/agronom |
| **Duplikasi kode antar sub-graph** | 🟡 | **BARU**: `subgraph_factory.py` menjadi single source of truth untuk pola sub-graph |
| Pertanyaan "mana kontribusi Anda?" | 🟡 | Jawab pakai framing kontribusi §15 |

---

## 15. Kontribusi Skripsi (DIPERKUAT)

> Prinsip: **pakai library ≠ kontribusi**. Custom StateGraph adalah *implementasi*, bukan kontribusi tersendiri.

1. **Dataset skenario uji** — 36 skenario irigasi ber-ground-truth dengan sitasi agronomis + label domain + lembar validasi pakar; dapat digunakan ulang peneliti lain
2. **Analisis empiris komparatif** — Rule-Simple vs Rule-Multi vs Multi-Agent LLM pada gradasi kompleksitas, dengan uji statistik; mengidentifikasi **kapan** LLM bernilai tambah
3. **🆕 Pola arsitektur multi-agent domain spesialisasi untuk pertanian** — Router Agent + Specialist Agents yang masing-masing memiliki prompt dan tool subset tersendiri, terhubung ke data sources melalui MCP. Kontribusi ini lebih kuat dari single-agent karena mendemonstrasikan:
   - Dekomposisi masalah pertanian ke domain spesialisasi (irigasi, penyakit, pemupukan)
   - Pola supervisor/router untuk delegasi otomatis
   - Tool isolation per domain (mengurangi hallucinated tool-calls)
   - Human-in-the-Loop tiga-opsi di layer supervisor
4. **Instrumen evaluasi explainability + HITL + routing accuracy** (kuesioner tervalidasi isi + metrik routing) yang dapat diadopsi penelitian sejenis

---

## Lampiran A — Draft Kuesioner Evaluator (Likert 1–5)

(TIDAK BERUBAH dari dokumen 16)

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

Plus keputusan terstruktur: `[Setuju] [Setuju-dengan-perubahan] [Tolak]` + kolom alasan bebas.

## Lampiran B — Contoh Skenario Terisi (+ domain label)

| ID | Kategori | Domain | Narasi | Ground truth | Sumber |
|---|---|---|---|---|---|
| S-01 | sederhana | irrigation | Moisture 18%, hujan probabilitas 10%, fase vegetatif padi | SIRAM 30 menit | FAO 56 (p≈0.5, Ks<1) |
| S-02 | sederhana | irrigation | Moisture 55%, disiram 2 jam lalu | JANGAN | interval minimum irigasi |
| S-03 | sederhana | irrigation | Moisture 25%, hujan probabilitas 85% dalam 3 jam | TUNDA | konservasi air |
| C-07 | kompleks | irrigation | Moisture 34%, hujan 55%, generatif jagung, disiram semalam | TUNDA (monitor) | FAO 56 Tab.22 |
| C-12 | kompleks | irrigation | Moisture 28%, hujan 40%, suhu 33°C, RH 45%, vegetatif awal jagung | SIRAM | Kc awal rendah tapi Ks stres |
| K-01 | knowledge | disease | Daun padi bercak coklat, ujung mengering, fase vegetatif | DIAGNOSIS: Blast | Referensi penyakit padi |
| K-02 | knowledge | fertilizer | Jagung umur 30 hari, kapan pemupukan susulan? | PUPUK urea 150 kg/ha | Pedoman pemupukan jagung |

## Lampiran C — Perbandingan Single-Agent vs Multi-Agent (BARU)

Tabel ini merangkum perbandingan arsitektur untuk referensi sidang:

| Aspek | Single-Agent (Dok 16) | Multi-Agent (Dok 17) |
|---|---|---|
| **Jumlah LLM** | 1 (qwen2.5:3b) | 1 (qwen2.5:3b) — **model yang sama** |
| **Jumlah graph** | 1 monolitik | 1 parent + 4 sub-graph |
| **System prompt** | 1 prompt besar, multi-purpose | 5 prompt terfokus per domain |
| **Tool visibility per query** | 3–9 tools (setelah filter) | 3–6 tools (fixed per specialist) |
| **Routing** | Internal node (classify) | Agent tersendiri (Router) |
| **HITL** | Node internal | Shared node di parent graph |
| **Test isolation** | Sulit — harus jalankan seluruh graph | Mudah — test per sub-graph |
| **Extensibility** | Tambah domain = ubah prompt & filter | Tambah domain = tambah folder agent baru |
| **Latensi overhead** | — | +<0.1s (keyword) atau +~5s (LLM) untuk routing |
| **Metrik evaluasi** | 8 metrik | 11 metrik (+routing accuracy, per-agent accuracy, routing latency) |
| **Kontribusi skripsi** | Pola integrasi MCP | **Pola multi-agent domain spesialisasi** (lebih kuat) |
