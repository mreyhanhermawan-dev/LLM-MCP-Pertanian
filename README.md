# 🌾 AI Agent Pertanian Cerdas

**Rancang Bangun AI Agent Berbasis Large Language Model dengan LangGraph dan Model Context Protocol untuk Sistem Asisten Pertanian Cerdas**

Implementasi sesuai `docs/16 implementation_plan REVISED.md` (revisi dari dokumen 15 dengan 19 perbaikan kritik).

## Arsitektur

```
Frontend (HTML/CSS/JS vanilla)
    │ HTTP
FastAPI (src/api/main.py)  ←→  LangGraph StateGraph + HITL interrupt()
    │ langchain-mcp-adapters (stdio)
MCP Server FastMCP (src/mcp_server/server.py) — 9 tools
    │
NASA POWER API · Water Balance Model (Hargreaves/FAO56) · SQLite + FTS5
```

Alur agent: **classify hybrid → gather (LLM dynamic tool-calling, maks 5 ronde) → analyze → ⏸ human review [Setuju/Ubah/Tolak] → execute/skip**

## Prasyarat

- Python 3.12+ (dibuat & diuji di 3.12.10)
- Ollama (`winget install Ollama.Ollama` / https://ollama.com)

## Setup

```powershell
# 1. Environment
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt   # versi ter-pin exact

# 2. Model LLM lokal (~1.9 GB)
ollama pull qwen2.5:3b

# 3. Konfigurasi (opsional — default sudah terisi Jatinangor)
Copy-Item .env.example .env

# 4. Data demo: database SQLite + knowledge base FTS5
.venv\Scripts\python scripts\seed_database.py
.venv\Scripts\python scripts\ingest_knowledge.py
```

> Catatan: jika `ollama pull` gagal dengan DNS error `r2.cloudflarestorage.com`,
> jaringan Anda memblokir storage Ollama — gunakan jaringan/VPN lain.

## Menjalankan

```powershell
# Server API + dashboard (satu proses)
.venv\Scripts\python -m uvicorn src.api.main:app --port 8000
# buka http://127.0.0.1:8000
```

Contoh pertanyaan untuk dashboard:

| Pertanyaan | Jalur agent |
|---|---|
| "Zona 1 perlu disiram?" | irigasi → moisture/cuaca/hujan/riwayat → rekomendasi + **pause HITL** |
| "Daun padi ada bercak coklat berbentuk mata, kenapa?" | penyakit → knowledge tools → diagnosis dari dokumen |
| "Kapan pupuk urea untuk jagung fase vegetatif?" | pemupukan → fertilizer guide |

Tombol **[Setuju] [Ubah Durasi] [Tolak]** melanjutkan graph via `Command(resume=...)`.

### Evaluasi komparatif

```powershell
.venv\Scripts\python -m src.evaluation.evaluator            # baseline saja
.venv\Scripts\python -m src.evaluation.evaluator --agent    # + AI Agent
```

Output: `src/evaluation/results/eval_results.{json,csv}` — accuracy + Wilson CI,
McNemar exact test, FP/FN, latensi.

### Test

```powershell
.venv\Scripts\python -m pytest tests\ -q
```

32 test: Hargreaves vs nilai acuan FAO 56, smoke 9 tools, baseline,
dan **verifikasi penuh siklus HITL approve/modify/reject tanpa perlu model**
(`ScriptedLLM`).

## Struktur Proyek

```
docs/                    16 dokumen diskusi & rencana
scripts/                 seed_database.py · ingest_knowledge.py
src/
├── config.py            konfigurasi .env
├── mcp_server/          server.py (FastMCP) · data_tools.py (6) ·
│                        knowledge_tools.py (3) · water_balance.py ·
│                        nasa_power.py · database.py · knowledge.py
├── agent/               graph.py · nodes.py · state.py · prompts.py
├── baseline/rule_agent.py   Rule-Simple & Rule-Multi
├── api/main.py          FastAPI + resume HITL
├── evaluation/          scenarios.py (36+10 skenario bersitasi FAO/Kementan)
│                        mock_injector.py · evaluator.py · results/
└── tracer.py            (rencana; log tool-call kini via tool_call_log state)
frontend/                dashboard HITL
data/                    database.db · knowledge_base/*.txt · nasa_power/cache
tests/                   pytest
```

## Keputusan Desain Penting (untuk sidang)

1. **Soil moisture = ESTIMASI simulasi** (water balance bucket + Hargreaves,
   parameter FAO 56), bukan sensor fisik — dideklarasikan sebagai limitasi.
2. **Cuaca = historis NASA POWER** dengan delay ±7 hari + cache lokal +
   fallback sintetis deterministik; `predict_rain` = klimatologi bulanan +
   persistence (bobot 0.7/0.3).
3. **`execute_irrigation` = SIMULASI** berlog ke SQLite; hanya bisa dipanggil
   node `act` SETELAH persetujuan manusia — LLM tidak pernah punya akses
   langsung ke tool eksekusi.
4. **Ground truth skenario bersitasi** (FAO I&D Paper 56, pedoman PU) dan
   wajib divalidasi validator eksternal sebelum dipakai bab hasil.
5. **Rule-Multi mengodekan pedoman yang sama** dengan ground truth sehingga
   akurasinya tinggi by-design; diferensiator LLM yang dievaluasi:
   explainability (kuesioner Lampiran A doc 16), interaksi natural, dan
   generalisasi knowledge retrieval.

## Troubleshooting

| Gejala | Solusi |
|---|---|
| `tools MCP hilang` saat start | jalankan ulang seed; pastikan tidak ada print() baru di mcp_server |
| Jawaban LLM `TIDAK_TERPARSE` | turunkan suhu (AGENT_TEMPERATURE=0) atau naikkan model ke 7b |
| NASA POWER timeout | otomatis fallback sintetis (kolom `source` menandai asal data) |
