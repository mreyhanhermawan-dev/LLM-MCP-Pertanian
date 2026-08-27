"""MCP Server utama — AI Agent Pertanian Cerdas.

9 tools terdaftar via FastMCP (SDK resmi `mcp`). Transport stdio:
jalankan dengan `python -u server.py`. JANGAN print ke stdout di modul ini —
stdout khusus protokol JSON-RPC 2.0 (quirk Windows stdio transport).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from src.config import NASA_LON, NASA_LAT  # noqa: E402
from src.mcp_server import data_tools, knowledge_tools  # noqa: E402

mcp = FastMCP(
    "pertanian",
    instructions=(
        "Server tools asisten pertanian: data sensor-simulasi, cuaca historis "
        "NASA POWER, riwayat irigasi, eksekusi irigasi simulasi, dan pencarian "
        "knowledge base agronomi."
    ),
)

# ------------------------------- 📊 Data Tools -------------------------------
@mcp.tool()
def get_soil_moisture(zone: int) -> str:
    """Kelembaban tanah zona tertentu sebagai persen ketersediaan air tersedia.

    Sumber: Water Balance Model (Hargreaves/FAO 56). Return JSON berisi
    moisture_pct, status (kering/agak_kering/lembab/sangat_lembab), dan deret
    7 hari terakhir.
    """
    return data_tools.get_soil_moisture(zone)


@mcp.tool()
def get_weather_current(location: str) -> str:
    """Estimasi cuaca terkini lokasi lahan (dari data historis NASA POWER).

    Bukan forecast real-time. Return temp_c, humidity_pct, rain_mm_24h,
    wind_ms, tanggal data, dan catatan umur data.
    """
    return data_tools.get_weather_current(location)


@mcp.tool()
def predict_rain(hours_ahead: int) -> str:
    """Probabilitas hujan (0-1) dalam beberapa jam ke depan.

    Metodologi: frekuensi hujan klimatologis bulan berjalan + persistence
    kemarin. Gunakan sebelum merekomendasikan irigasi.
    """
    return data_tools.predict_rain(hours_ahead)


@mcp.tool()
def get_irrigation_history(zone: int, days: int) -> str:
    """Riwayat irigasi/hujan efektif zona dalam N hari terakhir."""
    return data_tools.get_irrigation_history(zone, days)


@mcp.tool()
def get_crop_info(zone: int) -> str:
    """Info tanaman zona: jenis, varietas, fase pertumbuhan, Kc saat ini,
    kebutuhan air harian (mm), umur tanam, dan parameter FAO 56."""
    return data_tools.get_crop_info(zone)


@mcp.tool()
def execute_irrigation(zone: int, duration_min: int) -> str:
    """EKSEKUSI SIMULASI irigasi zona selama duration_min menit (1-240).

    Hanya boleh dipanggil SETELAH persetujuan manusia (Human-in-the-Loop).
    Mencatat log ke database dengan volume estimasi liter.
    """
    return data_tools.execute_irrigation(zone, duration_min)


# ---------------------------- 📚 Knowledge Tools -----------------------------
@mcp.tool()
def search_knowledge_base(query: str) -> str:
    """Cari informasi di dokumen pengetahuan pertanian (penyakit, pemupukan,
    irigasi, kalender tanam). Return cuplikan dokumen relevan."""
    return knowledge_tools.search_knowledge_base(query)


@mcp.tool()
def get_disease_info(crop: str, symptoms: str) -> str:
    """Cari cuplikan dokumen penyakit tanaman berdasarkan gejala yang diamati.

    Diagnosis disintesis agent dari hasil pencarian, bukan oleh tool ini.
    """
    return knowledge_tools.get_disease_info(crop, symptoms)


@mcp.tool()
def get_fertilizer_guide(crop: str, phase: str) -> str:
    """Cari panduan pemupukan (jenis pupuk, dosis, waktu) per tanaman dan fase."""
    return knowledge_tools.get_fertilizer_guide(crop, phase)


if __name__ == "__main__":
    mcp.settings.host = "localhost"  # no-op utk stdio, hindari warning
    mcp.run(transport="stdio")
