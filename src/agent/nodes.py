"""Node functions Custom StateGraph (dokumen 16 §4).

Alur: classify_hybrid -> gather (LLM dynamic tool-calling, loop via ToolNode)
      -> analyze -> human_review (interrupt) -> act.

Node human_review TANPA side effect sebelum interrupt() — pola resmi LangGraph
karena node re-executes saat resume.
"""
import asyncio
import json
import re
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.types import interrupt

from src.agent import prompts
from src.config import MAX_TOOL_ITERATIONS

# ----------------------------------------------------------- klasifikasi hybrid
KEYWORD_CATEGORIES: dict[str, list[str]] = {
    "penyakit": ["penyakit", "bercak", "layu", "menguning", "kuning", "karat",
                 "bulai", "blas", "tungro", "hama", "ulat", "wereng", "jamur",
                 "busuk", "thrips", "kutu"],
    "pemupukan": ["pupuk", "pemupukan", "urea", "dosis", "hara", "sp36", "kcl",
                  "nitrogen", "fosfor", "kalium"],
    "irigasi": ["siram", "irigasi", "penyiraman", "kelembaban", "moisture",
                "hujan", "kering", "basah", "genangan", "air"],
}

CANDIDATE_TOOLS: dict[str, list[str]] = {
    "irigasi": ["get_soil_moisture", "get_weather_current", "predict_rain",
                "get_irrigation_history", "get_crop_info"],
    "penyakit": ["get_crop_info", "get_disease_info", "search_knowledge_base"],
    "pemupukan": ["get_crop_info", "get_fertilizer_guide",
                  "search_knowledge_base"],
    "umum": ["get_soil_moisture", "get_weather_current", "predict_rain",
             "get_irrigation_history", "get_crop_info",
             "search_knowledge_base", "get_disease_info",
             "get_fertilizer_guide"],
}


def _keyword_classify(query: str) -> str | None:
    q = query.lower()
    hits = {cat: sum(1 for kw in kws if kw in q)
            for cat, kws in KEYWORD_CATEGORIES.items()}
    matched = [c for c, n in hits.items() if n > 0]
    if len(matched) == 1:
        return matched[0]
    return None  # ambigu / kosong -> LLM


def _detect_zone(query: str) -> int:
    m = re.search(r"zona\s*(\d+)", query.lower())
    return int(m.group(1)) if m else 1


# ------------------------------------------------------------------- factories
class AgentRuntime:
    """Wadah LLM + tools hasil load_mcp_tools (di-inject ke tiap node)."""

    def __init__(self, llm: Any, tools_by_name: dict[str, Any]):
        self.llm = llm
        self.tools_by_name = tools_by_name


def make_classify_node(rt: AgentRuntime):
    async def classify_query(state: dict) -> dict:
        query = state["query"]
        qtype = _keyword_classify(query)
        confidence = 1.0
        method = "keyword"
        if qtype is None:
            try:
                resp = await asyncio.wait_for(
                    rt.llm.ainvoke([
                        SystemMessage(content=prompts.CLASSIFY_SYSTEM),
                        HumanMessage(content=query),
                    ]),
                    timeout=60,
                )
                data = json.loads(re.search(
                    r"\{.*\}", resp.content, re.S).group(0))
                qtype = data.get("type", "umum")
                confidence = float(data.get("confidence", 0.5))
                method = "llm"
            except Exception:  # noqa: BLE001 — fallback deterministik
                qtype, confidence, method = "umum", 0.3, "fallback"
            if qtype not in CANDIDATE_TOOLS or confidence < 0.6:
                qtype = "umum" if qtype not in CANDIDATE_TOOLS else qtype
                if confidence < 0.6 and method == "llm":
                    qtype = "umum"
        return {
            "query_type": qtype,
            "zone_hint": _detect_zone(query),
            "candidate_tools": CANDIDATE_TOOLS[qtype],
            "classify_meta": {"method": method, "confidence": confidence},
        }
    return classify_query


def make_gather_node(rt: AgentRuntime):
    async def gather_data(state: dict) -> dict:
        zone = state.get("zone_hint", 1)
        msgs = list(state.get("messages") or [])
        if not msgs:
            msgs = [
                SystemMessage(content=prompts.build_gather_prompt(
                    zone, MAX_TOOL_ITERATIONS)),
                HumanMessage(content=state["query"]),
            ]
        tools = [rt.tools_by_name[n] for n in state.get("candidate_tools", [])
                 if n in rt.tools_by_name]
        bound = rt.llm.bind_tools(tools) if tools else rt.llm
        resp = await bound.ainvoke(msgs)
        new_rounds = 1 if getattr(resp, "tool_calls", None) else 0
        return {"messages": [resp],
                "tool_rounds": state.get("tool_rounds", 0) + new_rounds}
    return gather_data


def route_after_gather(state: dict) -> Literal["tools", "analyze"]:
    last = state["messages"][-1]
    has_calls = bool(getattr(last, "tool_calls", None))
    if has_calls and state.get("tool_rounds", 0) <= MAX_TOOL_ITERATIONS:
        return "tools"
    return "analyze"


def make_analyze_node(rt: AgentRuntime):
    async def analyze(state: dict) -> dict:
        # transcript dari hasil tools utk konteks analisis + UI HITL
        transcript, sensor_data, call_log = [], {}, []
        for msg in state["messages"]:
            if isinstance(msg, ToolMessage):
                transcript.append(f"[hasil {msg.name}] {msg.content[:600]}")
                try:
                    payload = json.loads(msg.content)
                except Exception:  # noqa: BLE001
                    payload = {"raw": str(msg.content)[:300]}
                sensor_data.setdefault(msg.name, []).append(payload)
            elif getattr(msg, "tool_calls", None):
                for tc in msg.tool_calls:
                    call_log.append({"tool": tc["name"], "args": tc["args"]})

        qtype = state.get("query_type", "irigasi")
        sys_prompt = prompts.ANALYZE_IRIGASI if qtype == "irigasi" \
            else prompts.ANALYZE_KNOWLEDGE
        resp = await asyncio.wait_for(
            rt.llm.ainvoke([
                SystemMessage(content=sys_prompt),
                HumanMessage(content=(
                    f"Pertanyaan petani: {state['query']}\n\n"
                    f"Data terkumpul dari tools MCP:\n"
                    + "\n".join(transcript))),
            ]),
            timeout=90,
        )
        if qtype == "irigasi":
            rec = prompts.parse_irigasi_output(resp.content,
                                               state.get("zone_hint", 1))
            explanation = rec.get("alasan", "")
        else:
            rec = prompts.parse_knowledge_output(resp.content)
            explanation = rec.get("jawaban", "")
        rec["zona"] = rec.get("zona", state.get("zone_hint", 1))
        return {"recommendation": rec, "explanation": explanation,
                "sensor_data": sensor_data, "tool_call_log": call_log}
    return analyze


async def human_review(state: dict) -> dict:
    """⏸ HITL pause — payload interrupt = apa yang dilihat petani di dashboard."""
    decision: dict = interrupt({
        "question": "Setujui rekomendasi berikut?",
        "query_type": state.get("query_type"),
        "recommendation": state.get("recommendation"),
        "explanation": state.get("explanation"),
        "supporting_data": state.get("sensor_data"),
    })
    return {"human_decision": decision}


def make_act_node(rt: AgentRuntime):
    async def act(state: dict) -> dict:
        decision = state.get("human_decision") or {"action": "reject"}
        action = decision.get("action", "reject")
        rec = state.get("recommendation", {})

        if action in ("approve", "modify") and rec.get("tipe") == "irigasi":
            zona = int(rec.get("zona", state.get("zone_hint", 1)))
            duration = int(rec.get("duration_min", 20))
            if action == "modify":
                mod = decision.get("modified_params") or {}
                zona = int(mod.get("zona", zona))
                duration = int(mod.get("duration_min", duration))
            exec_tool = rt.tools_by_name.get("execute_irrigation")
            if exec_tool is None:
                raise RuntimeError("tool execute_irrigation tidak tersedia")
            raw = await exec_tool.ainvoke(
                {"zone": zona, "duration_min": duration})
            try:
                if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "text" in raw[0]:
                    executed = json.loads(raw[0]["text"])
                elif isinstance(raw, dict):
                    executed = raw
                else:
                    executed = json.loads(str(raw))
            except Exception:  # noqa: BLE001
                executed = {"raw": raw, "duration_min": duration, "zona": zona}
            return {"final_result": {
                "keputusan_akhir": "dieksekusi_dengan_perubahan" if action == "modify"
                else "dieksekusi",
                "eksekusi": executed,
                "rekomendasi_awal": rec,
                "human_decision": decision,
            }}
        return {"final_result": {
            "keputusan_akhir": "ditolak_petani",
            "eksekusi": None,
            "rekomendasi_awal": rec,
            "human_decision": decision,
        }}
    return act
