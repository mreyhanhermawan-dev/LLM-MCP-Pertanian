"""Custom LangGraph StateGraph (Legacy Single-Agent — Dokumen 16 §3-4).

CATATAN: Arsitektur utama saat ini adalah Multi-Agent Parent Graph
pada `src.agent.parent_graph` (Dokumen 17). Modul ini dipertahankan
sebagai baseline perbandingan single-agent dan pengujian regresi.

Wiring Single-Agent:
    START -> classify -> gather <-> tools -> analyze -> review(interrupt)
          -> act -> END
Checkpointer wajib agar interrupt() HITL dapat di-resume per thread_id.
"""
import sys
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import nodes  # noqa: E402
from src.agent.state import AgentState  # noqa: E402
from src.config import (  # noqa: E402
    AGENT_TEMPERATURE, LLM_TIMEOUT_S, MAX_TOOL_ITERATIONS,
    MCP_SERVER_PATH, OLLAMA_BASE_URL, OLLAMA_MODEL, RECURSION_LIMIT,
)


def make_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id},
            "recursion_limit": RECURSION_LIMIT}


def build_graph(runtime: nodes.AgentRuntime, checkpointer=None):
    g = StateGraph(AgentState)
    g.add_node("classify", nodes.make_classify_node(runtime))
    g.add_node("gather", nodes.make_gather_node(runtime))
    g.add_node("tools", ToolNode(list(runtime.tools_by_name.values())))
    g.add_node("analyze", nodes.make_analyze_node(rt=runtime))
    g.add_node("review", nodes.human_review)
    g.add_node("act", nodes.make_act_node(runtime))

    g.add_edge(START, "classify")
    g.add_edge("classify", "gather")
    g.add_conditional_edges("gather", nodes.route_after_gather,
                            {"tools": "tools", "analyze": "analyze"})
    g.add_edge("tools", "gather")   # loop dynamic tool-calling
    g.add_edge("analyze", "review")  # ⏸ pause HITL
    g.add_edge("review", "act")
    g.add_edge("act", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


class AgentSession:
    """Kelola koneksi MCP stdio + graph siap pakai.

    Pemakaian:
        async with AgentSession() as session:
            result = await session.start("Zona 1 perlu disiram?", "t1")
            ...
            result = await session.resume("t1", {"action": "approve"})
    """

    def __init__(self, model: str | None = None):
        self.model_name = model or OLLAMA_MODEL
        self.client = MultiServerMCPClient({
            "pertanian": {
                "command": sys.executable,
                "args": ["-u", str(MCP_SERVER_PATH)],
                "transport": "stdio",
            },
        })
        self.runtime = None
        self.graph = None

    async def __aenter__(self):
        llm = ChatOllama(model=self.model_name, base_url=OLLAMA_BASE_URL,
                         temperature=AGENT_TEMPERATURE,
                         num_ctx=8192)
        tools = await self.client.get_tools()
        by_name = {t.name: t for t in tools}
        missing = [n for n in nodes.CANDIDATE_TOOLS["umum"] if n not in by_name]
        if missing:
            raise RuntimeError(f"tools MCP hilang: {missing}")
        self.runtime = nodes.AgentRuntime(llm=llm, tools_by_name=by_name)
        self.graph = build_graph(self.runtime)
        return self

    async def __aexit__(self, *exc):
        self.graph = None
        self.runtime = None

    # ------------------------------------------------------------- operasi
    async def start(self, query: str, thread_id: str) -> dict:
        return await self.graph.ainvoke(
            {"query": query, "messages": [], "tool_rounds": 0},
            config=make_config(thread_id),
        )

    async def resume(self, thread_id: str, decision: dict) -> dict:
        return await self.graph.ainvoke(
            Command(resume=decision), config=make_config(thread_id))


def extract_interrupt(result: dict) -> dict | None:
    """Ambil payload interrupt dari hasil ainvoke (None jika tidak ada)."""
    ints = result.get("__interrupt__") if isinstance(result, dict) else None
    if not ints:
        return None
    first = ints[0]
    value = getattr(first, "value", None)
    if value is None and isinstance(first, dict):
        value = first.get("value")
    return value


def extract_final(result: dict) -> dict | None:
    return result.get("final_result") if isinstance(result, dict) else None
