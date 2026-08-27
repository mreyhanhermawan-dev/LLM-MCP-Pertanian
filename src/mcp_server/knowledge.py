"""Knowledge base helpers: kamus sinonim Indonesia + pencarian FTS5.

Menjawab keterbatasan tokenizer unicode61 (tanpa stemming bahasa Indonesia):
query diperluas dengan sinonim sebelum MATCH, plus fallback LIKE.
"""
from src.config import DB_PATH
from src.mcp_server.database import get_connection

# Kamus sinonim statis — diperluas sesuai kebutuhan dokumen KB
SYNONYMS: dict[str, list[str]] = {
    "siram": ["irigasi", "penyiraman", "menyiram"],
    "menyiram": ["siram", "irigasi"],
    "irigasi": ["penyiraman", "siram"],
    "air": ["irigasi", "kelembaban"],
    "kering": ["kekeringan", "stres air", "depletion"],
    "layu": ["layu", "kering", "stres air"],
    "menguning": ["klorosis", "kuning"],
    "pupuk": ["pemupukan", "hara"],
    "pemupukan": ["pupuk", "urea", "hara"],
    "urea": ["nitrogen"],
    "hama": ["pengganggu", "serangga"],
    "wereng": ["hama", "vektor"],
    "ulat": ["hama", "larva"],
    "penyakit": ["patogen", "jamur", "infeksi"],
    "bercak": ["bercak daun"],
    "karat": ["karat daun", "puccinia"],
    "blas": ["pyricularia"],
    "tungro": ["virus", "wereng hijau"],
    "mulsa": ["mulching", "konservasi"],
    "fase": ["fase pertumbuhan", "umur tanaman"],
    "generatif": ["berbunga", "malai", "silking"],
    "vegetatif": ["pertumbuhan awal", "anakan"],
}

STOPWORDS = {"apa", "apakah", "bagaimana", "kenapa", "mengapa", "yang", "di",
             "ke", "dari", "untuk", "dan", "atau", "itu", "ini", "ada", "saat",
             "jika", "kalau", "bila", "pada", "dengan", "saya", "tanaman"}


def expand_query(query: str, max_terms: int = 8) -> list[str]:
    """Kembalikan daftar term unik: kata asli (non-stopword) + sinonimnya."""
    q = query.lower()
    terms: list[str] = []
    for phrase, syns in SYNONYMS.items():
        if phrase in q:
            terms.append(phrase)
            terms.extend(syns)
    for tok in query.split():
        t = tok.strip(".,?!()\"'").lower()
        if len(t) >= 3 and t not in STOPWORDS and t not in terms:
            terms.append(t)
            terms.extend(SYNONYMS.get(t, []))
    # dedupe, urut terpanjang dulu agar frasa dicari lebih dulu
    seen, uniq = set(), []
    for t in terms:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq[:max_terms]


def _fts_match_string(terms: list[str]) -> str:
    quoted = [f'"{t.replace(chr(34), "")}"' for t in terms]
    return " OR ".join(quoted)


def search_knowledge(query: str, limit: int = 4) -> tuple[list[dict], list[str]]:
    """Cari dokumen KB. Return (results, expanded_terms).

    Strategi: FTS5 MATCH dengan sinonim -> jika kosong, fallback LIKE.
    """
    terms = expand_query(query)
    match = _fts_match_string(terms)
    with get_connection() as conn:
        try:
            rows = conn.execute(
                """SELECT d.doc_id, d.title,
                          snippet(documents_fts, 1, '[', ']', ' ... ', 12) AS snip
                   FROM documents_fts fts
                   JOIN documents d ON d.rowid = documents_fts.rowid
                   WHERE documents_fts MATCH ?
                   ORDER BY bm25(documents_fts) LIMIT ?""",
                (match, limit),
            ).fetchall()
        except Exception:  # MATCH tidak valid -> fallback
            rows = []
        if not rows and terms:
            like = " OR ".join(["content LIKE ?"] * len(terms))
            rows = conn.execute(
                f"""SELECT doc_id, title,
                           substr(content, 1, 200) AS snip
                    FROM documents WHERE {like} LIMIT ?""",
                (*[f"%{t}%" for t in terms], limit),
            ).fetchall()
        return (
            [{"doc_id": r["doc_id"], "title": r["title"], "snippet": r["snip"]}
             for r in rows],
            terms,
        )
