import json
import sys
from pathlib import Path
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.nodes import AgentRuntime


class ScriptedLLM(BaseChatModel):
    """Return AIMessage berurutan dari skrip untuk pengujian deterministik & offline."""
    script: list = []
    counter: int = 0

    def _call(self, messages, stop=None, run_manager=None, **kwargs):
        idx = self.counter
        self.counter = idx + 1
        item = self.script[min(idx, len(self.script) - 1)]
        return AIMessage(
            content=item.get("content", ""),
            tool_calls=item.get("tool_calls") or [],
        )

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._call(messages)
        return ChatResult(generations=[ChatGeneration(message=msg)])


def mock_get_soil_moisture(zone: int = 1) -> str:
    """Mock get_soil_moisture."""
    return json.dumps({"status": "ok", "zone": zone, "moisture_pct": 18.5, "moisture_status": "kering", "unit": "%"})


def mock_get_weather_current(location: str = "lahan") -> str:
    """Mock get_weather_current."""
    return json.dumps({"status": "ok", "lokasi": location, "temp_c": 31.0, "humidity_pct": 65, "wind_ms": 2.1, "rain_mm_24h": 0.0})


def mock_predict_rain(location: str = "lahan") -> str:
    """Mock predict_rain."""
    return json.dumps({"status": "ok", "lokasi": location, "prob_rain_today_pct": 10.0, "prob_rain_tomorrow_pct": 15.0})


def mock_get_irrigation_history(zone: int = 1, days: int = 7) -> str:
    """Mock get_irrigation_history."""
    return json.dumps({"status": "ok", "zone": zone, "history": [{"date": "2026-09-04", "duration_min": 20, "volume_l": 400}]})


def mock_get_crop_info(zone: int = 1) -> str:
    """Mock get_crop_info."""
    return json.dumps({"status": "ok", "zone": zone, "crop": "padi", "phase": "vegetatif", "age_days": 25})


def mock_execute_irrigation(zone: int, duration_min: int) -> str:
    """Mock execute_irrigation."""
    return json.dumps({
        "status": "ok",
        "aksi": "irigasi_simulasi",
        "zone": zone,
        "duration_min": duration_min,
        "volume_liter": duration_min * 20.0,
    })


def mock_search_knowledge_base(query: str, top_k: int = 3) -> str:
    """Mock search_knowledge_base."""
    return json.dumps({
        "status": "ok",
        "query": query,
        "results": [{"title": "Panduan Padi", "snippet": "Pengendalian hama dan penyakit padi."}],
    })


def mock_get_disease_info(crop: str, symptoms: str = "") -> str:
    """Mock get_disease_info."""
    return json.dumps({
        "status": "ok",
        "crop": crop,
        "symptoms": symptoms,
        "penyakit": "Bercak Coklat (Brown Spot)",
        "pathogen": "Bipolaris oryzae",
        "gejala": "Bercak coklat oval pada pelepah dan helai daun",
        "pengendalian": "Gunakan fungisida mancozeb dan rotasi tanaman",
    })


def mock_get_fertilizer_guide(crop: str, phase: str = "vegetatif") -> str:
    """Mock get_fertilizer_guide."""
    return json.dumps({
        "status": "ok",
        "crop": crop,
        "fase": phase,
        "rekomendasi": "Urea 100 kg/ha dan NPK 150 kg/ha",
        "cara": "Tugal di samping tanaman dengan kedalaman 5 cm",
    })


@pytest.fixture
def mock_tools_dict():
    """Koleksi 9 tools MCP dengan response JSON statis untuk testing offline."""
    return {
        "get_soil_moisture": StructuredTool.from_function(mock_get_soil_moisture, name="get_soil_moisture"),
        "get_weather_current": StructuredTool.from_function(mock_get_weather_current, name="get_weather_current"),
        "predict_rain": StructuredTool.from_function(mock_predict_rain, name="predict_rain"),
        "get_irrigation_history": StructuredTool.from_function(mock_get_irrigation_history, name="get_irrigation_history"),
        "get_crop_info": StructuredTool.from_function(mock_get_crop_info, name="get_crop_info"),
        "execute_irrigation": StructuredTool.from_function(mock_execute_irrigation, name="execute_irrigation"),
        "search_knowledge_base": StructuredTool.from_function(mock_search_knowledge_base, name="search_knowledge_base"),
        "get_disease_info": StructuredTool.from_function(mock_get_disease_info, name="get_disease_info"),
        "get_fertilizer_guide": StructuredTool.from_function(mock_get_fertilizer_guide, name="get_fertilizer_guide"),
    }


@pytest.fixture
def make_scripted_runtime(mock_tools_dict):
    """Factory fixture untuk membuat AgentRuntime dengan ScriptedLLM dan static mock tools."""
    def _create(script: list):
        llm = ScriptedLLM(script=script)
        return AgentRuntime(llm=llm, tools_by_name=mock_tools_dict)
    return _create

