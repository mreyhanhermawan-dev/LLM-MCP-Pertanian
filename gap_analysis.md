# 📋 Gap Analysis: Dokumen 17 vs Kode Saat Ini

Perbandingan antara **Implementation Plan Dokumen 17** (Multi-Agent) dan **kode yang sudah diimplementasi**.

## Status Keseluruhan

| Aspek | Status |
|---|---|
| Server berjalan (`uvicorn`) | ✅ Aktif di port 8000 |
| Tests | ✅ **114 passed** (0 failed) |
| Multi-agent architecture | ✅ Terimplementasi |

---

## ✅ Yang Sudah Selesai

| # | Komponen | Detail |
|---|---|---|
| 1 | **Router Agent** | [node.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/router/node.py) + [keywords.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/router/keywords.py) — hybrid keyword + LLM fallback |
| 2 | **4 Specialist Sub-graphs** | [irrigation/](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/irrigation), [disease/](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/disease), [fertilizer/](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/fertilizer), [general/](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/general) — masing-masing punya `graph.py` + `prompts.py` |
| 3 | **Parent Graph (Supervisor)** | [parent_graph.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/parent_graph.py) — wiring Router → 4 specialist → HITL → act |
| 4 | **Subgraph Factory** | [subgraph_factory.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/shared/subgraph_factory.py) — factory function menghindari duplikasi |
| 5 | **HITL (Human-in-the-Loop)** | [human_review.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/shared/human_review.py) + [act.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/shared/act.py) — shared di parent graph |
| 6 | **MCP Server + 9 Tools** | [server.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/mcp_server/server.py) + data_tools (6) + knowledge_tools (3) |
| 7 | **Water Balance Model** | Hargreaves + bucket + Kc/Ks (FAO 56 param) |
| 8 | **FastAPI Backend** | [main.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/api/main.py) — sudah wired ke `MultiAgentSession` (parent_graph) |
| 9 | **Frontend Dashboard** | [index.html](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/frontend/index.html) + [style.css](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/frontend/style.css) + [app.js](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/frontend/app.js) — agent badge sudah ada |
| 10 | **Agent Indikator di UI** | CSS `.agent-tag` (irrigation/disease/fertilizer/general) + JS `getAgentBadge()` sudah terimplementasi |
| 11 | **Resilient Specialist Node** | `make_resilient_specialist_node()` — fallback otomatis ke General Agent jika specialist gagal |
| 12 | **Baseline** | Rule-Simple + Rule-Multi di [rule_agent.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/baseline/rule_agent.py) |
| 13 | **Skenario Uji (36+10)** | [scenarios.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/scenarios.py) — 36 irigasi + 10 knowledge |
| 14 | **Evaluator Baseline** | [evaluator.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/evaluator.py) — McNemar, Wilson CI, FP/FN |
| 15 | **Tracer & Latency** | [tracer.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/tracer.py) — ComponentTimer, per-agent logging, export CSV/JSON |
| 16 | **Test Suite** | 15 test files, 114 tests — termasuk test_router, test_specialists, test_parent_graph, test_integration_multiagent |

---

## ⚠️ Yang Masih Perlu Dilakukan / Diperbaiki

### 🔴 Prioritas Tinggi (Harus Sebelum Evaluasi/Sidang)

| # | Item | Detail | File Terkait |
|---|---|---|---|
| 1 | **Evaluator masih import dari `src.agent.graph` (old single-agent)** | `evaluator.py` baris 109, 133, 241 masih `from src.agent.graph import ...` — harus diubah ke `from src.agent.parent_graph import MultiAgentSession, extract_final, extract_interrupt` | [evaluator.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/evaluator.py) |
| 2 | **Field `domain` belum ada di skenario** | Dokumen 17 §10.2 mengharuskan field `domain` di setiap skenario (untuk validasi routing accuracy), tapi `Scenario` dataclass tidak punya field `domain` | [scenarios.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/scenarios.py) |
| 3 | **Routing Accuracy belum diukur** | Dokumen 17 §10.3–10.4 menambahkan metrik "🆕 Routing Accuracy" dan "🆕 Per-Agent Accuracy Breakdown" — belum diimplementasi di `evaluator.py` | [evaluator.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/evaluator.py) |
| 4 | **Routing Latency belum diukur** | Dokumen 17 §10.4: "🆕 Routing Latency — keyword <0.1s; LLM <5s" — belum terpisah di evaluator | [evaluator.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/evaluation/evaluator.py) |
| 5 | **`graph.py` (old) masih ada** | File [graph.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/graph.py) = single-agent lama (dokumen 16). Evaluator masih bergantung padanya. Setelah evaluator dimigrasi, file ini bisa dihapus atau diarsip | [graph.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/graph.py) |

### 🟡 Prioritas Sedang (Penting untuk Kelengkapan Skripsi)

| # | Item | Detail |
|---|---|---|
| 6 | **Evaluasi dengan `--agent` belum dijalankan ulang (multi-agent)** | Hasil eval di `results/` kemungkinan masih dari arsitektur lama — perlu re-run dengan multi-agent |
| 7 | **Kuesioner evaluator (Lampiran A) belum diimplementasikan di dashboard** | Dokumen 17 §10.5 menyebut evaluasi dilakukan "melalui dashboard" — belum ada form kuesioner Likert di frontend |
| 8 | **Water Saving simulasi 30 hari** | Dokumen 17 §10.3: simulasi volume air jadwal tetap vs Rule-Multi vs AI Agent — belum di evaluator |
| 9 | **Validasi ground truth oleh validator eksternal** | Field `divalidasi_oleh` masih `None` di semua skenario |
| 10 | **`ROUTER_CONFIDENCE_THRESHOLD` di `.env.example`** | Dokumen 17 §7 menambahkan variabel baru ini — perlu dicek apakah sudah dipakai di config + router |

### 🟢 Prioritas Rendah (Nice to Have)

| # | Item | Detail |
|---|---|---|
| 11 | **Export diagram graph** | [export_graph_diagram.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/scripts/export_graph_diagram.py) — sudah ada tapi perlu dicek apakah sudah support multi-agent |
| 12 | **`nodes.py` cleanup** | [nodes.py](file:///d:/ILKOM/PROJECT%20MCP%20PERTANIAN/src/agent/nodes.py) mungkin masih berisi logika single-agent — bisa di-refactor |
| 13 | **README.md update** | README masih menunjuk ke dokumen 16, belum menyebut multi-agent architecture |
| 14 | **`reproducibility.md`** | Perlu dicek apakah sudah konsisten dengan multi-agent |

---

## 📊 Ringkasan Aksi

```
🔴 HIGH (5 items)  — Harus dikerjakan agar evaluasi multi-agent benar
🟡 MED  (5 items)  — Diperlukan untuk kelengkapan skripsi  
🟢 LOW  (4 items)  — Polish/cleanup
```

### Rekomendasi Urutan Kerja

1. **Migrasi `evaluator.py`** ke multi-agent imports + tambah routing accuracy + per-agent breakdown
2. **Tambah field `domain`** di `Scenario` dataclass + isi di semua 46 skenario
3. **Re-run evaluasi** `--agent` dengan multi-agent
4. **Update README.md** 
5. **Cleanup `graph.py`** (old single-agent)

> [!IMPORTANT]
> Item **#1 dan #2** blocking: evaluasi multi-agent tidak bisa dijalankan dengan benar tanpa migrasi import dan field domain.
