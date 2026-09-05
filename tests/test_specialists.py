"""Unit tests untuk 4 sub-graph specialist agent (dokumen 17 §4, §11)."""
import asyncio

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool

from src.agent.disease.graph import build_disease_subgraph
from src.agent.fertilizer.graph import build_fertilizer_subgraph
from src.agent.general.graph import build_general_subgraph
from src.agent.irrigation.graph import build_irrigation_subgraph
from src.agent.nodes import AgentRuntime
from src.mcp_server import data_tools, knowledge_tools


class ScriptedLLM(BaseChatModel):
    """Return AIMessage berurutan dari skrip untuk pengujian deterministik."""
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


def fake_tool(fn, name):
    return StructuredTool.from_function(fn, name=name, description=f"fake {name}")


def get_mock_runtime(script: list):
    llm = ScriptedLLM(script=script)
    tools = {
        "get_soil_moisture": fake_tool(data_tools.get_soil_moisture, "get_soil_moisture"),
        "get_weather_current": fake_tool(data_tools.get_weather_current, "get_weather_current"),
        "predict_rain": fake_tool(data_tools.predict_rain, "predict_rain"),
        "get_irrigation_history": fake_tool(data_tools.get_irrigation_history, "get_irrigation_history"),
        "get_crop_info": fake_tool(data_tools.get_crop_info, "get_crop_info"),
        "execute_irrigation": fake_tool(data_tools.execute_irrigation, "execute_irrigation"),
        "search_knowledge_base": fake_tool(knowledge_tools.search_knowledge_base, "search_knowledge_base"),
        "get_disease_info": fake_tool(knowledge_tools.get_disease_info, "get_disease_info"),
        "get_fertilizer_guide": fake_tool(knowledge_tools.get_fertilizer_guide, "get_fertilizer_guide"),
    }
    return AgentRuntime(llm=llm, tools_by_name=tools)


def test_irrigation_subgraph_flow():
    script = [
        # Ronde 1: tool call moisture
        {"tool_calls": [{"name": "get_soil_moisture", "args": {"zone": 1}, "id": "t1"}]},
        # Ronde 2: ringkasan data
        {"content": "DATA TERKUMPUL: moisture 19% (kering)"},
        # Analyze: output terstruktur irigasi
        {"content": "KEPUTUSAN: SIRAM\nDURASI_MENIT: 25\nZONA: 1\nALASAN: Tanah sangat kering.\nDETAIL: moisture 19%"},
    ]
    rt = get_mock_runtime(script)
    sg = build_irrigation_subgraph(rt)

    state = {"query": "Zona 1 perlu disiram?", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(sg.ainvoke(state))

    assert "recommendation" in result
    assert result["recommendation"]["keputusan"] == "SIRAM"
    assert result["recommendation"]["duration_min"] == 25
    assert result["recommendation"]["zona"] == 1
    assert "get_soil_moisture" in result["sensor_data"]
    assert any(t["agent"] == "irrigation" for t in result["agent_trace"])


def test_disease_subgraph_flow():
    script = [
        # Ronde 1: tool call get_disease_info
        {"tool_calls": [{"name": "get_disease_info", "args": {"crop": "padi", "symptoms": "bercak"}, "id": "t1"}]},
        # Ronde 2: data terkumpul
        {"content": "DATA TERKUMPUL: ditemukan penyakit bercak coklat"},
        # Analyze: diagnosis & pengendalian
        {"content": "DIAGNOSIS: Penyakit Bercak Coklat Padi\nALASAN: Gejala bercak pada daun padi.\nPENGENDALIAN: Bersihkan gulma dan gunakan fungisida.\nREFERENSI: Panduan Padi"},
    ]
    rt = get_mock_runtime(script)
    sg = build_disease_subgraph(rt)

    state = {"query": "Daun padi saya bercak coklat", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(sg.ainvoke(state))

    assert "recommendation" in result
    assert "Bercak Coklat" in result["recommendation"]["diagnosis"]
    assert "fungisida" in result["recommendation"]["saran_aksi"]
    assert any(t["agent"] == "disease" for t in result["agent_trace"])


def test_fertilizer_subgraph_flow():
    script = [
        # Ronde 1: tool call fertilizer guide
        {"tool_calls": [{"name": "get_fertilizer_guide", "args": {"crop": "jagung", "phase": "vegetatif"}, "id": "t1"}]},
        # Ronde 2: data terkumpul
        {"content": "DATA TERKUMPUL: panduan urea jagung"},
        # Analyze: rekomendasi pupuk
        {"content": "REKOMENDASI PUPUK: Urea 100 kg/ha dan NPK 150 kg/ha\nALASAN: Fase vegetatif butuh nitrogen tinggi.\nDETAIL: Aplikasikan dengan cara tugal di samping tanaman.\nREFERENSI: Panduan Jagung"},
    ]
    rt = get_mock_runtime(script)
    sg = build_fertilizer_subgraph(rt)

    state = {"query": "Dosis pupuk jagung vegetatif", "messages": [], "tool_rounds": 0, "zone_hint": 2}
    result = asyncio.run(sg.ainvoke(state))

    assert "recommendation" in result
    assert "Urea" in result["recommendation"]["rekomendasi_pupuk"]
    assert "tugal" in result["recommendation"]["saran_aksi"]
    assert any(t["agent"] == "fertilizer" for t in result["agent_trace"])


def test_general_subgraph_flow():
    script = [
        {"content": "DATA TERKUMPUL: informasi umum"},
        {"content": "JAWABAN: Rotasi tanaman sangat baik untuk menjaga kesuburan tanah.\nALASAN: Memutus siklus hama dan menyeimbangkan hara.\nDETAIL: Tanam legum setelah padi."},
    ]
    rt = get_mock_runtime(script)
    sg = build_general_subgraph(rt)

    state = {"query": "Apa manfaat rotasi tanaman?", "messages": [], "tool_rounds": 0, "zone_hint": 1}
    result = asyncio.run(sg.ainvoke(state))

    assert "recommendation" in result
    assert "Rotasi tanaman" in result["recommendation"]["jawaban"]
    assert any(t["agent"] == "general" for t in result["agent_trace"])
