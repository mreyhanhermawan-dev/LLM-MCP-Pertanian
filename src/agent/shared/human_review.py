"""Node Human-in-the-Loop (HITL) interrupt di Parent Graph (dokumen 17 §3, §5)."""
from typing import Any
from langgraph.types import interrupt


async def human_review(state: dict[str, Any]) -> dict[str, Any]:
    """⏸ HITL pause — payload interrupt = apa yang dilihat petani di dashboard.

    Disertai field 'agent_used' agar petani tahu agent mana yang memberikan rekomendasi.
    """
    agent_used = state.get("routed_to") or state.get("query_type") or "general"
    decision: dict = interrupt({
        "question": "Setujui rekomendasi berikut?",
        "agent_used": agent_used,
        "query_type": state.get("query_type", agent_used),
        "recommendation": state.get("recommendation"),
        "explanation": state.get("explanation"),
        "supporting_data": state.get("sensor_data"),
    })
    return {"human_decision": decision}
