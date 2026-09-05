# Saran & Rekomendasi Tambahan untuk Project MCP Pertanian

## 📊 Kondisi Project Saat Ini

Berdasarkan analisis kode yang ada:

| Komponen | Status | Catatan |
|---|---|---|
| MCP Server (9 tools) | ✅ Sudah ada | `data_tools.py`, `knowledge_tools.py`, `water_balance.py`, `nasa_power.py` |
| Agent (single-agent, dok 16) | ✅ Sudah ada | `graph.py`, `nodes.py`, `state.py`, `prompts.py` |
| Baseline | ✅ Sudah ada | `rule_agent.py` (RuleSimple + RuleMulti) |
| Evaluasi | ✅ Sudah ada | `scenarios.py` (36+10 skenario), `evaluator.py`, `mock_injector.py` |
| FastAPI | ✅ Sudah ada | `api/main.py` |
| Frontend | ✅ Sudah ada | `index.html`, `style.css`, `app.js` |
| Tests | ✅ Sudah ada | 4 test files |
| Dependencies | ✅ Pinned | `requirements.txt` (70 packages) |
| Database | ✅ Sudah ada | `data/database.db` (94KB) |

> [!IMPORTANT]
> **Kode saat ini masih menggunakan arsitektur single-agent (dokumen 16)**. Perlu refactoring untuk migrasi ke multi-agent (dokumen 17).

---

## 🔧 Saran 1: Strategi Migrasi ke Multi-Agent

Karena kode single-agent **sudah berfungsi**, migrasi sebaiknya dilakukan secara **incremental** (bukan rewrite total):

### Langkah migrasi yang direkomendasikan:

```
Tahap 1: Refactor state.py
   └─ Tambahkan field baru: routed_to, routing_method, routing_confidence, agent_trace
   └─ Field lama tetap dipertahankan (backward compatible)

Tahap 2: Ekstrak Router Agent dari classify node
   └─ Pindahkan logika keyword dari nodes.py → agent/router/keywords.py
   └─ Buat agent/router/node.py (keyword + LLM fallback)
   └─ Test router secara independen

Tahap 3: Buat subgraph_factory.py
   └─ Ekstrak pola gather → tools → analyze dari nodes.py saat ini
   └─ Jadikan factory function yang parameterized (tools, prompts)

Tahap 4: Buat 4 specialist sub-graphs
   └─ Gunakan factory + prompt spesifik per domain
   └─ Test per sub-graph secara independen

Tahap 5: Assemble parent graph
   └─ Refactor graph.py → parent_graph.py
   └─ Wiring: router → conditional → specialists → human_review → act

Tahap 6: Update API & Frontend
   └─ Tambah field routed_to di response API
   └─ Tampilkan indikator agent di frontend
```

> [!TIP]
> **Kunci sukses**: Jangan hapus kode lama sebelum kode baru lolos test. Simpan `graph.py` lama sebagai backup sampai `parent_graph.py` terbukti berfungsi.

---

## 🧪 Saran 2: Testing Strategy

Kode saat ini hanya punya 4 test files. Untuk multi-agent, testing menjadi **krusial**:

### Test yang harus ditambahkan:

| Test File | Apa yang ditest | Prioritas |
|---|---|---|
| `test_router.py` | Keyword routing: 10+ query → domain yang benar | 🔴 Tinggi |
| `test_router_llm_fallback.py` | Query ambigu → LLM classify → fallback ke general | 🔴 Tinggi |
| `test_irrigation_agent.py` | Sub-graph irigasi end-to-end (mock tools) | 🟡 Sedang |
| `test_disease_agent.py` | Sub-graph penyakit end-to-end (mock tools) | 🟡 Sedang |
| `test_fertilizer_agent.py` | Sub-graph pemupukan end-to-end (mock tools) | 🟡 Sedang |
| `test_subgraph_factory.py` | Factory function build sub-graph dengan tools berbeda | 🟡 Sedang |
| `test_integration_multiagent.py` | Full flow: query → router → specialist → HITL → act | 🟡 Sedang |

### Tips testing:
- **Mock LLM responses** — jangan andalkan Ollama berjalan saat test (test harus offline-capable)
- **Mock MCP tools** — gunakan fixture yang return JSON statis
- **Snapshot testing** — simpan contoh output ground truth, bandingkan di test

---

## ⚡ Saran 3: Perhatikan Latensi Model 3B

Setiap LLM call di CPU-only memakan **5–15 detik**. Multi-agent menambah call:

```
Single-agent:  classify(1) + gather(1-5) + analyze(1) = 3-7 calls
Multi-agent:   router(0-1) + gather(1-5) + analyze(1) = 2-7 calls
```

### Optimasi yang bisa dilakukan:
1. **Router keyword-first** — jika keyword match, skip LLM sepenuhnya (0 detik vs 5-15 detik)
2. **Prompt yang lebih pendek** — domain-specific prompt lebih efisien karena LLM tidak perlu memproses instruksi domain lain
3. **`num_ctx` yang tepat** — saat ini set 8192; jika prompt specialist lebih pendek, bisa turunkan per-agent untuk speed
4. **Catat latensi per komponen** — gunakan `tracer.py` yang sudah ada, perluas untuk mencatat latensi router, gather, analyze secara terpisah

---

## 📝 Saran 4: Hal yang Sering Dilupakan untuk Skripsi

### 4.1 Dokumentasi kode
- Tambahkan **docstring** di setiap node function dan class
- Buat diagram LangGraph yang di-export (bisa pakai `graph.get_graph().draw_mermaid()`)
- Screenshot terminal saat agent berjalan — bukti visual yang kuat untuk sidang

### 4.2 Logging & Tracing
- File `tracer.py` sudah ada, pastikan **semua** tool call tercatat: timestamp, durasi, input, output
- Untuk multi-agent: tambahkan field `agent_name` di setiap log entry
- Export log ke CSV/JSON untuk analisis di bab hasil

### 4.3 Reproducibility
- **Seed/temperature=0** sudah di `.env` ✅
- Pastikan `database.db` bisa di-recreate dari `seed_database.py`
- Simpan exact Ollama model hash (`ollama show qwen2.5:3b --modelfile`)

### 4.4 Error handling
- Kode saat ini sudah punya beberapa `try/except` ✅
- Tambahkan fallback yang lebih robust: jika specialist agent gagal → coba General Agent
- Timeout per komponen sudah ada (60s) ✅

---

## 🎯 Saran 5: Urutan Pengerjaan yang Efisien

Berdasarkan kondisi kode saat ini, ini urutan kerja yang saya rekomendasikan:

```
📌 FASE 1: Refactoring (1-2 minggu)
├── 1.1 Refactor state.py (tambah field multi-agent)
├── 1.2 Buat agent/router/ (ekstrak dari nodes.py)
├── 1.3 Buat agent/shared/subgraph_factory.py
├── 1.4 Buat 4 specialist sub-graphs (gunakan factory)
├── 1.5 Buat parent_graph.py (wiring semua)
└── 1.6 Test semua: router, specialist, integration

📌 FASE 2: Integrasi (1 minggu)
├── 2.1 Update api/main.py (support multi-agent response)
├── 2.2 Update frontend (indikator agent aktif)
└── 2.3 Full test end-to-end via browser

📌 FASE 3: Evaluasi (1-2 minggu)
├── 3.1 Update evaluator.py (routing accuracy + per-agent breakdown)
├── 3.2 Jalankan evaluasi 36+10 skenario
├── 3.3 Analisis statistik (McNemar, Wilson CI)
└── 3.4 Generate tabel & grafik untuk skripsi

📌 FASE 4: Polish (1 minggu)
├── 4.1 Perbaiki bug dari evaluasi
├── 4.2 Lengkapi docstring & komentar kode
├── 4.3 Buat README.md yang komprehensif
└── 4.4 Screenshot & recording demo
```

---

## ⚠️ Saran 6: Potensi Masalah yang Harus Diantisipasi

| Masalah | Kenapa bisa terjadi | Solusi |
|---|---|---|
| **Sub-graph tidak share state** | LangGraph sub-graph punya edge case di state passing | Test early; baca [LangGraph docs on subgraphs](https://langchain-ai.github.io/langgraph/how-tos/subgraph/) |
| **Checkpointer + sub-graph** | `interrupt()` di parent graph vs di sub-graph bisa beda behavior | HITL **harus** di parent graph, bukan di sub-graph |
| **MCP stdio buffering Windows** | `python -u` sudah dipakai, tapi multi-agent = lebih banyak concurrent tool calls | Pastikan MCP server handle concurrent calls dengan baik |
| **Memory usage** | 4 sub-graph di-compile saat startup = memori lebih besar | Lazy compile jika perlu; atau compile semua di awal (lebih cepat at runtime) |
| **Routing loop** | General Agent mungkin memutuskan re-route → infinite loop | `recursion_limit=30` sudah di-set ✅; pastikan General Agent tidak punya routing logic |

---

## 💡 Saran 7: Bonus untuk Memperkuat Skripsi

1. **Visualisasi graph** — export diagram LangGraph sebagai gambar untuk bab arsitektur
2. **Ablation study mini** — bandingkan single-agent (dok 16) vs multi-agent (dok 17) pada subset skenario; jika sempat, ini sangat kuat untuk sidang
3. **Confusion matrix visual** — buat heatmap per-agent accuracy
4. **Demo video** — rekam demo 2-3 menit: user bertanya → router memilih agent → specialist menjawab → HITL approve → eksekusi
5. **Table of routing decisions** — tabel yang menunjukkan setiap query, keyword match, routing decision, dan apakah benar/salah
