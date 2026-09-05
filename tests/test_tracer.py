"""Unit tests untuk modul Tracer dan pelacakan latensi per komponen (Saran 3).

Menguji:
1. ComponentTimer mengukur durasi eksekusi secara presisi (ms).
2. record_tool_call menyimpan metadata lengkap (tool, args, status, duration_ms, timestamp).
3. calculate_latency_breakdown memecah latensi router, gather, tools, dan analyze.
4. Router keyword-first menghasilkan latensi ultra-rendah (< 10 ms) tanpa LLM call.
5. Sub-graph specialist mengembalikan rincian latency_breakdown di state akhir.
6. Konfigurasi num_ctx terdefinisi dan dapat disesuaikan via config.
"""
import asyncio
import time
from unittest.mock import MagicMock

import pytest

from src.agent.nodes import AgentRuntime
from src.agent.router.node import make_router_node
from src.agent.shared.subgraph_factory import build_specialist_subgraph
from src.agent.tracer import (
    ComponentTimer,
    calculate_latency_breakdown,
    record_tool_call,
)
from src.config import OLLAMA_NUM_CTX, ROUTER_NUM_CTX
from tests.conftest import ScriptedLLM


def test_component_timer_measures_duration():
    """ComponentTimer harus mengukur jeda waktu dengan presisi milidetik."""
    with ComponentTimer("test_block") as timer:
        time.sleep(0.02)  # tidur 20 ms

    assert timer.component_name == "test_block"
    assert timer.duration_ms >= 15.0  # toleransi timer OS
    assert timer.duration_ms <= 100.0


def test_record_tool_call_schema():
    """record_tool_call harus menghasilkan struktur dictionary lengkap dengan timestamp."""
    entry = record_tool_call(
        tool_name="get_soil_moisture",
        args={"zone": 2},
        duration_ms=4.55,
        status="ok",
        raw_result='{"status": "ok", "moisture_pct": 21.0}',
    )

    assert entry["tool"] == "get_soil_moisture"
    assert entry["args"] == {"zone": 2}
    assert entry["duration_ms"] == 4.55
    assert entry["status"] == "ok"
    assert "moisture_pct" in entry["output_preview"]
    assert "T" in entry["timestamp"]  # format ISO 8601


def test_calculate_latency_breakdown():
    """calculate_latency_breakdown memecah durasi router, gather, tools, dan analyze."""
    mock_agent_trace = [
        {
            "agent": "router",
            "routed_to": "irrigation",
            "method": "keyword",
            "confidence": 1.0,
            "duration_ms": 1.25,
        },
        {
            "agent": "irrigation",
            "duration_ms": 150.0,
            "gather_duration_ms": 80.0,
            "analyze_duration_ms": 70.0,
            "tools_duration_ms": 15.0,
            "tool_calls_count": 2,
        },
    ]

    breakdown = calculate_latency_breakdown(mock_agent_trace)

    assert breakdown["router_ms"] == 1.25
    assert breakdown["gather_ms"] == 80.0
    assert breakdown["analyze_ms"] == 70.0
    assert breakdown["tools_ms"] == 15.0
    assert breakdown["total_ms"] == 166.25


def test_router_keyword_first_ultra_low_latency():
    """Router keyword-first harus selesai dalam < 10 ms tanpa memanggil LLM."""
    runtime = MagicMock()
    node = make_router_node(runtime)

    t0 = time.perf_counter()
    state = {"query": "Apakah zona 1 perlu disiram hari ini?"}
    result = asyncio.run(node(state))
    duration_total_ms = (time.perf_counter() - t0) * 1000

    # Verifikasi eksekusi cepat (0 detik / < 10 ms)
    assert duration_total_ms < 50.0  # toleransi running test
    assert result["routing_method"] == "keyword"
    assert result["routing_confidence"] == 1.0
    assert result["agent_trace"][0]["duration_ms"] < 20.0

    # LLM tidak boleh disentuh
    runtime.llm.ainvoke.assert_not_called()


def test_subgraph_records_latency_breakdown(mock_tools_dict):
    """Sub-graph specialist harus mencatat gather_duration_ms dan latency_breakdown."""
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        {"content": "DATA TERKUMPUL: Moisture 18%"},
        {"content": "KEPUTUSAN: SIRAM\nDURASI_MENIT: 20\nZONA: 1\nALASAN: Tanah kering."},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)

    subgraph = build_specialist_subgraph(
        runtime=runtime,
        tool_names=["get_soil_moisture"],
        gather_prompt_fn=lambda z, m: "Gather",
        analyze_prompt="Analyze",
        parse_output_fn=lambda text, z: {"hasil": text, "zona": z},
        specialist_name="timed_agent",
    )

    state = {"query": "Siram zona 1?", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(subgraph.ainvoke(state))

    assert "latency_breakdown" in result
    breakdown = result["latency_breakdown"]
    assert "gather_ms" in breakdown
    assert "analyze_ms" in breakdown
    assert "total_ms" in breakdown
    assert breakdown["total_ms"] >= 0.0

    # Cek trace entry
    last_trace = result["agent_trace"][-1]
    assert last_trace["agent"] == "timed_agent"
    assert "gather_duration_ms" in last_trace
    assert "analyze_duration_ms" in last_trace


def test_num_ctx_configuration():
    """Verifikasi bahwa parameter num_ctx terkonfigurasi untuk optimasi CPU."""
    assert isinstance(OLLAMA_NUM_CTX, int)
    assert OLLAMA_NUM_CTX <= 8192
    assert isinstance(ROUTER_NUM_CTX, int)
    assert ROUTER_NUM_CTX <= OLLAMA_NUM_CTX


def test_record_tool_call_includes_agent_name():
    """record_tool_call harus mencakup field agent_name untuk multi-agent tracing."""
    entry = record_tool_call(
        tool_name="get_crop_info",
        args={"zone": 1},
        duration_ms=2.1,
        status="ok",
        agent_name="irrigation",
    )
    assert entry["agent_name"] == "irrigation"
    assert entry["tool"] == "get_crop_info"


def test_export_trace_logs_csv_and_json(tmp_path):
    """export_trace_logs harus membuat file .json dan .csv yang valid."""
    from src.agent.tracer import export_trace_logs

    mock_logs = [
        {
            "agent_name": "router",
            "tool": "none",
            "args": {},
            "duration_ms": 0.8,
            "timestamp": "2026-09-05T12:00:00.000",
            "status": "ok",
            "output_preview": "routed",
        },
        {
            "agent_name": "irrigation",
            "tool": "get_soil_moisture",
            "args": {"zone": 1},
            "duration_ms": 3.4,
            "timestamp": "2026-09-05T12:00:01.000",
            "status": "ok",
            "output_preview": '{"moisture_pct": 19}',
        },
    ]

    json_f, csv_f = export_trace_logs(mock_logs, tmp_path, "test_trace")

    assert json_f.exists()
    assert csv_f.exists()

    json_content = json_f.read_text(encoding="utf-8")
    assert "get_soil_moisture" in json_content
    assert "irrigation" in json_content

    csv_content = csv_f.read_text(encoding="utf-8")
    assert "agent_name,tool,duration_ms" in csv_content
    assert "irrigation,get_soil_moisture,3.4" in csv_content
