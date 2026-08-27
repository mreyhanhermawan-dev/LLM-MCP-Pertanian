"""Ingest dokumen knowledge base (.txt) ke SQLite FTS5.

Jalankan: python scripts/ingest_knowledge.py
Format dokumen: baris pertama tag [DOKUMEN DEMO...], lalu 'JUDUL:' dan 'TOPIK:'.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import DB_PATH, KB_DIR  # noqa: E402
from src.mcp_server.database import init_db  # noqa: E402


def parse_doc(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return None
    lines = text.strip().splitlines()
    title, topic = path.stem, "umum"
    body_start = 0
    for i, line in enumerate(lines):
        if line.startswith("JUDUL:"):
            title = line.split(":", 1)[1].strip()
            body_start = max(body_start, i + 1)
        elif line.startswith("TOPIK:"):
            topic = line.split(":", 1)[1].strip()
            body_start = max(body_start, i + 1)
    content = "\n".join(lines[body_start:]).strip()
    return {"doc_id": path.stem, "title": title, "topic": topic, "content": content}


def main():
    init_db()
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    n = 0
    for path in sorted(KB_DIR.glob("*.txt")):
        doc = parse_doc(path)
        if not doc:
            continue
        conn.execute(
            "INSERT OR REPLACE INTO documents (doc_id, title, topic, content) "
            "VALUES (?, ?, ?, ?)",
            (doc["doc_id"], doc["title"], doc["topic"], doc["content"]),
        )
        n += 1
        print(f"+ {doc['doc_id']} — {doc['title']}")
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    conn.close()
    print(f"Ingest selesai: {n} baru, total {count} dokumen di {DB_PATH}")


if __name__ == "__main__":
    main()
