# LangGraph + MCP — Analisis Lanjutan dari Dokumen 10

> **Konteks:** Dokumen 10 membahas MCP vs LangChain (framework). Dokumen ini membahas **LangGraph** secara spesifik, yang merupakan hal yang **berbeda** dari LangChain biasa.

---

## 1. Apa Itu LangGraph? (Bukan LangChain!)

> [!IMPORTANT]
> **LangGraph ≠ LangChain.** Ini dua hal yang berbeda walaupun dari pembuat yang sama (LangChain Inc).

| Aspek | LangChain (AgentExecutor) | LangGraph |
|---|---|---|
| **Apa** | Framework agent dengan loop tersembunyi | **Orchestration runtime** berbasis graph |
| **Kontrol** | Black-box (loop otomatis) | Transparan (Anda desain graph-nya) |
| **Alur** | Linear / fixed loop | **Bebas** (cycles, branching, conditional) |
| **State** | Stateless / manual | **Stateful** (shared state object) |
| **Persistence** | Tidak ada | Native (checkpoint & resume) |
| **Debugging** | Sulit (internal tersembunyi) | Mudah (time-travel debugging) |
| **Status 2026** | ⚠️ **DEPRECATED** | ✅ **Standard baru** untuk agent |

### Konsep Kunci LangGraph

LangGraph mendefinisikan agent sebagai **State Graph** (graf berarah):

```
┌─────────────────────────────────────────────────────────────┐
│                    LANGGRAPH STATE GRAPH                     │
│                                                             │
│   ┌──────────┐    ┌──────────────┐    ┌──────────────────┐  │
│   │  START   │───►│  LLM Node    │───►│  Tool Node       │  │
│   │          │    │  (reasoning) │    │  (execute tools)  │  │
│   └──────────┘    └──────┬───────┘    └────────┬─────────┘  │
│                          │                      │            │
│                          │    ┌─────────────┐   │            │
│                          │◄───│  Conditional │◄──┘            │
│                          │    │  Edge       │               │
│                          │    │  (tool_call │               │
│                          │    │   or END?)  │               │
│                          │    └──────┬──────┘               │
│                          │           │                      │
│                          │           ▼                      │
│                          │    ┌──────────┐                  │
│                          │    │   END    │                  │
│                          │    └──────────┘                  │
│                          │                                  │
│   ┌──────────────────────────────────────────────────────┐  │
│   │  STATE (shared across all nodes):                    │  │
│   │  • messages: list of chat messages                   │  │
│   │  • sensor_data: dict (custom state)                  │  │
│   │  • decision_history: list (custom state)             │  │
│   └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

**Poin penting:**
- **Node** = unit kerja (panggil LLM, panggil tool, proses data)
- **Edge** = transisi antar node (bisa conditional)
- **State** = data yang dibagikan antar semua node
- **Cycles** = agent bisa **loop kembali** ke node sebelumnya (misal: gagal → retry)

---

## 2. Bagaimana LangGraph Berbeda dari Kode Python Buatan Sendiri?

Dalam arsitektur Anda sekarang (dokumen 9), Anda punya agent loop buatan sendiri:

```python
# Arsitektur SEKARANG: Agent loop manual
while True:
    # 1. Kirim pesan + tool descriptions ke LLM
    response = ollama.chat(messages=messages, tools=tools)
    
    # 2. Cek apakah LLM mau panggil tool
    if response.tool_calls:
        for tool_call in response.tool_calls:
            # 3. Panggil MCP tool
            result = mcp_client.call_tool(tool_call.name, tool_call.args)
            messages.append(tool_result_message(result))
    else:
        # 4. LLM selesai reasoning
        print(response.content)
        break
```

Dengan **LangGraph**, hal yang sama diekspresikan sebagai **graph**:

```python
# Arsitektur LANGGRAPH: Agent sebagai graph
from langgraph.prebuilt import create_react_agent
from langchain_ollama import ChatOllama
from langchain_mcp_adapters.client import MultiServerMCPClient

llm = ChatOllama(model="qwen2.5:7b")

async with MultiServerMCPClient({
    "irrigation_server": {
        "command": "python",
        "args": ["-u", "mcp_server.py"],
        "transport": "stdio"
    }
}) as client:
    tools = await client.get_tools()
    agent = create_react_agent(model=llm, tools=tools)
    
    result = await agent.ainvoke({
        "messages": [("user", "Cek apakah zona 1 perlu disiram")]
    })
```

### Perbandingan Langsung

| Aspek | Agent Loop Manual (Sekarang) | LangGraph |
|---|---|---|
| **Siapa kontrol loop?** | Anda (while loop + if/else) | LangGraph (graph traversal) |
| **Siapa parse tool calls?** | Anda (parsing JSON manual) | LangGraph otomatis |
| **State management** | Anda (list messages manual) | LangGraph (StateGraph) |
| **Error handling** | Anda tulis sendiri | LangGraph built-in (retry, fallback) |
| **Berapa baris kode?** | ~100-200 baris | ~15-30 baris |
| **Pemahaman mendalam?** | ✅ Sangat paham karena bikin sendiri | ⚠️ Kurang paham internal |

---

## 3. LangGraph + MCP — Arsitektur Gabungan

Jika Anda menggunakan LangGraph + MCP, arsitekturnya menjadi:

```
┌──────────────────────────────────────────────────────────────┐
│              AI AGENT (LangGraph + Python)                    │
│                                                              │
│   ┌──────────────────────────────────────────────────────┐   │
│   │         LANGGRAPH ORCHESTRATION LAYER                │   │
│   │                                                      │   │
│   │   ┌────────────┐    ┌────────────────────────────┐   │   │
│   │   │  LLM Node  │    │      Tool Node             │   │   │
│   │   │  (Ollama)  │◄──►│  (via langchain-mcp-adapters│  │   │
│   │   │  Qwen2.5   │    │   → MCP Client)            │   │   │
│   │   └────────────┘    └──────────┬─────────────────┘   │   │
│   │                                │                      │   │
│   │   State: messages, sensor_data, decisions             │   │
│   └────────────────────────────────┼──────────────────────┘   │
│                                    │                          │
│   langchain-mcp-adapters           │ (bridge/adapter)         │
│   ┌────────────────────────────────┼──────────────────────┐   │
│   │  MultiServerMCPClient          │                      │   │
│   │  • load_mcp_tools()           │                      │   │
│   │  • Convert MCP tools → LangChain BaseTool            │   │
│   └────────────────────────────────┼──────────────────────┘   │
└────────────────────────────────────┼──────────────────────────┘
                                     │ MCP Protocol
                                     │ (JSON-RPC 2.0)
┌────────────────────────────────────┼──────────────────────────┐
│                    MCP SERVER (Python - FastMCP)               │
│                                                              │
│   Tools yang tersedia:                                        │
│   ├── get_soil_moisture(zone)                                │
│   ├── get_weather(location)                                  │
│   ├── predict_rain(hours_ahead)                              │
│   ├── get_irrigation_history(zone, days)                     │
│   ├── get_crop_info(zone)                                    │
│   └── execute_irrigation(zone, duration_minutes)             │
│                                                              │
│   Data Sources:                                              │
│   ├── NASA POWER API                                         │
│   ├── Water Balance Model                                    │
│   └── SQLite Database                                        │
└──────────────────────────────────────────────────────────────┘
```

### Lapisan Arsitektur (Diperbarui)

```
┌────────────────────────────────────────────────────────────┐
│                 ARSITEKTUR AI AGENT (Revisi)                │
│                                                            │
│  LAPISAN 4: ORCHESTRATION (cara atur alur agent)           │
│  → LangGraph   ← graph-based agent orchestration           │
│  → (menggantikan agent loop manual)                        │
│                                                            │
│  LAPISAN 3: FRAMEWORK (komponen siap pakai)                │
│  → LangChain Core  ← BaseTool, ChatModel, dll             │
│  → langchain-mcp-adapters  ← bridge MCP ↔ LangChain       │
│                                                            │
│  LAPISAN 2: PROTOKOL (cara akses tools)                    │
│  → MCP (Model Context Protocol)  ← TETAP ADA              │
│                                                            │
│  LAPISAN 1: DATA & TOOLS                                   │
│  → Sensor data, forecast, database                         │
└────────────────────────────────────────────────────────────┘
```

> [!IMPORTANT]  
> **MCP TETAP ADA** dalam arsitektur ini. LangGraph hanya menggantikan "agent loop manual" di lapisan atas. MCP tetap menjadi protokol komunikasi antara agent dan tools.

---

## 4. Contoh Kode Lengkap: LangGraph + MCP untuk Irigasi

### MCP Server (Tetap Sama)

```python
# mcp_server.py — TIDAK BERUBAH dari arsitektur sekarang
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("IrigasiCerdas")

@mcp.tool()
async def get_soil_moisture(zone: int) -> str:
    """Mendapatkan kelembaban tanah di zona tertentu."""
    # ... logika water balance model ...
    return f"Kelembaban tanah zona {zone}: 25%"

@mcp.tool()
async def predict_rain(hours_ahead: int) -> str:
    """Memprediksi probabilitas hujan dalam N jam ke depan."""
    # ... logika prediksi dari NASA POWER ...
    return f"Probabilitas hujan dalam {hours_ahead} jam: 80%"

@mcp.tool()
async def get_crop_info(zone: int) -> str:
    """Mendapatkan informasi tanaman di zona tertentu."""
    return f"Zona {zone}: Padi, fase vegetatif, kebutuhan air 5mm/hari"

@mcp.tool()
async def execute_irrigation(zone: int, duration_minutes: int) -> str:
    """Menjalankan irigasi di zona tertentu."""
    return f"Irigasi zona {zone} selama {duration_minutes} menit — BERHASIL"

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### Agent dengan LangGraph (Opsi C: create_react_agent)

```python
# agent_langgraph.py — menggunakan LangGraph prebuilt
import asyncio
from langchain_ollama import ChatOllama
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

SYSTEM_PROMPT = """Anda adalah AI Agent Irigasi Cerdas.
Tugas Anda: menganalisis kondisi lahan dan memberikan rekomendasi irigasi.

Langkah-langkah:
1. Cek kelembaban tanah di zona yang ditanya
2. Cek prediksi cuaca/hujan
3. Cek informasi tanaman
4. Berikan rekomendasi: SIRAM atau JANGAN SIRAM
5. Berikan PENJELASAN lengkap mengapa

Selalu gunakan tools yang tersedia untuk mengambil data sebelum memberi keputusan.
"""

async def run_irrigation_agent(query: str):
    llm = ChatOllama(model="qwen2.5:7b", temperature=0)
    
    async with MultiServerMCPClient({
        "irrigation": {
            "command": "python",
            "args": ["-u", "mcp_server.py"],
            "transport": "stdio"
        }
    }) as client:
        tools = await client.get_tools()
        agent = create_react_agent(
            model=llm,
            tools=tools,
            prompt=SYSTEM_PROMPT
        )
        
        result = await agent.ainvoke({
            "messages": [("user", query)]
        })
        
        for msg in result["messages"]:
            print(f"[{msg.type}] {msg.content}")
        
        return result

asyncio.run(run_irrigation_agent(
    "Cek apakah zona 1 perlu disiram hari ini"
))
```

### Perbandingan Baris Kode

| Komponen | Agent Loop Manual | LangGraph |
|---|---|---|
| Agent logic | ~150 baris | ~40 baris |
| MCP Server | ~100 baris | ~100 baris (SAMA) |
| Tool parsing | ~50 baris (manual) | 0 baris (otomatis) |
| Error handling | ~30 baris | Built-in |
| **Total** | **~330 baris** | **~140 baris** |

---

## 5. Dampak ke Skripsi Jika Menggunakan LangGraph

### 🟢 Apa yang TETAP (Keunggulan Tidak Hilang)

| Aspek | Status |
|---|---|
| **MCP sebagai novelty** | ✅ TETAP — MCP masih jadi protokol utama |
| **Judul skripsi** | ✅ TETAP — "...dengan Model Context Protocol..." |
| **MCP Server & Tools** | ✅ TETAP — tidak berubah sama sekali |
| **Kontribusi arsitektur** | ✅ TETAP — MCP untuk domain pertanian |
| **Perbandingan vs rule-based** | ✅ TETAP — metodologi sama |

### 🟡 Apa yang BERUBAH

| Aspek | Tanpa LangGraph | Dengan LangGraph |
|---|---|---|
| **Agent loop** | Buatan sendiri (while loop) | LangGraph graph |
| **Kompleksitas kode** | Lebih banyak, tapi Anda paham semua | Lebih sedikit, tapi pakai library |
| **Dependency** | `mcp`, `ollama` | `mcp`, `langchain-ollama`, `langgraph`, `langchain-mcp-adapters` |
| **Teknologi di judul** | MCP saja | Bisa tambah LangGraph |
| **Bab tinjauan pustaka** | MCP saja | MCP + LangGraph |

### 🔴 Risiko yang Muncul

| Risiko | Penjelasan |
|---|---|
| **Pertanyaan sidang** | "Kenapa pakai LangGraph? Apa bedanya kalau bikin sendiri?" — Anda harus bisa jawab |
| **Over-engineering** | Untuk 6 tools sederhana, LangGraph bisa dianggap berlebihan |
| **Dependency hell** | LangGraph + LangChain sering berubah API (breaking changes) |
| **Kontribusi melemah?** | Penguji mungkin bilang: "Anda cuma pakai `create_react_agent()`, mana kontribusi teknis?" |
| **Debugging** | Jika ada masalah, Anda harus debug di dalam framework yang tidak Anda tulis |

---

## 6. Kapan LangGraph Masuk Akal untuk Skripsi Ini?

### ✅ LangGraph Masuk Akal JIKA:

1. **Anda ingin workflow yang LEBIH KOMPLEKS dari ReAct sederhana:**
   ```
   Contoh workflow kompleks:
   
   User query
     ↓
   [Classify Query] → simple? → [Rule-Based Response]
     ↓ complex?
   [Gather Data] → panggil 3-4 MCP tools paralel
     ↓
   [Analyze] → LLM reasoning
     ↓
   [Human Approval?] → ya → [Execute Irrigation]
     ↓ tidak
   [Generate Report Only]
   ```
   
   Workflow seperti ini SULIT dibuat dengan while loop biasa, tapi NATURAL di LangGraph.

2. **Anda ingin fitur-fitur advanced:**
   - **Human-in-the-loop**: Agent berhenti, minta approval petani, lalu lanjut
   - **Parallel tool calls**: Panggil 3 MCP tools bersamaan
   - **Conditional branching**: Logika berbeda untuk skenario sederhana vs kompleks
   - **State persistence**: Agent bisa di-pause dan di-resume

3. **Dosen/pembimbing meminta Anda menggunakan framework yang established**

### ❌ LangGraph TIDAK Perlu JIKA:

1. **Workflow Anda sederhana** (observe → think → act → repeat) — while loop sudah cukup
2. **Anda ingin menunjukkan pemahaman mendalam** — bikin sendiri lebih mengesankan
3. **Anda tidak ingin tambah dependency** — LangGraph butuh 4+ library tambahan
4. **Hardware terbatas** — LangGraph + LangChain cukup berat di memory

---

## 7. Opsi Arsitektur (Diperluas dari Dokumen 10)

### Opsi A: MCP Saja (Agent Loop Manual) ← Arsitektur Sekarang

```
Kelebihan: Novelty kuat, pemahaman mendalam, dependency minimal
Kekurangan: Lebih banyak kode manual, rawan bug di loop
Rating Skripsi: ⭐⭐⭐⭐⭐
```

### Opsi B: LangChain + MCP (AgentExecutor) ← DEPRECATED, JANGAN PAKAI

```
Status: AgentExecutor sudah DEPRECATED per 2025
Jangan gunakan opsi ini — langsung outdated
Rating Skripsi: ⭐⭐ (deprecated technology)
```

### Opsi C: LangGraph + MCP (create_react_agent) ← Opsi Baru

```
Kelebihan: 
  - MCP tetap ada (novelty tetap)
  - LangGraph adalah standar baru (2025-2026)
  - Kode lebih ringkas
  - Fitur advanced tersedia (human-in-the-loop, state, dll)

Kekurangan:
  - Dependency banyak (langgraph, langchain-core, langchain-ollama, langchain-mcp-adapters)
  - Penguji bisa tanya: "Apa kontribusi Anda jika pakai framework?"
  - Harus paham LangGraph untuk menjawab pertanyaan sidang
  - Potensi breaking changes dari library

Rating Skripsi: ⭐⭐⭐⭐ (bagus jika digunakan dengan benar)
```

### Opsi D: LangGraph + MCP + Custom Graph ← TERBAIK untuk Gabungan

```
Kelebihan:
  - MCP tetap ada (novelty)
  - LangGraph sebagai orchestration, TAPI Anda DESAIN graph-nya sendiri
  - Bukan sekadar create_react_agent() — Anda buat StateGraph custom
  - Kontribusi: "Arsitektur graph-based agent untuk domain pertanian"
  - BARU: Bisa masuk judul → "...dengan LangGraph dan MCP..."

Kekurangan:
  - Paling kompleks untuk diimplementasi
  - Harus benar-benar paham LangGraph

Rating Skripsi: ⭐⭐⭐⭐⭐ (jika Anda punya waktu dan kemampuan)
```

---

## 8. Opsi D Lebih Detail: Custom LangGraph + MCP

Jika Anda memilih Opsi D, Anda tidak hanya menggunakan `create_react_agent()` (yang instan), tetapi **mendesain graph sendiri**:

```python
# custom_irrigation_graph.py — OPSI D: Custom StateGraph
from typing import TypedDict, Literal
from langgraph.graph import StateGraph, END
from langchain_ollama import ChatOllama
from langchain_mcp_adapters.client import MultiServerMCPClient

# 1. Definisikan State kustom
class IrrigationState(TypedDict):
    messages: list
    soil_moisture: float | None
    rain_probability: float | None
    crop_info: dict | None
    decision: str | None          # "SIRAM" atau "JANGAN SIRAM"
    explanation: str | None
    needs_human_approval: bool

# 2. Definisikan Nodes
async def gather_sensor_data(state: IrrigationState) -> IrrigationState:
    """Node 1: Kumpulkan data dari MCP tools secara paralel."""
    # Panggil get_soil_moisture, predict_rain, get_crop_info via MCP
    state["soil_moisture"] = 25.0   # dari MCP tool
    state["rain_probability"] = 80.0  # dari MCP tool
    state["crop_info"] = {"type": "padi", "phase": "vegetatif"}
    return state

async def analyze_with_llm(state: IrrigationState) -> IrrigationState:
    """Node 2: LLM menganalisis data dan membuat keputusan."""
    llm = ChatOllama(model="qwen2.5:7b")
    prompt = f"""
    Data sensor:
    - Kelembaban tanah: {state['soil_moisture']}%
    - Probabilitas hujan: {state['rain_probability']}%
    - Tanaman: {state['crop_info']}
    
    Berikan keputusan: SIRAM atau JANGAN SIRAM, beserta penjelasan.
    """
    response = await llm.ainvoke(prompt)
    state["decision"] = "JANGAN SIRAM"  # dari parsing LLM output
    state["explanation"] = response.content
    return state

def check_approval_needed(state: IrrigationState) -> Literal["execute", "report"]:
    """Conditional Edge: Apakah butuh approval manusia?"""
    if state["decision"] == "SIRAM":
        return "execute"  # Perlu konfirmasi sebelum siram
    return "report"       # Langsung beri laporan

async def execute_irrigation(state: IrrigationState) -> IrrigationState:
    """Node 3a: Eksekusi irigasi via MCP tool."""
    # Panggil execute_irrigation via MCP
    return state

async def generate_report(state: IrrigationState) -> IrrigationState:
    """Node 3b: Buat laporan tanpa eksekusi."""
    return state

# 3. Bangun Graph
graph = StateGraph(IrrigationState)

graph.add_node("gather_data", gather_sensor_data)
graph.add_node("analyze", analyze_with_llm)
graph.add_node("execute", execute_irrigation)
graph.add_node("report", generate_report)

graph.set_entry_point("gather_data")
graph.add_edge("gather_data", "analyze")
graph.add_conditional_edges("analyze", check_approval_needed)
graph.add_edge("execute", END)
graph.add_edge("report", END)

# 4. Compile dan jalankan
app = graph.compile()
```

### Visualisasi Graph Kustom

```
                    ┌──────────────┐
                    │    START     │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │ Gather Data  │  ← panggil 3 MCP tools
                    │ (paralel)    │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │  Analyze     │  ← LLM reasoning
                    │  (Ollama)    │
                    └──────┬───────┘
                           │
                    ┌──────┴───────┐
                    │  Conditional │
                    │  Edge        │
                    └──┬───────┬───┘
           SIRAM ──────┘       └────── JANGAN SIRAM
                    │                      │
                    ▼                      ▼
            ┌──────────────┐      ┌──────────────┐
            │   Execute    │      │  Generate    │
            │  Irrigation  │      │  Report      │
            │  (MCP tool)  │      │              │
            └──────┬───────┘      └──────┬───────┘
                   │                      │
                   ▼                      ▼
            ┌──────────────┐      ┌──────────────┐
            │     END      │      │     END      │
            └──────────────┘      └──────────────┘
```

**Ini jauh lebih menarik** daripada `create_react_agent()` karena:
- Anda **mendesain arsitektur graph sendiri** (kontribusi)
- Graph-nya bisa **divisualisasikan** di skripsi (menarik secara visual)
- Ada **conditional logic** yang jelas (bukan black-box)
- MCP **tetap** digunakan untuk tool access

---

## 9. Dampak ke Judul Skripsi

### Jika Opsi A (Tetap MCP Saja — Sekarang)
> **"Rancang Bangun AI Agent Berbasis Large Language Model dengan Model Context Protocol untuk Sistem Rekomendasi Irigasi Cerdas"**

### Jika Opsi C/D (LangGraph + MCP)
> **"Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph dan Model Context Protocol untuk Sistem Rekomendasi Irigasi Cerdas"**

| Aspek | Judul A (MCP saja) | Judul C/D (LangGraph + MCP) |
|---|---|---|
| **Keyword trending** | MCP ✅ | MCP ✅ + LangGraph ✅ |
| **Novelty** | MCP jarang di Indonesia | LangGraph + MCP SANGAT jarang |
| **Kompleksitas** | Moderate | Tinggi |
| **Pertanyaan sidang** | "Apa itu MCP?" | "Apa itu MCP?" + "Apa itu LangGraph?" + "Kenapa digabung?" |
| **Risiko** | Rendah | Sedang (harus paham 2 teknologi) |

---

## 10. Rekomendasi Final

### Skenario 1: Anda Punya Waktu Cukup & Ingin Tantangan → Opsi D ⭐⭐⭐⭐⭐

- Gunakan **LangGraph + MCP** dengan **custom StateGraph** (bukan `create_react_agent()`)
- Judul menjadi lebih kuat dengan 2 teknologi trending
- **Kontribusi**: arsitektur graph-based agent + MCP untuk pertanian
- **PENTING**: Jangan pakai `create_react_agent()` saja — desain graph sendiri agar ada kontribusi

### Skenario 2: Anda Ingin Fokus & Tidak Mau Risiko → Opsi A ⭐⭐⭐⭐⭐

- **Tetap** dengan arsitektur sekarang (MCP + agent loop manual)
- Novelty sudah kuat dari MCP saja
- Lebih sedikit dependency, lebih sedikit risiko breaking changes
- Anda **benar-benar paham** semua komponen (nilai plus di sidang)

### ❌ Jangan Lakukan

- **Jangan pakai LangGraph hanya untuk `create_react_agent()`** — itu sama saja menambah dependency tanpa kontribusi
- **Jangan pakai LangChain AgentExecutor** — sudah deprecated
- **Jangan ganti MCP dengan LangGraph** — mereka bukan pengganti (beda lapisan)

---

## 11. Tabel Keputusan Cepat

| Pertanyaan | Jawaban → Aksi |
|---|---|
| Apakah Anda ingin workflow lebih dari sekadar loop sederhana? | Ya → Pertimbangkan LangGraph (Opsi D) |
| Apakah Anda punya waktu lebih untuk belajar LangGraph? | Ya → Opsi D; Tidak → Opsi A |
| Apakah dosen menyarankan pakai framework? | Ya → Opsi C/D; Tidak → Opsi A |
| Apakah Anda ingin human-in-the-loop di agent? | Ya → LangGraph (native support) |
| Apakah Anda ingin minimize dependency? | Ya → Opsi A |
| Apakah Anda yakin bisa jelaskan LangGraph di sidang? | Ya → Opsi D; Tidak → Opsi A |

---

> [!TIP]
> **Kesimpulan:** LangGraph adalah **upgrade yang valid** dari arsitektur Anda sekarang, BUKAN pengganti MCP. Jika Anda memilih LangGraph, pastikan Anda **mendesain custom graph** (bukan sekadar pakai fungsi instan) agar kontribusi skripsi tetap kuat. Tapi jika Anda tidak yakin, **arsitektur sekarang (MCP + agent loop manual) sudah sangat baik** dan tidak perlu ditambah.
