"""Unit tests end-to-end untuk Fertilizer Specialist Agent Sub-graph (dokumen 17 §4.4).

Menguji:
1. Alur pengumpulan panduan pupuk via mock MCP tools (get_crop_info, get_fertilizer_guide).
2. Pembangkitan rekomendasi pemupukan berimbang (dosis Urea/NPK per fase).
3. Ekstraksi detail cara aplikasi (tugal/kocor) dan referensi teknis.
4. Pencatatan trace agen 'fertilizer' dan call log.
5. Snapshot testing: memvalidasi kecocokan rekomendasi pupuk dengan ground truth.
"""
import asyncio

import pytest

from src.agent.fertilizer.graph import build_fertilizer_subgraph
from src.agent.nodes import AgentRuntime
from tests.conftest import ScriptedLLM


GROUND_TRUTH_FERTILIZER_JAGUNG = {
    "tipe": "pemupukan",
    "rekomendasi_pupuk": "Urea 100 kg/ha dan NPK Phonska 150 kg/ha",
    "zona": 2,
}

GROUND_TRUTH_FERTILIZER_PADI = {
    "tipe": "pemupukan",
    "rekomendasi_pupuk": "Urea 75 kg/ha dan NPK 100 kg/ha",
    "zona": 1,
}


def test_fertilizer_agent_jagung_vegetatif_flow(mock_tools_dict):
    """Skenario rekomendasi dosis pupuk tanaman jagung fase vegetatif."""
    script = [
        # Gather Turn 1: ambil info komoditas & fase tanaman di zona 2
        {"tool_calls": [{"name": "get_crop_info", "args": {"zone": 2}, "id": "t_crop"}]},
        # Gather Turn 2: ambil panduan pupuk jagung vegetatif
        {
            "tool_calls": [
                {
                    "name": "get_fertilizer_guide",
                    "args": {"crop": "jagung", "phase": "vegetatif"},
                    "id": "t_guide",
                }
            ]
        },
        # Gather Turn 3: data terkumpul
        {"content": "DATA TERKUMPUL: Panduan pemupukan jagung vegetatif umur 25 HST."},
        # Analyze Node: output terstruktur
        {
            "content": (
                "REKOMENDASI PUPUK: Urea 100 kg/ha dan NPK Phonska 150 kg/ha\n"
                "ALASAN: Pada fase vegetatif aktif (25 HST), tanaman jagung membutuhkan asupan nitrogen tinggi untuk pembentukan vegetatif dan perakaran yang kuat.\n"
                "DETAIL: Aplikasikan dengan cara tugal 5-7 cm di samping pangkal batang tanaman, lalu tutup dengan tanah saat kondisi tanah lembab.\n"
                "REFERENSI: Panduan Budidaya Jagung Balitsereal; Rekomendasi Pemupukan Spesifik Lokasi"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_fertilizer_subgraph(runtime)

    initial_state = {
        "query": "Berapa dosis pupuk jagung saya di zona 2 saat ini?",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 2,
        "agent_trace": [],
    }

    result = asyncio.run(subgraph.ainvoke(initial_state))

    # 1. Verifikasi rekomendasi
    rec = result["recommendation"]
    assert rec["tipe"] == "pemupukan"
    assert rec["rekomendasi_pupuk"] == GROUND_TRUTH_FERTILIZER_JAGUNG["rekomendasi_pupuk"]
    assert rec["zona"] == 2
    assert "nitrogen" in rec["alasan"].lower()
    assert "tugal" in rec["saran_aksi"].lower()
    assert len(rec["referensi"]) == 2

    # 2. Snapshot comparison
    for key, val in GROUND_TRUTH_FERTILIZER_JAGUNG.items():
        assert rec[key] == val

    # 3. Verifikasi sensor data & tool call log
    assert "get_crop_info" in result["sensor_data"] or "get_fertilizer_guide" in result["sensor_data"]
    assert len(result["tool_call_log"]) == 2

    # 4. Verifikasi agent trace
    traces = [t["agent"] for t in result["agent_trace"]]
    assert "fertilizer" in traces


def test_fertilizer_agent_padi_generatif_flow(mock_tools_dict):
    """Skenario pemupukan susulan tanaman padi fase primordial/generatif."""
    script = [
        {
            "tool_calls": [
                {
                    "name": "get_fertilizer_guide",
                    "args": {"crop": "padi", "phase": "generatif"},
                    "id": "t_padi_fert",
                }
            ]
        },
        {"content": "DATA TERKUMPUL: Panduan pemupukan padi susulan kedua."},
        {
            "content": (
                "REKOMENDASI PUPUK: Urea 75 kg/ha dan NPK 100 kg/ha\n"
                "ALASAN: Fase primordial membutuhkan kalium dan nitrogen seimbang untuk pengisian bulir padi.\n"
                "DETAIL: Tabur merata pada kondisi macak-macak (tanah basah tanpa genangan tinggi).\n"
                "REFERENSI: Panduan Pemupukan Padi Sawah Kementan"
            )
        },
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_fertilizer_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Kapan pemupukan kedua padi zona 1?",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }))

    rec = result["recommendation"]
    assert rec["rekomendasi_pupuk"] == GROUND_TRUTH_FERTILIZER_PADI["rekomendasi_pupuk"]
    assert rec["zona"] == 1
    assert "macak-macak" in rec["saran_aksi"]
    assert rec["referensi"] == ["Panduan Pemupukan Padi Sawah Kementan"]


def test_fertilizer_agent_fallback_parsing(mock_tools_dict):
    """Output tanpa format REKOMENDASI PUPUK harus memberikan pesan default aman."""
    script = [
        {"content": "DATA TERKUMPUL"},
        {"content": "Sebaiknya lakukan uji tanah dengan PUTS (Perangkat Uji Tanah Sawah) terlebih dahulu."},
    ]

    llm = ScriptedLLM(script=script)
    runtime = AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    subgraph = build_fertilizer_subgraph(runtime)

    result = asyncio.run(subgraph.ainvoke({
        "query": "Beri saran pupuk",
        "messages": [],
        "tool_rounds": 0,
        "zone_hint": 1,
        "agent_trace": [],
    }))

    rec = result["recommendation"]
    assert rec["rekomendasi_pupuk"] == "Konsultasikan jenis pupuk sesuai ketersediaan"
    assert "PUTS" in rec["alasan"]
