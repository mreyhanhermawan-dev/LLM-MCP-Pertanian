"""Unit tests untuk Router Agent (dokumen 17 §4.1)."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage

from src.agent.router.keywords import SPECIALIST_TOOLS, detect_zone, keyword_classify, normalize_category
from src.agent.router.node import make_router_node


@pytest.mark.parametrize(
    ("query", "expected_domain"),
    [
        # Irrigation queries (6 queries)
        ("Apakah zona 1 perlu disiram?", "irrigation"),
        ("Cek kelembaban tanah dan debit genangan", "irrigation"),
        ("Berapa debit air irigasi untuk petak ini?", "irrigation"),
        ("Kondisi tanah sangat kering dan butuh penyiraman segera", "irrigation"),
        ("Bagaimana kondisi kelembaban lahan hari ini?", "irrigation"),
        ("Apakah hari ini turun hujan di lahan zona 2?", "irrigation"),
        # Disease queries (6 queries)
        ("Daun padi berbercak coklat dan layu", "disease"),
        ("Ada serangan hama wereng coklat di petak sawah", "disease"),
        ("Tanaman jagung terserang bulai dan daun menguning", "disease"),
        ("Batang tanaman membusuk akibat infeksi jamur", "disease"),
        ("Daun keriting akibat hama thrips dan kutu daun", "disease"),
        ("Apakah ada gejala penyakit blas pada daun padi?", "disease"),
        # Fertilizer queries (6 queries)
        ("Berapa dosis pupuk urea untuk tanaman jagung?", "fertilizer"),
        ("Kapan waktu pemupukan NPK terbaik?", "fertilizer"),
        ("Tanaman tampak kerdil karena kekurangan unsur hara nitrogen", "fertilizer"),
        ("Rekomendasi takaran pupuk kompos untuk lahan cabai", "fertilizer"),
        ("Apakah tanaman mengalami defisiensi kalium?", "fertilizer"),
        ("Berapa kebutuhan pupuk sp36 per hektar?", "fertilizer"),
    ],
)
def test_keyword_classify_parametrized_10plus_queries(query, expected_domain):
    """Pengujian 10+ query ke domain yang benar melalui keyword matching (dokumen 17 §4.1)."""
    assert keyword_classify(query) == expected_domain


def test_keyword_classify_irrigation():
    assert keyword_classify("Apakah zona 1 perlu disiram?") == "irrigation"
    assert keyword_classify("Cek kelembaban tanah dan genangan air") == "irrigation"


def test_keyword_classify_disease():
    assert keyword_classify("Daun padi berbercak coklat dan layu") == "disease"
    assert keyword_classify("Ada hama wereng coklat di petak saya") == "disease"


def test_keyword_classify_fertilizer():
    assert keyword_classify("Berapa dosis pupuk urea untuk tanaman jagung?") == "fertilizer"
    assert keyword_classify("Kapan waktu pemupukan NPK terbaik?") == "fertilizer"


def test_keyword_classify_ambiguous():
    # Mengandung kata kunci dari 2 kategori -> harus return None untuk LLM fallback
    assert keyword_classify("Setelah disiram air apakah perlu diberi pupuk?") is None
    # Tanpa kata kunci -> harus return None
    assert keyword_classify("Halo selamat pagi") is None


@pytest.mark.parametrize(
    ("query", "expected_zone"),
    [
        ("Cek zona 2 sekarang", 2),
        ("kelembaban zona 5", 5),
        ("Kondisi ZONA 8 hari ini", 8),
        ("zona12 butuh air", 12),
        ("kondisi tanaman hari ini", 1),  # default jika tidak ada kata zona
    ],
)
def test_detect_zone_parametrized(query, expected_zone):
    assert detect_zone(query) == expected_zone


def test_normalize_category():
    assert normalize_category("irigasi") == "irrigation"
    assert normalize_category("penyakit") == "disease"
    assert normalize_category("pemupukan") == "fertilizer"
    assert normalize_category("umum") == "general"
    assert normalize_category("unknown_xyz") == "general"


def test_router_node_keyword_routing():
    runtime = MagicMock()
    node = make_router_node(runtime)

    state = {"query": "Zona 2 perlu disiram hari ini?"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "irrigation"
    assert result["routing_method"] == "keyword"
    assert result["routing_confidence"] == 1.0
    assert result["zone_hint"] == 2
    assert "get_soil_moisture" in result["candidate_tools"]
    assert len(result["agent_trace"]) == 1
    assert result["agent_trace"][0]["agent"] == "router"
    # LLM tidak boleh dipanggil jika keyword match
    runtime.llm.ainvoke.assert_not_called()


def test_router_node_llm_disambiguation_high_confidence():
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content='{"type": "disease", "confidence": 0.92}')
    )
    node = make_router_node(runtime)

    state = {"query": "Tanaman saya tampak kerdil dan aneh"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "disease"
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == 0.92
    assert "get_disease_info" in result["candidate_tools"]
    runtime.llm.ainvoke.assert_called_once()


def test_router_node_llm_low_confidence_fallback_to_general():
    runtime = MagicMock()
    # Confidence 0.4 di bawah ambang 0.6
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content='{"type": "fertilizer", "confidence": 0.40}')
    )
    node = make_router_node(runtime)

    state = {"query": "Bagaimana cara merawat tanaman"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_confidence"] == 0.40
    assert result["candidate_tools"] == SPECIALIST_TOOLS["general"]
    assert "execute_irrigation" not in result["candidate_tools"]


def test_router_node_llm_failure_fallback_to_general():
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(side_effect=TimeoutError("Ollama timeout"))
    node = make_router_node(runtime)

    state = {"query": "Pertanyaan tidak jelas"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_method"] == "fallback"
    assert result["routing_confidence"] <= 0.5

