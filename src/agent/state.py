"""Definisi State untuk Custom StateGraph agent pertanian."""
from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    # input
    query: str
    thread_id: str

    # hasil klasifikasi hybrid (dokumen 16 §4)
    query_type: str                 # irigasi | penyakit | pemupukan | umum
    zone_hint: int                  # zona terdeteksi dari query (default 1)
    candidate_tools: list[str]      # subset nama tools kandidat utk gather

    # percakapan LLM (reducer add_messages — dipakai ToolNode)
    messages: Annotated[list, add_messages]
    tool_rounds: int                # guard anti-loop: jumlah ronde tool call

    # data & keputusan
    sensor_data: dict               # ringkasan hasil tool call utk UI HITL
    tool_call_log: list[dict]       # tracer: nama/args/durasi tiap tool call
    recommendation: dict            # {keputusan, duration_min?, zona?, referensi?}
    explanation: str

    # Human-in-the-Loop
    human_decision: dict | None     # {action: approve|modify|reject, modified_params?}

    # output akhir
    final_result: dict | None
