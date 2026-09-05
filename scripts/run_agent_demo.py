"""CLI Demonstrasi Multi-Agent Pertanian Cerdas (dokumen 17 §3, §5, §11).

Menampilkan visualisasi alur multi-agent yang rapi di terminal untuk screenshot skripsi/sidang:
1. Routing (Keyword-First / LLM Fallback)
2. Specialist Tool Execution & Gather
3. Reasoning & Structured Recommendation
4. Human-In-The-Loop (HITL) Decision
5. Actuator Execution (Act Node)
6. Latency Breakdown & Export Trace ke CSV/JSON

Pemakaian:
    python scripts/run_agent_demo.py --offline
    python scripts/run_agent_demo.py --query "Apakah zona 1 perlu disiram hari ini?" --offline
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from langchain_core.tools import StructuredTool
from langgraph.types import Command
from src.agent.nodes import AgentRuntime
from src.agent.parent_graph import (
    build_parent_graph,
    extract_final,
    extract_interrupt,
    make_config,
)
from src.agent.tracer import export_trace_logs
from tests.conftest import (
    ScriptedLLM,
    mock_execute_irrigation,
    mock_get_crop_info,
    mock_get_disease_info,
    mock_get_fertilizer_guide,
    mock_get_irrigation_history,
    mock_get_soil_moisture,
    mock_get_weather_current,
    mock_predict_rain,
    mock_search_knowledge_base,
)


def get_demo_mock_tools():
    return {
        "get_soil_moisture": StructuredTool.from_function(mock_get_soil_moisture, name="get_soil_moisture"),
        "get_weather_current": StructuredTool.from_function(mock_get_weather_current, name="get_weather_current"),
        "predict_rain": StructuredTool.from_function(mock_predict_rain, name="predict_rain"),
        "get_irrigation_history": StructuredTool.from_function(mock_get_irrigation_history, name="get_irrigation_history"),
        "get_crop_info": StructuredTool.from_function(mock_get_crop_info, name="get_crop_info"),
        "execute_irrigation": StructuredTool.from_function(mock_execute_irrigation, name="execute_irrigation"),
        "search_knowledge_base": StructuredTool.from_function(mock_search_knowledge_base, name="search_knowledge_base"),
        "get_disease_info": StructuredTool.from_function(mock_get_disease_info, name="get_disease_info"),
        "get_fertilizer_guide": StructuredTool.from_function(mock_get_fertilizer_guide, name="get_fertilizer_guide"),
    }


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def print_banner(title: str):
    width = 72
    print("\n" + "=" * width)
    print(f"  {title.center(width - 4)}")
    print("=" * width)


def print_box(tag: str, content: str):
    print(f"\n+-- [{tag}] " + "-" * max(2, 60 - len(tag)))
    for line in content.strip().split("\n"):
        print(f"|  {line}")
    print("+" + "-" * 67)


async def run_demo(query: str, action: str = "approve"):
    print_banner("DEMONSTRASI MULTI-AGENT PERTANIAN CERDAS (DOKUMEN 17)")
    print(f"Input Pertanyaan Petani: \"{query}\"")

    # Siapkan skrip deterministik untuk demonstrasi offline
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        {"tool_calls": [{"name": "predict_rain", "args": {}, "id": "t2"}]},
        {"content": "DATA TERKUMPUL: Moisture 18.5% (kering), probabilitas hujan 10%"},
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 25\n"
                "ZONA: 1\n"
                "ALASAN: Kelembaban tanah zona 1 berada di 18.5% (bawah ambang batas kritis) dan peluang hujan rendah.\n"
                "DETAIL: - moisture: 18.5%\n- prob_rain: 10%"
            )
        },
    ]

    tools = get_demo_mock_tools()
    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=tools)
    graph = build_parent_graph(runtime)
    thread_id = "demo-sidang-01"

    # 1. Start parent graph
    cfg = make_config(thread_id)
    state = await graph.ainvoke(
        {"query": query, "messages": [], "tool_rounds": 0, "agent_trace": []},
        config=cfg,
    )

    # Tampilkan Router Trace
    traces = state.get("agent_trace", [])
    router_trace = next((t for t in traces if t.get("agent") == "router"), None)
    if router_trace:
        print_box(
            "1. ROUTER AGENT (SUPERVISOR)",
            f"Tujuan Delegasi : {router_trace.get('routed_to')}\n"
            f"Metode Routing  : {router_trace.get('method')} (Kecepatan: {router_trace.get('duration_ms')} ms)\n"
            f"Skor Confidence : {router_trace.get('confidence')}",
        )

    # Tampilkan Specialist Execution
    specialist_trace = next((t for t in traces if t.get("agent") != "router"), None)
    call_log = state.get("tool_call_log", [])
    if specialist_trace:
        special_agent = specialist_trace.get("agent", "specialist")
        tools_str = ", ".join(f"{c['tool']}()" for c in call_log) if call_log else "Tidak ada"
        print_box(
            f"2. SPECIALIST SUB-GRAPH: {special_agent}",
            f"Durasi Analisis : {specialist_trace.get('duration_ms')} ms\n"
            f"Tools Digunakan : {tools_str}\n"
            f"Data Terkumpul  : {json.dumps(state.get('sensor_data', {}), ensure_ascii=False)[:120]}...",
        )

    # Tampilkan HITL Interrupt
    payload = extract_interrupt(state)
    if payload:
        rec = payload.get("recommendation", {})
        print_box(
            "3. HUMAN-IN-THE-LOOP (HITL) INTERRUPT",
            f"Status       : Graph di-pause (⏸ Menunggu persetujuan petani)\n"
            f"Rekomendasi  : {rec.get('keputusan')} ({rec.get('duration_min')} menit di Zona {rec.get('zona')})\n"
            f"Alasan       : {rec.get('alasan')}\n"
            f"Pilihan Petani: [Setuju (approve)] | [Ubah Durasi (modify)] | [Tolak (reject)]\n"
            f"Aksi Diambil : {action.upper()}",
        )

    # 4. Resume parent graph
    resumed_state = await graph.ainvoke(Command(resume={"action": action}), config=cfg)
    final = extract_final(resumed_state)

    if final:
        eksekusi = final.get("eksekusi")
        eks_str = (
            f"Pompa Aktif: Zona {eksekusi.get('zone')} selama {eksekusi.get('duration_min')} menit "
            f"({eksekusi.get('volume_liter')} Liter air dialirkan)"
            if eksekusi
            else "Tidak ada eksekusi fisik."
        )
        print_box(
            "4. ACTUATOR & FINAL EXECUTION (ACT NODE)",
            f"Keputusan Akhir : {final.get('keputusan_akhir')}\n"
            f"Status Tindakan : {eks_str}",
        )

    # 5. Latency Breakdown
    breakdown = resumed_state.get("latency_breakdown", {})
    if breakdown:
        print_box(
            "5. PENCATATAN LATENSI PER KOMPONEN (TRACER)",
            f"• Router Latency   : {breakdown.get('router_ms')} ms\n"
            f"• Gather Latency   : {breakdown.get('gather_ms')} ms\n"
            f"• Analyze Latency  : {breakdown.get('analyze_ms')} ms\n"
            f"• Total Latency    : {breakdown.get('total_ms')} ms",
        )

    # 6. Export trace log
    out_dir = ROOT / "data" / "logs"
    json_path, csv_path = export_trace_logs(resumed_state.get("agent_trace", []), out_dir, "demo_session_trace")
    print(f"\n[OK] Log trace tersimpan di:\n  JSON: {json_path}\n  CSV : {csv_path}\n")


def main():
    parser = argparse.ArgumentParser(description="Demo CLI Multi-Agent Pertanian Cerdas")
    parser.add_argument("--query", type=str, default="Apakah zona 1 perlu disiram hari ini?", help="Pertanyaan petani")
    parser.add_argument("--action", type=str, default="approve", choices=["approve", "modify", "reject"], help="Keputusan petani di HITL")
    parser.add_argument("--offline", action="store_true", help="Gunakan mock deterministik offline")
    args = parser.parse_args()

    asyncio.run(run_demo(args.query, args.action))


if __name__ == "__main__":
    main()
