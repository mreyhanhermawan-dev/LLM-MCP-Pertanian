"""FastAPI backend — bridge dashboard <-> LangGraph agent (HITL pause/resume).

Jalankan: .venv\\Scripts\\python.exe -m uvicorn src.api.main:app --reload
"""
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.agent.parent_graph import (
    MultiAgentSession,
    extract_final,
    extract_interrupt,
)
from src.config import ROOT_DIR
from src.mcp_server.database import get_irrigation_history, list_zones

session: MultiAgentSession | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global session
    async with MultiAgentSession() as s:
        session = s
        yield
    session = None



app = FastAPI(title="AI Agent Pertanian Cerdas",
              description="LangGraph + MCP + Human-in-the-Loop",
              version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


class QueryIn(BaseModel):
    query: str


class DecisionIn(BaseModel):
    action: str                     # approve | modify | reject
    modified_params: dict | None = None


@app.post("/api/query")
async def post_query(body: QueryIn):
    """Mulai analisis agent. Berhenti di HITL jika rekomendasi irigasi."""
    assert session is not None
    thread_id = uuid.uuid4().hex[:12]
    try:
        result = await session.start(body.query, thread_id)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Agent gagal: {e}") from e

    payload = extract_interrupt(result)
    routed_to = (
        (payload.get("agent_used") if payload else None)
        or result.get("routed_to")
        or "general"
    )
    if payload:
        return {
            "status": "menunggu_persetujuan",
            "thread_id": thread_id,
            "routed_to": routed_to,
            "review": payload,
        }
    final = extract_final(result) or {}
    return {
        "status": "selesai",
        "thread_id": thread_id,
        "routed_to": routed_to,
        "result": final,
        "explanation": (final.get("rekomendasi_awal") or {}).get("jawaban") or "",
    }


@app.post("/api/approve/{thread_id}")
async def post_decision(thread_id: str, body: DecisionIn):
    assert session is not None
    if body.action not in ("approve", "modify", "reject"):
        raise HTTPException(400, "action harus approve|modify|reject")
    try:
        result = await session.resume(thread_id, {
            "action": body.action,
            "modified_params": body.modified_params,
        })
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Resume gagal (thread tidak valid?): {e}")
    payload = extract_interrupt(result)
    routed_to = (
        (payload.get("agent_used") if payload else None)
        or result.get("routed_to")
        or "general"
    )
    if payload:
        return {
            "status": "menunggu_persetujuan",
            "thread_id": thread_id,
            "routed_to": routed_to,
            "review": payload,
        }
    return {
        "status": "selesai",
        "thread_id": thread_id,
        "routed_to": routed_to,
        "result": extract_final(result),
    }



@app.get("/api/zones")
async def get_zones():
    from src.config import NASA_LAT
    from src.mcp_server.water_balance import simulate_moisture
    zones = []
    for z in list_zones():
        sim = simulate_moisture(z["zone_id"], NASA_LAT)
        zones.append({
            "zone_id": z["zone_id"], "name": z["name"], "crop": z["crop"],
            "variety": z["variety"], "area_m2": z["area_m2"],
            "moisture_pct": sim["moisture_pct"], "status": sim["status"],
        })
    return {"zones": zones}


@app.get("/api/zones/{zone_id}/history")
async def get_zone_history(zone_id: int, days: int = 14):
    rows = get_irrigation_history(zone_id, days=days)
    return {"zone_id": zone_id,
            "events": [{"tanggal": r["date_time"][:16], "aksi": r["action"],
                        "durasi_menit": r["duration_min"],
                        "volume_liter": r["volume_liters"],
                        "sumber": r["source"]} for r in rows]}


# Dashboard statis
app.mount("/", StaticFiles(directory=str(ROOT_DIR / "frontend"), html=True),
          name="dashboard")
