"""Verifikasi Parent Graph Multi-Agent + HITL interrupt/resume TANPA Ollama.

Menguji:
1. Router mendelegasikan query ke spesialis yang tepat
2. Sub-graph spesialis mengeksekusi gather -> tools -> analyze
3. Human-in-the-loop (HITL) interrupt() di parent graph dengan informasi 'agent_used'
4. Resume approve, modify, reject
"""
import asyncio

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool
from langgraph.types import Command

from src.agent.nodes import AgentRuntime
from src.agent.parent_graph import (
    build_parent_graph,
    extract_final,
    extract_interrupt,
    make_config,
)
from src.mcp_server import data_tools, knowledge_tools


class ScriptedLLM(BaseChatModel):
    """Return AIMessage berikutnya dari skrip; berulang ke terakhir bila habis."""
    script: list = []
    counter: int = 0

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        idx = self.counter
        self.counter = idx + 1
        item = self.script[min(idx, len(self.script) - 1)]
        return AIMessage(
            content=item.get("content", ""),
            tool_calls=item.get("tool_calls") or [],
        )

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._call(messages)
        return ChatResult(generations=[ChatGeneration(message=msg)])


def fake_tool(fn, name):
    return StructuredTool.from_function(fn, name=name, description=f"fake {name}")


@pytest.fixture()
def runtime_irrigation():
    llm = ScriptedLLM(script=[
        # Sub-graph gather ronde 1: minta moisture
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "c1"}]},
        # Sub-graph gather ronde 2: data cukup
        {"content": "DATA TERKUMPUL: moisture 18% (kering)"},
        # Sub-graph analyze:
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 30\n"
                "ZONA: 1\n"
                "ALASAN: Tanah sangat kering (18%) dan belum ada hujan.\n"
                "DETAIL: - moisture 18%"
            )
        },
    ])
    tools = {
        "get_soil_moisture": fake_tool(data_tools.get_soil_moisture, "get_soil_moisture"),
        "get_weather_current": fake_tool(data_tools.get_weather_current, "get_weather_current"),
        "predict_rain": fake_tool(data_tools.predict_rain, "predict_rain"),
        "get_irrigation_history": fake_tool(data_tools.get_irrigation_history, "get_irrigation_history"),
        "get_crop_info": fake_tool(data_tools.get_crop_info, "get_crop_info"),
        "execute_irrigation": fake_tool(data_tools.execute_irrigation, "execute_irrigation"),
        "search_knowledge_base": fake_tool(knowledge_tools.search_knowledge_base, "search_knowledge_base"),
        "get_disease_info": fake_tool(knowledge_tools.get_disease_info, "get_disease_info"),
        "get_fertilizer_guide": fake_tool(knowledge_tools.get_fertilizer_guide, "get_fertilizer_guide"),
    }
    return AgentRuntime(llm=llm, tools_by_name=tools)


def start_parent(graph, query, thread_id):
    cfg = make_config(thread_id)
    return asyncio.run(
        graph.ainvoke(
            {"query": query, "messages": [], "tool_rounds": 0, "agent_trace": []},
            config=cfg,
        )
    )


def resume_parent(graph, thread_id, decision):
    return asyncio.run(
        graph.ainvoke(Command(resume=decision), config=make_config(thread_id))
    )


def test_parent_multi_agent_irrigation_approve(runtime_irrigation):
    graph = build_parent_graph(runtime_irrigation)

    # 1. Start dengan query irigasi
    result1 = start_parent(graph, "Zona 1 perlu disiram hari ini?", "t-irr-app")

    # Harus pause di human_review
    payload = extract_interrupt(result1)
    assert payload is not None, "Harus pause di human_review"
    assert payload["agent_used"] == "irrigation", "Harus di-route ke irrigation"
    assert payload["recommendation"]["keputusan"] == "SIRAM"
    assert payload["recommendation"]["duration_min"] == 30

    # 2. Resume dengan persetujuan (approve)
    result2 = resume_parent(graph, "t-irr-app", {"action": "approve"})
    final = extract_final(result2)
    assert final["keputusan_akhir"] == "dieksekusi"
    assert final["eksekusi"]["status"] == "ok"
    assert final["eksekusi"]["duration_min"] == 30
    assert final["agent_used"] == "irrigation"


def test_parent_multi_agent_irrigation_modify(runtime_irrigation):
    graph = build_parent_graph(runtime_irrigation)

    start_parent(graph, "Zona 1 perlu disiram?", "t-irr-mod")
    result2 = resume_parent(
        graph,
        "t-irr-mod",
        {"action": "modify", "modified_params": {"duration_min": 15}},
    )
    final = extract_final(result2)
    assert final["keputusan_akhir"] == "dieksekusi_dengan_perubahan"
    assert final["eksekusi"]["duration_min"] == 15


def test_parent_multi_agent_irrigation_reject(runtime_irrigation):
    graph = build_parent_graph(runtime_irrigation)

    start_parent(graph, "Zona 1 perlu disiram?", "t-irr-rej")
    result2 = resume_parent(graph, "t-irr-rej", {"action": "reject"})
    final = extract_final(result2)
    assert final["keputusan_akhir"] == "ditolak_petani"
    assert final["eksekusi"] is None


def test_parent_multi_agent_disease_routing(runtime_irrigation):
    # Set LLM script untuk disease flow
    runtime_irrigation.llm = ScriptedLLM(script=[
        {"tool_calls": [{"name": "get_disease_info", "args": {"crop": "padi", "symptoms": "bercak"}, "id": "d1"}]},
        {"content": "DATA TERKUMPUL: penyakit bercak daun coklat"},
        {
            "content": (
                "DIAGNOSIS: Penyakit Bercak Daun Coklat\n"
                "ALASAN: Gejala bintik coklat pada daun.\n"
                "PENGENDALIAN: Gunakan fungisida dan sanitasi lahan.\n"
                "REFERENSI: Panduan Padi"
            )
        },
    ])
    graph = build_parent_graph(runtime_irrigation)

    result1 = start_parent(graph, "Daun padi saya kena bercak coklat", "t-dis-1")
    payload = extract_interrupt(result1)
    assert payload is not None
    assert payload["agent_used"] == "disease"
    assert "Bercak Daun" in payload["recommendation"]["diagnosis"]

    result2 = resume_parent(graph, "t-dis-1", {"action": "approve"})
    final = extract_final(result2)
    assert final["keputusan_akhir"] == "ditolak_petani" or final["rekomendasi_awal"]["tipe"] == "penyakit"


def test_parent_multi_agent_specialist_failure_fallback_to_general(runtime_irrigation):
    """Jika specialist agent mengalami kegagalan/error, parent graph harus fallback ke General Agent (dokumen 17 §4.4)."""
    from unittest.mock import AsyncMock, MagicMock
    from src.agent.parent_graph import make_resilient_specialist_node

    # Mock failing specialist
    failing_specialist = MagicMock()
    failing_specialist.ainvoke = AsyncMock(side_effect=RuntimeError("Koneksi sensor irigasi terputus"))

    # Mock fallback general agent
    fallback_general = MagicMock()
    fallback_general.ainvoke = AsyncMock(return_value={
        "recommendation": {"tipe": "umum", "jawaban": "Saran umum darurat saat sensor offline"},
        "explanation": "Fallback general aktif.",
        "agent_trace": [],
    })

    resilient_node = make_resilient_specialist_node(failing_specialist, "irrigation", fallback_general)

    state = {"query": "Siram zona 1", "agent_trace": [{"agent": "router"}]}
    result = asyncio.run(resilient_node(state))

    assert result["routed_to"] == "general"
    assert result["recommendation"]["jawaban"] == "Saran umum darurat saat sensor offline"

    # Verifikasi failure tercatat di agent_trace
    fallback_call_state = fallback_general.ainvoke.call_args[0][0]
    traces = fallback_call_state["agent_trace"]
    failed_trace = next((t for t in traces if t.get("agent") == "irrigation"), None)
    assert failed_trace is not None
    assert failed_trace["status"] == "failed"
    assert failed_trace["fallback_to"] == "general"
    assert "Koneksi sensor irigasi terputus" in failed_trace["error"]
