"""Unit tests end-to-end untuk Irrigation Specialist Agent Sub-graph (dokumen 17 §4.2).

Menguji:
1. Alur pengumpulan data sensor via mock MCP tools (moisture, cuaca, prediksi hujan).
2. Analisis kebutuhan air & pembangkitan rekomendasi SIRAM (kering).
3. Pembangkitan rekomendasi TUNDA / JANGAN_SIRAM (lembab / hujan).
4. Verifikasi sensor_data, tool_call_log, dan agent_trace.
5. Snapshot testing: membandingkan hasil rekomendasi dengan ground truth terdefinisi.
"""
import asyncio

import pytest

from src.agent.irrigation.graph import build_irrigation_subgraph
from src.agent.nodes import AgentRuntime
from tests.conftest import ScriptedLLM


# Ground truth snapshot untuk skenario tanah kering
GROUND_TRUTH_IRRIGATION_SIRAM = {
    "tipe": "irigasi",
    "keputusan": "SIRAM",
    "duration_min": 25,
    "zona": 1,
}

GROUND_TRUTH_IRRIGATION_TUNDA = {
    "tipe": "irigasi",
    "keputusan": "TUNDA",
    "duration_min": None,
    "zona": 2,
}


def test_irrigation_agent_siram_flow(mock_tools_dict):
    """Skenario tanah kering: tool gathering -> analisis -> keputusan SIRAM 25 menit."""
    script = [
        # Gather Turn 1: panggil tool get_soil_moisture
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t_moist"}]},
        # Gather Turn 2: panggil tool predict_rain
        {"tool_calls": [{"name": "predict_rain", "args": {}, "id": "t_rain"}]},
        # Gather Turn 3: ringkasan data terkumpul
        {"content": "DATA TERKUMPUL: Moisture 18.5%, peluang hujan 10%"},
        # Analyze Node: format terstruktur
        {
            "content": (
                "KEPUTUSAN: SIRAM\n"
                "DURASI_MENIT: 25\n"
                "ZONA: 1\n"
                "ALASAN: Tanah zona 1 sangat kering (18.5%) berada di bawah batas kritis dan tidak ada prediksi hujan.\n"
                "DETAIL: - moisture: 18.5%\n- prob_rain: 10%"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_irrigation_subgraph(runtime)

    initial_state = {
        "query": "Apakah zona 1 perlu disiram hari ini?",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }

    result = asyncio.run(subgraph.ainvoke(initial_state))

    # 1. Verifikasi rekomendasi
    rec = result["recommendation"]
    assert rec["tipe"] == "irigasi"
    assert rec["keputusan"] == "SIRAM"
    assert rec["duration_min"] == 25
    assert rec["zona"] == 1
    assert "sangat kering" in rec["alasan"]

    # 2. Snapshot comparison dengan ground truth
    for key, expected_val in GROUND_TRUTH_IRRIGATION_SIRAM.items():
        assert rec[key] == expected_val, f"Mismatch pada snapshot key: {key}"

    # 3. Verifikasi sensor data terkumpul
    assert "get_soil_moisture" in result["sensor_data"]
    assert "predict_rain" in result["sensor_data"]

    # 4. Verifikasi tool_call_log
    tool_names = [call["tool"] for call in result["tool_call_log"]]
    assert "get_soil_moisture" in tool_names
    assert "predict_rain" in tool_names

    # 5. Verifikasi agent trace
    trace_agents = [t["agent"] for t in result["agent_trace"]]
    assert "irrigation" in trace_agents


def test_irrigation_agent_tunda_flow(mock_tools_dict):
    """Skenario potensi hujan tinggi: rekomendasi TUNDA penyiraman."""
    script = [
        {"tool_calls": [{"name": "predict_rain", "args": {}, "id": "t_rain"}]},
        {"content": "DATA TERKUMPUL: Peluang hujan 85% lebat"},
        {
            "content": (
                "KEPUTUSAN: TUNDA\n"
                "ZONA: 2\n"
                "ALASAN: Diprediksi akan turun hujan lebat dalam 3 jam ke depan.\n"
                "DETAIL: - prob_rain_today: 85%"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_irrigation_subgraph(runtime)

    initial_state = {
        "query": "Cek penyiraman lahan zona 2",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 2,
        "agent_trace": [],
    }

    result = asyncio.run(subgraph.ainvoke(initial_state))

    rec = result["recommendation"]
    assert rec["keputusan"] == "TUNDA"
    assert rec["duration_min"] is None
    assert rec["zona"] == 2

    for key, expected_val in GROUND_TRUTH_IRRIGATION_TUNDA.items():
        assert rec[key] == expected_val


def test_irrigation_agent_jangan_siram_flow(mock_tools_dict):
    """Skenario kelembaban tanah masih optimal: keputusan JANGAN_SIRAM."""
    script = [
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 3}, "id": "t_m"}]},
        {"content": "DATA TERKUMPUL: Kelembaban 72% optimal"},
        {
            "content": (
                "KEPUTUSAN: JANGAN_SIRAM\n"
                "ZONA: 3\n"
                "ALASAN: Tanah zona 3 masih sangat lembab (72%), tidak memerlukan air tambahan.\n"
                "DETAIL: - moisture: 72%"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_irrigation_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Apakah zona 3 perlu disiram?",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 3,
        "agent_trace": [],
    }))

    assert result["recommendation"]["keputusan"] == "JANGAN_SIRAM"
    assert result["recommendation"]["duration_min"] is None


def test_irrigation_agent_unparseable_output_handling(mock_tools_dict):
    """Jika LLM mengembalikan format bebas/tidak sesuai pola, tangani secara graceful."""
    script = [
        {"content": "DATA TERKUMPUL"},
        {"content": "Menurut saya tanahnya masih bagus, sebaiknya dipantau saja besok pagi."},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_irrigation_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Kondisi zona 1 bagaimana?",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }))

    rec = result["recommendation"]
    assert rec["keputusan"] == "TIDAK_TERPARSE"
    assert "sebaiknya dipantau" in rec["mentah"]
