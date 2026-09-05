"""Node Router Agent untuk Parent Graph (dokumen 17 §4.1)."""
import asyncio
import json
import re
import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.router.keywords import (
    SPECIALIST_TOOLS,
    detect_zone,
    keyword_classify,
    normalize_category,
)
from src.agent.router.prompts import ROUTER_SYSTEM_PROMPT
from src.config import LLM_TIMEOUT_S, ROUTER_CONFIDENCE_THRESHOLD


def make_router_node(runtime: Any):
    """Membangun node router yang menjalankan klasifikasi hybrid (keyword first, LLM fallback)."""

    async def router_node(state: dict) -> dict:
        t0 = time.perf_counter()
        query = state.get("query", "")
        zone = detect_zone(query)

        # 1. Cek keyword deterministik
        keyword_match = keyword_classify(query)

        if keyword_match:
            routed_to = keyword_match
            method = "keyword"
            confidence = 1.0
        else:
            # 2. LLM fallback untuk query ambigu / tanpa match
            try:
                resp = await asyncio.wait_for(
                    runtime.llm.ainvoke([
                        SystemMessage(content=ROUTER_SYSTEM_PROMPT),
                        HumanMessage(content=query),
                    ]),
                    timeout=LLM_TIMEOUT_S,
                )
                m = re.search(r"\{.*\}", resp.content, re.S)
                if m:
                    data = json.loads(m.group(0))
                    raw_type = normalize_category(str(data.get("type", "general")))
                    conf = float(data.get("confidence", 0.5))
                    method = "llm"

                    # Fallback ke general jika confidence di bawah ambang batas
                    if conf < ROUTER_CONFIDENCE_THRESHOLD or raw_type not in SPECIALIST_TOOLS:
                        routed_to = "general"
                        confidence = conf
                    else:
                        routed_to = raw_type
                        confidence = conf
                else:
                    routed_to, confidence, method = "general", 0.3, "fallback"
            except Exception:  # noqa: BLE001
                routed_to, confidence, method = "general", 0.3, "fallback"

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        trace_entry = {
            "agent": "router",
            "routed_to": routed_to,
            "method": method,
            "confidence": confidence,
            "duration_ms": duration_ms,
        }
        trace = list(state.get("agent_trace") or [])
        trace.append(trace_entry)

        return {
            "routed_to": routed_to,
            "routing_method": method,
            "routing_confidence": confidence,
            "agent_trace": trace,
            # Backward compatibility fields
            "query_type": routed_to,
            "zone_hint": zone,
            "candidate_tools": SPECIALIST_TOOLS.get(routed_to, SPECIALIST_TOOLS["general"]),
        }

    return router_node
