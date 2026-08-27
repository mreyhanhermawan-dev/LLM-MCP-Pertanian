"""3 Knowledge Tools MCP (pencarian dokumen pertanian via SQLite FTS5).

Ekspektasi jujur (dokumen 16 §7): tools ini MENGEMBALIKAN cuplikan dokumen
relevan; diagnosis/pemupukan disintesis oleh LLM agent dari cuplikan tersebut.
"""
import json

from src.mcp_server.knowledge import search_knowledge


def search_knowledge_base(query: str) -> str:
    """Cari informasi di dokumen pengetahuan pertanian."""
    results, terms = search_knowledge(query)
    return json.dumps({
        "query": query,
        "istilah_diperluas": terms,
        "jumlah_hasil": len(results),
        "results": results,
    }, ensure_ascii=False)


def get_disease_info(crop: str, symptoms: str) -> str:
    """Cuplikan dokumen penyakit untuk jenis tanaman + gejala yang diamati.

    Diagnosis akhir dilakukan LLM agent, bukan oleh tool ini.
    """
    results, terms = search_knowledge(f"penyakit {crop} {symptoms}", limit=5)
    return json.dumps({
        "crop": crop, "gejala_diamati": symptoms,
        "istilah_diperluas": terms,
        "matches": [{"title": r["title"], "snippet": r["snippet"]}
                    for r in results],
        "catatan": "cuplikan dokumen — diagnosis disintesis oleh agent",
    }, ensure_ascii=False)


def get_fertilizer_guide(crop: str, phase: str) -> str:
    """Cuplikan panduan pemupukan untuk tanaman pada fase tertentu."""
    results, terms = search_knowledge(f"pemupukan {crop} {phase}", limit=4)
    return json.dumps({
        "crop": crop, "fase": phase,
        "istilah_diperluas": terms,
        "matches": [{"title": r["title"], "snippet": r["snippet"]}
                    for r in results],
    }, ensure_ascii=False)
