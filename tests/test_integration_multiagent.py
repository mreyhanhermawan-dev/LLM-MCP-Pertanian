"""Integration tests alur penuh Multi-Agent Pertanian Cerdas (dokumen 17 §3, §5, §11).

Menguji alur end-to-end:
Query -> Router (keyword / LLM fallback)
      -> Specialist Sub-graph (gather -> tools -> analyze)
      -> Human-in-the-Loop (⏸ interrupt human_review)
      -> Tindakan Petani (approve / modify / reject)
      -> Act Node -> Status Final.
"""
import asyncio
from typing import Any

import pytest
from langgraph.types import Command

from src.agent.nodes import AgentRuntime
from src.agent.parent_graph import (
    build_parent_graph,
    extract_final,
    extract_interrupt,
    make_config,
)
from tests.conftest import ScriptedLLM


def start_flow(graph: Any, query: str, thread_id: str) -> dict[str, Any]:
    """Mulai eksekusi parent graph hingga mencapai interrupt human_review."""
    cfg = make_config(thread_id)
    return asyncio.run(
        graph.ainvoke(
            {"query": query, "messages": [], "tool_rounds": 0, "agent_trace": []},
            config=cfg,
        )
    )


def resume_flow(graph: Any, thread_id: str, decision: dict[str, Any]) -> dict[str, Any]:
    """Lanjutkan eksekusi parent graph dengan keputusan petani."""
    return asyncio.run(
        graph.ainvoke(Command(resume=decision), config=make_config(thread_id))
    )


def test_integration_irrigation_approve_flow(mock_tools_dict):
    """Integrasi alur irigasi: query -> router (keyword) -> sub-graph irigasi -> HITL approve -> act."""
    script = [
        # Sub-graph gather: panggil soil moisture & predict rain
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        {"tool_calls": [{"name": "predict_rain", "args": {}, "id": "t2"}]},
        {"content": "DATA TERKUMPUL: Tanah kering 18.5%, peluang hujan 10%"},
        # Sub-graph analyze
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 30\n"
                "ZONA: 1\n"
                "ALASAN: Tanah zona 1 kering dan memerlukan irigasi 30 menit.\n"
                "DETAIL: - moisture: 18.5%"
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-irrigation-approve"

    # 1. Mulai parent graph
    result_start = start_flow(graph, "Apakah zona 1 perlu disiram hari ini?", thread_id)

    # 2. Verifikasi interrupt
    payload = extract_interrupt(result_start)
    assert payload is not None, "Graph harus pause di human_review"
    assert payload["agent_used"] == "irrigation"
    assert payload["recommendation"]["keputusan"] == "SIRAM"
    assert payload["recommendation"]["duration_min"] == 30
    assert payload["recommendation"]["zona"] == 1

    # 3. Resume dengan persetujuan petani (approve)
    result_resume = resume_flow(graph, thread_id, {"action": "approve"})
    final = extract_final(result_resume)

    assert final is not None
    assert final["keputusan_akhir"] == "dieksekusi"
    assert final["eksekusi"]["status"] == "ok"
    assert final["eksekusi"]["duration_min"] == 30
    assert final["agent_used"] == "irrigation"

    # 4. Verifikasi trace berurutan: router -> irrigation
    traces = result_resume.get("agent_trace", [])
    assert len(traces) >= 2
    assert traces[0]["agent"] == "router"
    assert traces[1]["agent"] == "irrigation"


def test_integration_irrigation_modify_flow(mock_tools_dict):
    """Integrasi alur modifikasi irigasi oleh petani: durasi diubah dari 30 menit menjadi 15 menit."""
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 2}, "id": "t1"}]},
        {"content": "DATA TERKUMPUL: Tanah kering di zona 2"},
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 30\n"
                "ZONA: 2\n"
                "ALASAN: Tanah zona 2 kering.\n"
                "DETAIL: - moisture 20%"
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-irrigation-modify"

    start_flow(graph, "Kondisi kelembaban zona 2 butuh disiram?", thread_id)

    # Resume dengan parameter yang diubah oleh petani
    result_resume = resume_flow(
        graph,
        thread_id,
        {"action": "modify", "modified_params": {"duration_min": 15, "zona": 2}},
    )
    final = extract_final(result_resume)

    assert final["keputusan_akhir"] == "dieksekusi_dengan_perubahan"
    assert final["eksekusi"]["duration_min"] == 15
    assert final["eksekusi"]["zone"] == 2
    assert final["agent_used"] == "irrigation"


def test_integration_irrigation_reject_flow(mock_tools_dict):
    """Integrasi alur penolakan irigasi oleh petani."""
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        {"content": "DATA TERKUMPUL"},
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 20\n"
                "ZONA: 1\n"
                "ALASAN: Tanah agak kering.\n"
                "DETAIL: - moisture 24%"
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-irrigation-reject"

    start_flow(graph, "Apakah zona 1 perlu disiram?", thread_id)

    # Resume dengan reject
    result_resume = resume_flow(graph, thread_id, {"action": "reject", "alasan": "Pipa sedang diperbaiki"})
    final = extract_final(result_resume)

    assert final["keputusan_akhir"] == "ditolak_petani"
    assert final["eksekusi"] is None
    assert final["agent_used"] == "irrigation"


def test_integration_disease_flow(mock_tools_dict):
    """Integrasi alur spesialis penyakit: query -> router -> disease sub-graph -> HITL -> final."""
    script = [
        {"tool_calls": [{"name": "get_disease_info", "args": {"crop": "padi", "symptoms": "bercak coklat"}, "id": "t_d"}]},
        {"content": "DATA TERKUMPUL: Terdeteksi bercak coklat Bipolaris oryzae"},
        {
            "content": (
                "DIAGNOSIS: Penyakit Bercak Daun Coklat\n"
                "ALASAN: Bintik oval coklat pada daun padi fase vegetatif.\n"
                "PENGENDALIAN: Aplikasikan fungisida mancozeb dan sanitasi lahan.\n"
                "REFERENSI: Panduan Padi Kementan"
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-disease-full"

    result_start = start_flow(graph, "Daun padi saya di zona 1 kena bercak coklat", thread_id)
    payload = extract_interrupt(result_start)

    assert payload is not None
    assert payload["agent_used"] == "disease"
    assert "Bercak Daun Coklat" in payload["recommendation"]["diagnosis"]
    assert "mancozeb" in payload["recommendation"]["saran_aksi"]

    result_resume = resume_flow(graph, thread_id, {"action": "approve"})
    final = extract_final(result_resume)

    assert final["agent_used"] == "disease"
    assert final["rekomendasi_awal"]["tipe"] == "penyakit"


def test_integration_fertilizer_flow(mock_tools_dict):
    """Integrasi alur spesialis pupuk: query -> router -> fertilizer sub-graph -> HITL -> final."""
    script = [
        {"tool_calls": [{"name": "get_fertilizer_guide", "args": {"crop": "jagung", "phase": "vegetatif"}, "id": "t_f"}]},
        {"content": "DATA TERKUMPUL: Rekomendasi pupuk jagung vegetatif"},
        {
            "content": (
                "REKOMENDASI PUPUK: Urea 100 kg/ha dan NPK 150 kg/ha\n"
                "ALASAN: Kebutuhan hara nitrogen untuk fase vegetatif.\n"
                "DETAIL: Tugal 5 cm di samping tanaman.\n"
                "REFERENSI: Panduan Pemupukan Jagung"
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-fertilizer-full"

    result_start = start_flow(graph, "Berapa dosis pupuk urea untuk tanaman jagung di zona 2?", thread_id)
    payload = extract_interrupt(result_start)

    assert payload is not None
    assert payload["agent_used"] == "fertilizer"
    assert "Urea" in payload["recommendation"]["rekomendasi_pupuk"]

    result_resume = resume_flow(graph, thread_id, {"action": "approve"})
    final = extract_final(result_resume)

    assert final["agent_used"] == "fertilizer"
    assert final["rekomendasi_awal"]["tipe"] == "pemupukan"


def test_integration_general_llm_fallback_flow(mock_tools_dict):
    """Integrasi query sapaan/umum tanpa keyword: router fallback via LLM ke general sub-graph."""
    script = [
        # 1. Router memanggil LLM karena query tidak punya keyword spesifik
        {"content": '{"type": "general", "confidence": 0.95}'},
        # 2. General sub-graph gather
        {"content": "DATA TERKUMPUL: Informasi umum pertanian"},
        # 3. General sub-graph analyze
        {
            "content": (
                "JAWABAN: Rotasi tanaman dan pengomposan sangat baik untuk menjaga kesuburan lahan.\n"
                "ALASAN: Memutus siklus hama dan memperkaya mikroba tanah.\n"
                "DETAIL: Lakukan pergiliran tanaman legum setelah padi."
            )
        },
    ]

    runtime = AgentRuntime(llm=ScriptedLLM(script=script), tools_by_name=mock_tools_dict)
    graph = build_parent_graph(runtime)
    thread_id = "test-thread-general-full"

    result_start = start_flow(graph, "Halo selamat pagi, bagaimana tips menjaga kesuburan tanah?", thread_id)
    payload = extract_interrupt(result_start)

    assert payload is not None
    assert payload["agent_used"] == "general"
    assert "Rotasi tanaman" in payload["recommendation"]["jawaban"]

    result_resume = resume_flow(graph, thread_id, {"action": "approve"})
    final = extract_final(result_resume)

    assert final["agent_used"] == "general"
    assert final["rekomendasi_awal"]["tipe"] == "umum"
