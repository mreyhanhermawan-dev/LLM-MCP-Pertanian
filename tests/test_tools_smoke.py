"""Smoke test 9 tools MCP (dipanggil langsung, tanpa protokol stdio)."""
import json

from src.mcp_server import data_tools, knowledge_tools


def _parse(s):
    obj = json.loads(s)
    assert obj["status"] == "ok"
    return obj


def test_get_soil_moisture():
    out = _parse(data_tools.get_soil_moisture(1))
    assert 0 <= out["moisture_pct"] <= 100
    assert out["moisture_status"] in ("kering", "agak_kering", "lembab",
                                      "sangat_lembab")


def test_get_weather_current():
    out = _parse(data_tools.get_weather_current("Jatinangor"))
    assert -10 <= out["temp_c"] <= 50
    assert out["rain_mm_24h"] >= 0


def test_predict_rain():
    out = _parse(data_tools.predict_rain(6))
    assert 0 <= out["probability"] <= 1
    assert out["hours_ahead"] == 6


def test_irrigation_history():
    out = _parse(data_tools.get_irrigation_history(1, 14))
    assert out["jumlah_event"] >= 0
    assert isinstance(out["events"], list)


def test_get_crop_info():
    out = _parse(data_tools.get_crop_info(2))
    assert out["crop"] == "jagung"
    assert out["phase"] in ("vegetatif_awal", "vegetatif", "generatif", "pemasakan")
    assert 0.1 <= out["kc_current"] <= 1.5


def test_execute_irrigation_valid_and_invalid():
    out = _parse(data_tools.execute_irrigation(3, 15))
    assert out["aksi"] == "irigasi_simulasi"
    assert out["volume_liter"] == 300.0
    bad = json.loads(data_tools.execute_irrigation(3, 999))
    assert bad["status"] == "ditolak"


def test_search_knowledge_base():
    out = json.loads(knowledge_tools.search_knowledge_base("daun padi bercak coklat"))
    assert out["jumlah_hasil"] > 0
    assert any("Padi" in r["title"] for r in out["results"])


def test_disease_info():
    out = json.loads(knowledge_tools.get_disease_info("jagung", "daun bergaris putih kerdil"))
    assert len(out["matches"]) > 0
    assert any("Jagung" in m["title"] or "bulai" in m["snippet"].lower()
               for m in out["matches"])


def test_fertilizer_guide():
    out = json.loads(knowledge_tools.get_fertilizer_guide("jagung", "vegetatif"))
    assert len(out["matches"]) > 0
