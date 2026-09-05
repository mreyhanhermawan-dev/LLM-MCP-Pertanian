"""Parent StateGraph (Supervisor) Multi-Agent Pertanian Cerdas (dokumen 17 §3, §5).

Wiring:
    START -> router -> (conditional: irrigation | disease | fertilizer | general)
                     -> human_review (⏸ interrupt HITL)
                     -> act -> END
"""
import sys
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.disease.graph import build_disease_subgraph
from src.agent.fertilizer.graph import build_fertilizer_subgraph
from src.agent.general.graph import build_general_subgraph
from src.agent.irrigation.graph import build_irrigation_subgraph
from src.agent.nodes import AgentRuntime
from src.agent.router.keywords import SPECIALIST_TOOLS
from src.agent.router.node import make_router_node
from src.agent.shared.act import make_act_node
from src.agent.shared.human_review import human_review
from src.agent.state import AgentState
from src.config import (
    AGENT_TEMPERATURE,
    MCP_SERVER_PATH,
    OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    RECURSION_LIMIT,
)


def make_config(thread_id: str) -> dict[str, Any]:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": RECURSION_LIMIT,
    }


def route_to_specialist(state: dict[str, Any]) -> str:
    """Routing deterministik berdasarkan keputusan Router Agent."""
    dest = state.get("routed_to") or state.get("query_type") or "general"
    if dest not in ("irrigation", "disease", "fertilizer", "general"):
        return "general"
    return dest


def make_resilient_specialist_node(specialist_graph: Any, specialist_name: str, fallback_graph: Any):
    """Membungkus specialist graph dengan fallback otomatis ke General Agent jika terjadi kegagalan (dokumen 17 §4.4)."""
    async def _node(state: dict[str, Any]) -> dict[str, Any]:
        try:
            if hasattr(specialist_graph, "ainvoke"):
                return await specialist_graph.ainvoke(state)
            return await specialist_graph(state)
        except Exception as e:
            trace = list(state.get("agent_trace") or [])
            trace.append({
                "agent": specialist_name,
                "status": "failed",
                "error": f"{type(e).__name__}: {e}",
                "fallback_to": "general",
            })
            state_with_fallback = dict(state)
            state_with_fallback["agent_trace"] = trace
            # Eksekusi General Agent sebagai fallback yang tangguh
            if hasattr(fallback_graph, "ainvoke"):
                raw_result = await fallback_graph.ainvoke(state_with_fallback)
            else:
                raw_result = await fallback_graph(state_with_fallback)
            result = dict(raw_result)
            result["routed_to"] = "general"
            return result

    return _node


def build_parent_graph(runtime: AgentRuntime, checkpointer=None):
    """Membangun Parent Graph Multi-Agent dengan supervisor pattern."""
    parent = StateGraph(AgentState)

    general_sub = build_general_subgraph(runtime)

    # 1. Daftarkan Nodes
    parent.add_node("router", make_router_node(runtime))
    parent.add_node("irrigation", make_resilient_specialist_node(build_irrigation_subgraph(runtime), "irrigation", general_sub))
    parent.add_node("disease", make_resilient_specialist_node(build_disease_subgraph(runtime), "disease", general_sub))
    parent.add_node("fertilizer", make_resilient_specialist_node(build_fertilizer_subgraph(runtime), "fertilizer", general_sub))
    parent.add_node("general", general_sub)
    parent.add_node("human_review", human_review)
    parent.add_node("act", make_act_node(runtime))

    # 2. Daftarkan Edges
    parent.add_edge(START, "router")
    parent.add_conditional_edges(
        "router",
        route_to_specialist,
        {
            "irrigation": "irrigation",
            "disease": "disease",
            "fertilizer": "fertilizer",
            "general": "general",
        },
    )
    parent.add_edge("irrigation", "human_review")
    parent.add_edge("disease", "human_review")
    parent.add_edge("fertilizer", "human_review")
    parent.add_edge("general", "human_review")
    parent.add_edge("human_review", "act")
    parent.add_edge("act", END)

    return parent.compile(checkpointer=checkpointer or MemorySaver())


class MultiAgentSession:
    """Kelola koneksi MCP stdio + parent graph siap pakai.

    Pemakaian:
        async with MultiAgentSession() as session:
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
        self.runtime: AgentRuntime | None = None
        self.graph = None

    async def __aenter__(self):
        llm = ChatOllama(
            model=self.model_name,
            base_url=OLLAMA_BASE_URL,
            temperature=AGENT_TEMPERATURE,
            num_ctx=OLLAMA_NUM_CTX,
            num_predict=OLLAMA_NUM_PREDICT,
            keep_alive=OLLAMA_KEEP_ALIVE,
        )
        tools = await self.client.get_tools()
        by_name = {t.name: t for t in tools}

        required_tools = [*SPECIALIST_TOOLS["general"], "execute_irrigation"]
        missing = [n for n in required_tools if n not in by_name]
        if missing:
            raise RuntimeError(f"Tools MCP hilang: {missing}")

        self.runtime = AgentRuntime(llm=llm, tools_by_name=by_name)
        self.graph = build_parent_graph(self.runtime)
        return self

    async def __aexit__(self, *exc):
        self.graph = None
        self.runtime = None

    async def start(self, query: str, thread_id: str) -> dict[str, Any]:
        return await self.graph.ainvoke(
            {"query": query, "messages": [], "tool_rounds": 0, "agent_trace": []},
            config=make_config(thread_id),
        )

    async def resume(self, thread_id: str, decision: dict[str, Any]) -> dict[str, Any]:
        return await self.graph.ainvoke(
            Command(resume=decision),
            config=make_config(thread_id),
        )


def extract_interrupt(result: dict[str, Any]) -> dict[str, Any] | None:
    """Ambil payload interrupt dari hasil ainvoke (None jika tidak ada)."""
    ints = result.get("__interrupt__") if isinstance(result, dict) else None
    if not ints:
        return None
    first = ints[0]
    value = getattr(first, "value", None)
    if value is None and isinstance(first, dict):
        value = first.get("value")
    return value


def extract_final(result: dict[str, Any]) -> dict[str, Any] | None:
    """Ambil final_result dari hasil eksekusi graph."""
    return result.get("final_result") if isinstance(result, dict) else None
