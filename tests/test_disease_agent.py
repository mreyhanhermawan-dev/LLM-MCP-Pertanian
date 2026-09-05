"""Unit tests end-to-end untuk Disease Specialist Agent Sub-graph (dokumen 17 §4.3).

Menguji:
1. Alur pemanggilan tool get_disease_info & search_knowledge_base via mock MCP tools.
2. Pembangkitan diagnosis penyakit dan rekomendasi pengendalian (kultur teknis, fungisida/pestisida).
3. Ekstraksi referensi knowledge base ke dalam list.
4. Pencatatan trace agen 'disease' dan call log.
5. Snapshot testing: memvalidasi kecocokan payload diagnosis dengan ground truth.
"""
import asyncio

import pytest

from src.agent.disease.graph import build_disease_subgraph
from src.agent.nodes import AgentRuntime
from tests.conftest import ScriptedLLM


GROUND_TRUTH_DISEASE_BERCAK = {
    "tipe": "penyakit",
    "diagnosis": "Penyakit Bercak Daun Coklat (Brown Spot)",
    "zona": 1,
}

GROUND_TRUTH_PEST_WERENG = {
    "tipe": "penyakit",
    "diagnosis": "Hama Wereng Batang Coklat (Nilaparvata lugens)",
    "zona": 2,
}


def test_disease_agent_bercak_coklat_flow(mock_tools_dict):
    """Skenario diagnosis penyakit bercak coklat pada daun padi."""
    script = [
        # Gather Turn 1: cek info tanaman di zona 1
        {"tool_calls": [{"name": "get_crop_info", "args": {"zone": 1}, "id": "t_crop"}]},
        # Gather Turn 2: cari informasi penyakit bercak
        {
            "tool_calls": [
                {"name": "get_disease_info", "args": {"crop": "padi", "symptoms": "bercak coklat"}, "id": "t_dis"}
            ]
        },
        # Gather Turn 3: data terkumpul
        {"content": "DATA TERKUMPUL: Ditemukan pathogen Bipolaris oryzae penyebab bercak coklat."},
        # Analyze Node: output terstruktur
        {
            "content": (
                "DIAGNOSIS: Penyakit Bercak Daun Coklat (Brown Spot)\n"
                "ALASAN: Gejala bercak oval coklat pada pelepah dan helai daun padi fase vegetatif disebabkan jamur Bipolaris oryzae.\n"
                "PENGENDALIAN: Bersihkan gulma di pematang sawah, atur jarak tanam legowo, dan aplikasikan fungisida berbahan aktif mancozeb.\n"
                "REFERENSI: Panduan Penyakit Padi; Standar Proteksi Tanaman Kementan"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_disease_subgraph(runtime)

    initial_state = {
        "query": "Daun padi saya di zona 1 ada bercak coklat dan kering",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }

    result = asyncio.run(subgraph.ainvoke(initial_state))

    # 1. Verifikasi rekomendasi
    rec = result["recommendation"]
    assert rec["tipe"] == "penyakit"
    assert "Bercak Daun Coklat" in rec["diagnosis"]
    assert "mancozeb" in rec["saran_aksi"]
    assert len(rec["referensi"]) == 2
    assert "Panduan Penyakit Padi" in rec["referensi"][0]

    # 2. Snapshot comparison
    for key, val in GROUND_TRUTH_DISEASE_BERCAK.items():
        assert rec[key] == val

    # 3. Verifikasi data tool tersimpan
    assert "get_crop_info" in result["sensor_data"] or "get_disease_info" in result["sensor_data"]
    assert len(result["tool_call_log"]) == 2

    # 4. Verifikasi agent trace
    traces = [t["agent"] for t in result["agent_trace"]]
    assert "disease" in traces


def test_disease_agent_wereng_pest_flow(mock_tools_dict):
    """Skenario diagnosis serangan hama wereng coklat via search_knowledge_base."""
    script = [
        {
            "tool_calls": [
                {"name": "search_knowledge_base", "args": {"query": "wereng batang coklat"}, "id": "t_kb"}
            ]
        },
        {"content": "DATA TERKUMPUL: Gejala daun menguning dan mengering seperti terbakar (hopperburn)."},
        {
            "content": (
                "DIAGNOSIS: Hama Wereng Batang Coklat (Nilaparvata lugens)\n"
                "ALASAN: Koloni wereng mengisap cairan batang menyebabkan daun menguning dan terbakar (hopperburn).\n"
                "PENGENDALIAN: Keringkan lahan secara berkala dan gunakan insektisida sistemik pymetrozine bila populasi di atas ambang batas ekonomi.\n"
                "REFERENSI: Panduan PHT Wereng Padi"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_disease_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Banyak wereng coklat di pangkal batang zona 2",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 2,
        "agent_trace": [],
    }))

    rec = result["recommendation"]
    assert rec["diagnosis"] == GROUND_TRUTH_PEST_WERENG["diagnosis"]
    assert rec["zona"] == 2
    assert "pymetrozine" in rec["saran_aksi"]
    assert rec["referensi"] == ["Panduan PHT Wereng Padi"]


def test_disease_agent_fallback_parsing(mock_tools_dict):
    """Output tanpa tag DIAGNOSIS harus mengembalikan default diagnosis observasi lapangan."""
    script = [
        {"content": "DATA TERKUMPUL"},
        {"content": "Sebaiknya ambil sampel daun dan bawa ke penyuluh pertanian setempat."},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_disease_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Tanaman layu",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }))

    rec = result["recommendation"]
    assert rec["diagnosis"] == "Diagnosis memerlukan observasi lapangan"
    assert rec["referensi"] == []
