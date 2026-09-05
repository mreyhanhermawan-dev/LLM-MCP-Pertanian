"""Node eksekusi tindakan setelah persetujuan manusia (dokumen 17 §5)."""
import json
from typing import Any


def make_act_node(runtime: Any):
    """Membangun node act untuk mengeksekusi rekomendasi irigasi atau mencatat penolakan."""

    async def act(state: dict[str, Any]) -> dict[str, Any]:
        decision = state.get("human_decision") or {"action": "reject"}
        action = decision.get("action", "reject")
        rec = state.get("recommendation", {})
        rec_type = rec.get("tipe", "")

        if action in ("approve", "modify") and rec_type == "irigasi":
            zona = int(rec.get("zona", state.get("zone_hint", 1)))
            duration = int(rec.get("duration_min", 20))
            if action == "modify":
                mod = decision.get("modified_params") or {}
                zona = int(mod.get("zona", zona))
                duration = int(mod.get("duration_min", duration))

            exec_tool = runtime.tools_by_name.get("execute_irrigation")
            if exec_tool is None:
                raise RuntimeError("Tool execute_irrigation tidak tersedia di runtime")

            raw = await exec_tool.ainvoke({"zone": zona, "duration_min": duration})
            try:
                if isinstance(raw, list) and raw and isinstance(raw[0], dict) and "text" in raw[0]:
                    executed = json.loads(raw[0]["text"])
                elif isinstance(raw, dict):
                    executed = raw
                else:
                    executed = json.loads(str(raw))
            except Exception:  # noqa: BLE001
                executed = {"raw": raw, "duration_min": duration, "zona": zona}

            return {
                "final_result": {
                    "keputusan_akhir": (
                        "dieksekusi_dengan_perubahan" if action == "modify" else "dieksekusi"
                    ),
                    "eksekusi": executed,
                    "rekomendasi_awal": rec,
                    "human_decision": decision,
                    "agent_used": state.get("routed_to", "irrigation"),
                }
            }

        return {
            "final_result": {
                "keputusan_akhir": "ditolak_petani",
                "eksekusi": None,
                "rekomendasi_awal": rec,
                "human_decision": decision,
                "agent_used": state.get("routed_to", "general"),
            }
        }

    return act
