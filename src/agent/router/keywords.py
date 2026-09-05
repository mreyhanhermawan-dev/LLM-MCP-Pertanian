"""Keywords dan candidate tools untuk Router Agent (dokumen 17 §4.1, §6)."""
import re

# Kamus kata kunci per spesialisasi (dokumen 17 §4.1)
ROUTING_KEYWORDS: dict[str, list[str]] = {
    "irrigation": [
        "siram", "irigasi", "air", "kering", "basah", "moisture",
        "kelembaban tanah", "penyiraman", "genangan", "debit",
        "kelembaban", "hujan", "pengairan", "mengairi", "drainase",
        "pompa", "toren", "kekeringan"
    ],
    "disease": [
        "penyakit", "hama", "busuk", "layu", "bercak", "kuning",
        "wereng", "ulat", "jamur", "virus", "bakteri", "gejala",
        "karat", "bulai", "blas", "tungro", "thrips", "kutu", "menguning",
        "fungisida", "insektisida", "pestisida", "kutu kebul", "patogen", "keriting daun"
    ],
    "fertilizer": [
        "pupuk", "pemupukan", "npk", "urea", "kompos", "nutrisi",
        "unsur hara", "defisiensi", "kekurangan", "dosis", "hara",
        "sp36", "kcl", "nitrogen", "fosfor", "kalium",
        "pupuk kandang", "phonska", "za", "pembenah tanah", "organik", "rabuk"
    ],
}

# Pemetaan sinonim/alias nama kategori (Indonesian <-> English)
CATEGORY_ALIASES: dict[str, str] = {
    "irigasi": "irrigation",
    "irrigation": "irrigation",
    "penyakit": "disease",
    "disease": "disease",
    "pemupukan": "fertilizer",
    "fertilizer": "fertilizer",
    "umum": "general",
    "general": "general",
}

# Distribusi tools per agent spesialis (dokumen 17 §6)
SPECIALIST_TOOLS: dict[str, list[str]] = {
    "irrigation": [
        "get_soil_moisture", "get_weather_current", "predict_rain",
        "get_irrigation_history", "get_crop_info", "execute_irrigation"
    ],
    "disease": [
        "get_crop_info", "get_disease_info", "search_knowledge_base"
    ],
    "fertilizer": [
        "get_crop_info", "get_fertilizer_guide", "search_knowledge_base"
    ],
    "general": [
        "get_soil_moisture", "get_weather_current", "predict_rain",
        "get_irrigation_history", "get_crop_info", "execute_irrigation",
        "search_knowledge_base", "get_disease_info", "get_fertilizer_guide"
    ],
}


def normalize_category(cat: str) -> str:
    """Normalisasi nama kategori ke format standar Bahasa Inggris (dokumen 17)."""
    return CATEGORY_ALIASES.get(cat.strip().lower(), "general")


def keyword_classify(query: str) -> str | None:
    """Klasifikasi cepat deterministik via keyword matching.

    Returns:
        "irrigation" | "disease" | "fertilizer" jika tepat 1 kategori cocok.
        None jika tidak ada kecocokan atau multi-match (ambigu -> butuh LLM).
    """
    q = query.lower()
    hits: dict[str, int] = {}
    for cat, kws in ROUTING_KEYWORDS.items():
        count = sum(1 for kw in kws if kw in q)
        if count > 0:
            hits[cat] = count

    if len(hits) == 1:
        return next(iter(hits.keys()))
    return None


def detect_zone(query: str) -> int:
    """Ekstrak petunjuk zona dari query pengguna (default: 1)."""
    m = re.search(r"zona\s*(\d+)", query.lower())
    return int(m.group(1)) if m else 1
