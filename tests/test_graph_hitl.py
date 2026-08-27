"""Verifikasi graph LangGraph + HITL interrupt/resume TANPA Ollama.

LLM digantikan ScriptedLLM (jawaban berurutan) sehingga mekanisme
classify -> gather -> tools -> analyze -> review(interrupt) -> act
teruji penuh secara deterministik. Model asli hanya menambah kualitas teks.
"""
import asyncio

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool
from langgraph.types import Command

from src.agent.graph import (
    build_graph, extract_final, extract_interrupt, make_config,
)
from src.agent.nodes import AgentRuntime
from src.mcp_server import data_tools


class ScriptedLLM(BaseChatModel):
    """Return AIMessage berikutnya dari skrip; berulang ke terakhir bila habis."""
    script: list = []
    counter: int = 0

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        idx = self.counter
        self.counter = idx + 1
        item = self.script[min(idx, len(self.script) - 1)]
        return AIMessage(content=item.get("content", ""),
                         tool_calls=item.get("tool_calls") or [])

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._call(messages)
        return ChatResult(generations=[ChatGeneration(message=msg)])


def fake_tool(fn, name):
    return StructuredTool.from_function(fn, name=name,
                                        description=f"fake {name}")


@pytest.fixture()
def runtime():
    llm = ScriptedLLM(script=[
        # ronde gather 1: minta data moisture zona 1
        {"tool_calls": [{"name": "get_soil_moisture",
                         "args": {"zone": 1}, "id": "c1"}]},
        # ronde gather 2: cukup, jawab ringkasan
        {"content": "DATA TERKUMPUL: moisture 18% (kering)"},
        # analyze: rekomendasi siram 30 menit zona 1
        {"content": ("KEPUTUSAN: SIRAM\nDURASI_MENIT: 30\nZONA: 1\n"
                     "ALASAN: Tanah kering dan tidak ada indikasi hujan.\n"
                     "DETAIL: - moisture 18%")},
    ])
    tools_by_name = {
        "get_soil_moisture": fake_tool(data_tools.get_soil_moisture,
                                       "get_soil_moisture"),
        "execute_irrigation": fake_tool(data_tools.execute_irrigation,
                                        "execute_irrigation"),
    }
    return AgentRuntime(llm=llm, tools_by_name=tools_by_name)


def start(graph, thread_id):
    cfg = make_config(thread_id)
    return asyncio.run(graph.ainvoke(
        {"query": "Zona 1 perlu disiram?", "messages": [], "tool_rounds": 0},
        config=cfg))


def resume(graph, thread_id, decision):
    return asyncio.run(graph.ainvoke(Command(resume=decision),
                                     config=make_config(thread_id)))


def test_hitl_full_flow_approve(runtime):
    graph = build_graph(runtime)

    result1 = start(graph, "t-approve")

    payload = extract_interrupt(result1)
    assert payload is not None, "harus pause di human_review"
    assert payload["recommendation"]["keputusan"] == "SIRAM"
    assert payload["recommendation"]["duration_min"] == 30
    assert result1.get("human_decision") is None

    result2 = resume(graph, "t-approve", {"action": "approve"})
    final = extract_final(result2)
    assert final["keputusan_akhir"] == "dieksekusi"
    assert final["eksekusi"]["status"] == "ok"
    assert final["eksekusi"]["duration_min"] == 30


def test_hitl_modify_changes_duration(runtime):
    graph = build_graph(runtime)
    start(graph, "t-modify")
    r2 = resume(graph, "t-modify",
                {"action": "modify", "modified_params": {"duration_min": 10}})
    final = extract_final(r2)
    assert final["keputusan_akhir"] == "dieksekusi_dengan_perubahan"
    assert final["eksekusi"]["duration_min"] == 10


def test_hitl_reject_skips_execution(runtime):
    graph = build_graph(runtime)
    start(graph, "t-reject")
    r2 = resume(graph, "t-reject", {"action": "reject"})
    final = extract_final(r2)
    assert final["keputusan_akhir"] == "ditolak_petani"
    assert final["eksekusi"] is None
