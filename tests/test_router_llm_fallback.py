"""Unit tests untuk Router LLM Disambiguation dan Fallback Logic (dokumen 17 §4.1).

Menguji:
1. Query ambigu (multi-keyword / tanpa keyword) memicu LLM fallback.
2. LLM klasifikasi dengan high confidence (>= 0.6) berhasil merouting ke spesialis.
3. LLM klasifikasi dengan low confidence (< 0.6) otomatis fallback ke 'general' (9 tools).
4. LLM output malformed / non-JSON otomatis fallback ke 'general'.
5. LLM timeout / network failure ditangani graceful fallback ke 'general'.
6. LLM kategori tidak valid otomatis dinormalisasi / fallback ke 'general'.
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage

from src.agent.router.keywords import SPECIALIST_TOOLS, keyword_classify
from src.agent.router.node import make_router_node


def test_ambiguous_query_triggers_llm_disambiguation():
    """Query dengan kata kunci ambigu (misal air + pupuk) harus memanggil LLM."""
    query = "Setelah disiram air apakah besok perlu diberi pupuk NPK?"
    assert keyword_classify(query) is None, "Keyword classifier harus return None untuk multi-keyword"

    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content='{"type": "fertilizer", "confidence": 0.85}')
    )
    node = make_router_node(runtime)

    state = {"query": query}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "fertilizer"
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == 0.85
    assert result["candidate_tools"] == SPECIALIST_TOOLS["fertilizer"]
    runtime.llm.ainvoke.assert_called_once()


def test_greeting_no_keyword_triggers_llm():
    """Query sapaan tanpa kata kunci harus memicu LLM."""
    query = "Halo selamat pagi, bagaimana kondisi tanaman saya?"
    assert keyword_classify(query) is None

    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content='{"type": "general", "confidence": 0.90}')
    )
    node = make_router_node(runtime)

    result = asyncio.run(node({"query": query}))
    assert result["routed_to"] == "general"
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == 0.90
    assert result["candidate_tools"] == SPECIALIST_TOOLS["general"]
    assert "execute_irrigation" not in result["candidate_tools"]
    runtime.llm.ainvoke.assert_called_once()


@pytest.mark.parametrize(
    ("specialist_type", "confidence"),
    [
        ("irrigation", 0.75),
        ("disease", 0.88),
        ("fertilizer", 0.92),
    ],
)
def test_llm_high_confidence_routes_to_specialist(specialist_type, confidence):
    """LLM dengan confidence >= 0.6 mendelegasikan ke spesialis yang tepat."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content=f'{{"type": "{specialist_type}", "confidence": {confidence}}}')
    )
    node = make_router_node(runtime)

    state = {"query": "Konsultasi kondisi tanaman"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == specialist_type
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == confidence
    assert result["candidate_tools"] == SPECIALIST_TOOLS[specialist_type]


@pytest.mark.parametrize("low_confidence", [0.10, 0.40, 0.59])
def test_llm_low_confidence_fallback_to_general(low_confidence):
    """LLM dengan confidence di bawah ambang batas (0.6) harus fallback ke general."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content=f'{{"type": "irrigation", "confidence": {low_confidence}}}')
    )
    node = make_router_node(runtime)

    state = {"query": "Pertanyaan yang sangat tidak jelas"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == low_confidence
    assert result["candidate_tools"] == SPECIALIST_TOOLS["general"]
    assert "execute_irrigation" not in result["candidate_tools"]


def test_llm_markdown_wrapped_json_parsing():
    """LLM yang mengembalikan markdown code fence ```json ... ``` harus tetap terurai."""
    runtime = MagicMock()
    raw_content = """Berikut hasil analisis:
```json
{
  "type": "disease",
  "confidence": 0.87
}
```
Semoga membantu."""
    runtime.llm.ainvoke = AsyncMock(return_value=AIMessage(content=raw_content))
    node = make_router_node(runtime)

    state = {"query": "Ada daun terlihat aneh"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "disease"
    assert result["routing_method"] == "llm"
    assert result["routing_confidence"] == 0.87


def test_llm_malformed_json_fallback():
    """LLM yang mengembalikan respon tanpa JSON valid harus fallback ke general."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content="Maaf saya tidak tahu harus mengarahkan ke mana.")
    )
    node = make_router_node(runtime)

    state = {"query": "Pertanyaan acak"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_method"] == "fallback"
    assert result["routing_confidence"] == 0.3
    assert result["candidate_tools"] == SPECIALIST_TOOLS["general"]
    assert "execute_irrigation" not in result["candidate_tools"]


def test_llm_timeout_fallback():
    """Ketika pemanggilan LLM timeout, router harus fallback ke general tanpa melempar error."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(side_effect=TimeoutError("Request to LLM timed out"))
    node = make_router_node(runtime)

    state = {"query": "Query saat jaringan lambat"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_method"] == "fallback"
    assert result["routing_confidence"] <= 0.5


def test_llm_exception_fallback():
    """Ketika LLM offline/error koneksi, router harus menangani exception dengan aman."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(side_effect=ConnectionRefusedError("Ollama service not running"))
    node = make_router_node(runtime)

    state = {"query": "Kueri saat server mati"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["routing_method"] == "fallback"
    assert result["routing_confidence"] == 0.3


def test_llm_unknown_type_fallback():
    """Jika LLM mengembalikan domain yang tidak didukung, harus fallback ke general."""
    runtime = MagicMock()
    runtime.llm.ainvoke = AsyncMock(
        return_value=AIMessage(content='{"type": "astronomy", "confidence": 0.99}')
    )
    node = make_router_node(runtime)

    state = {"query": "Berapa jarak bumi ke matahari"}
    result = asyncio.run(node(state))

    assert result["routed_to"] == "general"
    assert result["candidate_tools"] == SPECIALIST_TOOLS["general"]
    assert "execute_irrigation" not in result["candidate_tools"]
