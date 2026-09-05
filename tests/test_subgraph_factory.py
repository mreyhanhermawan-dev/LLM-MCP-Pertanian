"""Unit tests untuk Factory Function Sub-graph Specialist (dokumen 17 §4, §11).

Menguji:
1. Pembuatan sub-graph dengan subset tools yang berbeda (0 tools, 1 tool, multiple tools).
2. Mekanisme batas iterasi (max_iterations) mencegah infinite loop tool calling.
3. Kustomisasi prompt dan fungsi parser per domain.
4. Ketahanan analyze_node saat menerima respons tool non-JSON (raw text).
5. Pencatatan durasi (duration_ms) dan log tool call dalam agent_trace.
"""
import asyncio

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool

from src.agent.nodes import AgentRuntime
from src.agent.shared.subgraph_factory import build_specialist_subgraph
from tests.conftest import ScriptedLLM


def test_build_subgraph_with_empty_tools(mock_tools_dict):
    """Sub-graph tanpa tools (tool_names=[]) harus langsung beralih dari gather ke analyze."""
    script = [
        {"content": "DATA TERKUMPUL: Analisis teoretis tanpa tool"},
        {"content": "HASIL: Rekomendasi agronomis umum"},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)

    subgraph = build_specialist_subgraph(
        runtime=runtime,
        tool_names=[],
        gather_prompt_fn=lambda z, m: f"Prompt zona {z} max {m}",
        analyze_prompt="Analyze system prompt",
        parse_output_fn=lambda text, z: {"hasil": text, "zona": z},
        specialist_name="custom_empty",
    )

    state = {"query": "Konsultasi umum", "messages": [], "tool_rounds": 0, "zone_hint": 3}
    result = asyncio.run(subgraph.ainvoke(state))

    assert result["recommendation"]["hasil"] == "HASIL: Rekomendasi agronomis umum"
    assert result["recommendation"]["zona"] == 3
    assert result["tool_call_log"] == []
    assert any(t["agent"] == "custom_empty" for t in result["agent_trace"])


def test_build_subgraph_with_single_tool(mock_tools_dict):
    """Sub-graph dengan 1 tool hanya mengeksekusi tool tersebut."""
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        {"content": "DATA TERKUMPUL"},
        {"content": "HASIL: Tanah butuh disiram"},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)

    subgraph = build_specialist_subgraph(
        runtime=runtime,
        tool_names=["get_soil_moisture"],
        gather_prompt_fn=lambda z, m: "Gather prompt",
        analyze_prompt="Analyze prompt",
        parse_output_fn=lambda text, z: {"hasil": text, "zona": z},
        specialist_name="single_tool_agent",
    )

    state = {"query": "Cek kelembaban", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(subgraph.ainvoke(state))

    assert "get_soil_moisture" in result["sensor_data"]
    assert len(result["tool_call_log"]) == 1
    assert result["tool_call_log"][0]["tool"] == "get_soil_moisture"


def test_max_iterations_prevents_infinite_loop(mock_tools_dict):
    """Jika LLM terus meminta tool call melebihi max_iterations, harus dipaksa ke analyze."""
    # Skrip LLM: 3 kali tool call, lalu pada call ke-4 (saat dialihkan ke analyze node) memberikan jawaban akhir
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "tc_0"}]},
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "tc_1"}]},
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "tc_2"}]},
        # Call ke-4 adalah pemanggilan llm.ainvoke pada analyze_node
        {"content": "HASIL: Dipaksa selesai setelah batas iterasi tercapai"},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)

    max_iter = 2
    subgraph = build_specialist_subgraph(
        runtime=runtime,
        tool_names=["get_soil_moisture"],
        gather_prompt_fn=lambda z, m: "Gather prompt",
        analyze_prompt="Analyze prompt",
        parse_output_fn=lambda text, z: {"hasil": text, "zona": z},
        specialist_name="loop_agent",
        max_iterations=max_iter,
    )

    state = {"query": "Cek loop", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(subgraph.ainvoke(state))

    # Tool rounds tidak boleh terus bertambah tanpa batas
    assert result["tool_rounds"] <= max_iter + 1
    assert "HASIL: Dipaksa selesai" in result["recommendation"]["hasil"]


def test_analyze_node_handles_raw_non_json_tool_output():
    """Jika tool menghasilkan string teks biasa (bukan JSON), analyze_node tidak boleh crash."""
    def non_json_tool(arg: str = "") -> str:
        """Tool yang menghasilkan respons teks biasa."""
        return "RESPONS BUKAN JSON: Error pada sensor eksternal atau format mentah"

    raw_tool = StructuredTool.from_function(
        non_json_tool,
        name="raw_tool",
        description="Tool dummy pengembalian string non-JSON",
    )
    tools = {"raw_tool": raw_tool}

    script = [
        {"tool_calls": [{"name": "raw_tool", "args": {"arg": "test"}, "id": "t_raw"}]},
        {"content": "DATA TERKUMPUL"},
        {"content": "HASIL: Tetap berhasil dianalisis meski sensor raw"},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=tools)

    subgraph = build_specialist_subgraph(
        runtime=runtime,
        tool_names=["raw_tool"],
        gather_prompt_fn=lambda z, m: "Prompt",
        analyze_prompt="Prompt",
        parse_output_fn=lambda text, z: {"hasil": text, "zona": z},
        specialist_name="resilient_agent",
    )

    state = {"query": "Test resilience", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(subgraph.ainvoke(state))

    # analyze_node harus menyimpan payload dengan key 'raw'
    assert "raw_tool" in result["sensor_data"]
    payload = result["sensor_data"]["raw_tool"][0]
    assert "raw" in payload
    assert "RESPONS BUKAN JSON" in payload["raw"]
    assert "HASIL: Tetap berhasil" in result["recommendation"]["hasil"]
