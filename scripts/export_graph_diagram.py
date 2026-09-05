"""Script untuk mengekspor diagram arsitektur LangGraph Parent Graph ke Mermaid (dokumen 17 §3, §4.1).

Menghasilkan diagram visual untuk lampiran skripsi / bab metodologi (Bab 3):
1. docs/diagrams/parent_graph.mmd (syntax Mermaid mentah)
2. docs/diagrams/parent_graph.md (dokumentasi lengkap dengan diagram tersemat)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from langchain_core.tools import StructuredTool
from src.agent.nodes import AgentRuntime
from src.agent.parent_graph import build_parent_graph
from src.agent.router.keywords import SPECIALIST_TOOLS
from tests.conftest import ScriptedLLM


def main():
    print("Mempersiapkan AgentRuntime untuk export graph...")
    # Dummy mock tools untuk assembling graph secara offline
    tools = {
        name: StructuredTool.from_function(lambda: "ok", name=name, description=f"tool {name}")
        for name in SPECIALIST_TOOLS["general"]
    }
    runtime = AgentRuntime(llm=ScriptedLLM(script=[]), tools_by_name=tools)
    graph = build_parent_graph(runtime)

    # Dapatkan mermaid diagram dari graph LangGraph
    mermaid_code = graph.get_graph().draw_mermaid()

    out_dir = ROOT / "docs" / "diagrams"
    out_dir.mkdir(parents=True, exist_ok=True)

    mmd_file = out_dir / "parent_graph.mmd"
    mmd_file.write_text(mermaid_code, encoding="utf-8")
    print(f"[OK] Mermaid file disimpan: {mmd_file}")

    md_content = f"""# Diagram Arsitektur Multi-Agent Parent Graph

Diagram ini diekspor secara otomatis dari struktur compiled `StateGraph` sistem Multi-Agent Pertanian Cerdas (Dokumen 17).

## 📊 Visualisasi Alur Parent Graph (Mermaid)

```mermaid
{mermaid_code}
```

## 🔍 Penjelasan Komponen Alur (Bab 3 Skripsi)

| Node | Tipe | Peran & Tanggung Jawab |
|---|---|---|
| `__start__` | Entry | Menerima query awal petani dan menginisialisasi `AgentState`. |
| `router` | Supervisor | Klasifikasi hybrid (keyword-first 0ms, fallback LLM jika ambigu). |
| `irrigation` | Specialist Sub-graph | Menganalisis kebutuhan air tanah (FAO 56 Water Balance, cuaca, prediksi hujan). |
| `disease` | Specialist Sub-graph | Diagnosis penyakit & hama tanaman berbasis knowledge base. |
| `fertilizer` | Specialist Sub-graph | Rekomendasi dosis dan waktu pemupukan berimbang spesifik fase tanaman. |
| `general` | Fallback Sub-graph | Menangani pertanyaan umum atau bertindak sebagai fallback saat spesialis gagal. |
| `human_review` | HITL Interrupt | Menghentikan alur sementara (pause) untuk meminta validasi atau revisi petani. |
| `act` | Action Executor | Menjalankan aksi fisik simulasi (misal menyalakan pompa irigasi) jika disetujui. |
| `__end__` | Terminal | Mengembalikan output akhir dan rekaman latensi ke antarmuka pengguna. |
"""

    md_file = out_dir / "parent_graph.md"
    md_file.write_text(md_content, encoding="utf-8")
    print(f"[OK] Dokumentasi Markdown diagram disimpan: {md_file}")


if __name__ == "__main__":
    main()
