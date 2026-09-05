"""Uji end-to-end agent multi-agent dengan LLM ASLI (Ollama qwen2.5:3b).

Membuktikan rantai penuh: Router → Specialist (gather + tool-calling dinamis
via MCP stdio) → analyze → interrupt HITL → approve → execute tercatat.

Jalankan: python scripts/test_agent_live.py [pertanyaan]
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agent.parent_graph import (
    MultiAgentSession, extract_final, extract_interrupt,
)



async def main():
    query = sys.argv[1] if len(sys.argv) > 1 else \
        "Apakah zona 2 perlu disiram hari ini?"
    print(f"Pertanyaan : {query}\n")

    async with MultiAgentSession() as sess:
        r1 = await sess.start(query, "live-test-1")
        payload = extract_interrupt(r1)

        if payload:
            rec = payload.get("recommendation", {})
            print("[HITL INTERRUPT] rekomendasi agent:")
            for k, v in rec.items():
                if v and k != "mentah":
                    print(f"   {k}: {str(v)[:200]}")
            tools_called = list((r1.get("sensor_data") or {}).keys())
            print(f"   tools MCP dipanggil: {tools_called}")
            print(f"   tool_call_log: {json.dumps(r1.get('tool_call_log'), ensure_ascii=False)[:400]}")
        else:
            final = extract_final(r1) or {}
            print("(selesai tanpa HITL -- jalur knowledge?)")
            print(str(final)[:500])
            return

        print("\n-> resume: approve ...")
        r2 = await sess.resume("live-test-1", {"action": "approve"})
        final = extract_final(r2)
        print(f"[hasil akhir]: {json.dumps(final, ensure_ascii=False)[:600]}")


if __name__ == "__main__":
    asyncio.run(main())
