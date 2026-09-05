"""Factory pembuat StateGraph sub-graph specialist agent (dokumen 17 §4, §11).

Pola sub-graph identik di semua spesialis:
START -> gather -> conditional (tools vs analyze)
                 tools -> gather (loop max_iterations)
                 analyze -> END
"""
import asyncio
import json
import time
from typing import Any, Callable, Literal

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from src.agent.state import AgentState
from src.config import LLM_TIMEOUT_S, MAX_TOOL_ITERATIONS


def build_specialist_subgraph(
    runtime: Any,
    tool_names: list[str],
    gather_prompt_fn: Callable[[int, int], str],
    analyze_prompt: str,
    parse_output_fn: Callable[[str, int], dict[str, Any]],
    specialist_name: str,
    max_iterations: int = MAX_TOOL_ITERATIONS,
    llm_timeout_s: int = LLM_TIMEOUT_S,
):
    """Membangun sub-graph specialist agent yang terisolasi dengan tool subset dan prompt domain-specific."""
    tools = [runtime.tools_by_name[name] for name in tool_names if name in runtime.tools_by_name]
    bound_llm = runtime.llm.bind_tools(tools) if tools else runtime.llm

    # 1. Node gather
    async def gather_node(state: dict[str, Any]) -> dict[str, Any]:
        t0_gather = time.perf_counter()
        zone = state.get("zone_hint", 1)
        msgs = list(state.get("messages") or [])
        is_first_round = not msgs
        if is_first_round:
            msgs = [
                SystemMessage(content=gather_prompt_fn(zone, max_iterations)),
                HumanMessage(content=state["query"]),
            ]
        resp = await asyncio.wait_for(
            bound_llm.ainvoke(msgs),
            timeout=llm_timeout_s,
        )
        new_rounds = 1 if getattr(resp, "tool_calls", None) else 0
        gather_dur = round((time.perf_counter() - t0_gather) * 1000, 2)

        # Akumulasikan durasi gather
        prev_gather_ms = state.get("gather_duration_ms", 0.0)
        out_messages = [msgs[0], msgs[1], resp] if is_first_round else [resp]
        return {
            "messages": out_messages,
            "tool_rounds": state.get("tool_rounds", 0) + new_rounds,
            "gather_duration_ms": round(prev_gather_ms + gather_dur, 2),
        }

    # 2. Router setelah gather
    def route_after_gather(state: dict[str, Any]) -> Literal["tools", "analyze"]:
        msgs = state.get("messages") or []
        if not msgs:
            return "analyze"
        last = msgs[-1]
        has_calls = bool(getattr(last, "tool_calls", None))
        if has_calls and state.get("tool_rounds", 0) <= max_iterations:
            return "tools"
        return "analyze"

    # 3. Node analyze
    async def analyze_node(state: dict[str, Any]) -> dict[str, Any]:
        t0_analyze = time.perf_counter()
        transcript, sensor_data, call_log = [], {}, []

        for msg in state.get("messages") or []:
            if isinstance(msg, ToolMessage):
                transcript.append(f"[hasil {msg.name}] {msg.content[:600]}")
                try:
                    payload = json.loads(msg.content)
                except Exception:  # noqa: BLE001
                    payload = {"raw": str(msg.content)[:300]}
                sensor_data.setdefault(msg.name, []).append(payload)
            elif getattr(msg, "tool_calls", None):
                for tc in msg.tool_calls:
                    call_log.append({
                        "agent_name": specialist_name,
                        "tool": tc["name"],
                        "args": tc["args"],
                        "status": "ok",
                    })

        zone = state.get("zone_hint", 1)
        prompt_content = (
            f"Pertanyaan petani: {state['query']}\n\n"
            f"Data terkumpul dari tools MCP ({specialist_name}):\n"
            + ("\n".join(transcript) if transcript else "Tidak ada tool call.")
        )

        resp = await asyncio.wait_for(
            runtime.llm.ainvoke([
                SystemMessage(content=analyze_prompt),
                HumanMessage(content=prompt_content),
            ]),
            timeout=llm_timeout_s,
        )

        rec = parse_output_fn(resp.content, zone)
        rec["zona"] = rec.get("zona", zone)

        explanation = rec.get("alasan") or rec.get("jawaban") or resp.content

        analyze_dur_ms = round((time.perf_counter() - t0_analyze) * 1000, 2)
        gather_dur_ms = state.get("gather_duration_ms", 0.0)

        trace_entry = {
            "agent": specialist_name,
            "duration_ms": analyze_dur_ms,
            "gather_duration_ms": gather_dur_ms,
            "analyze_duration_ms": analyze_dur_ms,
            "tool_calls_count": len(call_log),
        }
        trace = list(state.get("agent_trace") or [])
        trace.append(trace_entry)

        from src.agent.tracer import calculate_latency_breakdown
        breakdown = calculate_latency_breakdown(trace)

        return {
            "recommendation": rec,
            "explanation": explanation,
            "sensor_data": sensor_data,
            "tool_call_log": call_log,
            "agent_trace": trace,
            "latency_breakdown": breakdown,
        }

    # Assembling sub-graph
    sg = StateGraph(AgentState)
    sg.add_node("gather", gather_node)
    sg.add_node("tools", ToolNode(tools))
    sg.add_node("analyze", analyze_node)

    sg.add_edge(START, "gather")
    sg.add_conditional_edges("gather", route_after_gather, {
        "tools": "tools",
        "analyze": "analyze",
    })
    sg.add_edge("tools", "gather")
    sg.add_edge("analyze", END)

    return sg.compile()
