"""Modul Tracer & Pelacak Latensi per Komponen (dokumen 17 §4, §6).

Mencatat latensi terpisah untuk:
- router (keyword vs LLM fallback)
- gather (percakapan LLM pengumpul data)
- tools (eksekusi masing-masing MCP tool)
- analyze (penalaran & pembentukan output spesialis)
"""
import time
from datetime import datetime
from typing import Any


class ComponentTimer:
    """Context manager untuk mencatat latensi eksekusi komponen dalam milidetik (ms)."""

    def __init__(self, component_name: str):
        self.component_name = component_name
        self.start_time: float = 0.0
        self.end_time: float = 0.0
        self.duration_ms: float = 0.0

    def __enter__(self):
        self.start_time = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.perf_counter()
        self.duration_ms = round((self.end_time - self.start_time) * 1000, 2)
        return False


def record_tool_call(
    tool_name: str,
    args: dict[str, Any],
    duration_ms: float = 0.0,
    status: str = "ok",
    raw_result: str = "",
    agent_name: str = "",
) -> dict[str, Any]:
    """Membentuk entri log standar untuk tool_call_log dengan nama agen spesialis."""
    return {
        "agent_name": agent_name,
        "tool": tool_name,
        "args": args,
        "duration_ms": round(duration_ms, 2),
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "status": status,
        "output_preview": str(raw_result)[:200] if raw_result else "",
    }


def export_trace_logs(
    logs: list[dict[str, Any]],
    output_dir: Any,
    basename: str = "agent_trace_log",
) -> tuple[Any, Any]:
    """Ekspor log tool call / tracing ke format CSV dan JSON untuk analisis skripsi."""
    import csv
    import json
    from pathlib import Path

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    json_file = out_path / f"{basename}.json"
    csv_file = out_path / f"{basename}.csv"

    # 1. Simpan JSON
    json_file.write_text(json.dumps(logs, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2. Simpan CSV
    if logs:
        fieldnames = ["timestamp", "agent_name", "tool", "duration_ms", "status", "args", "output_preview"]
        with csv_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for entry in logs:
                row = dict(entry)
                if isinstance(row.get("args"), dict):
                    row["args"] = json.dumps(row["args"], ensure_ascii=False)
                writer.writerow(row)
    else:
        csv_file.write_text("timestamp,agent_name,tool,duration_ms,status,args,output_preview\n", encoding="utf-8")

    return json_file, csv_file


def calculate_latency_breakdown(agent_trace: list[dict[str, Any]]) -> dict[str, float]:
    """Menghitung total latensi per fase/komponen dari riwayat agent_trace."""
    breakdown = {
        "router_ms": 0.0,
        "gather_ms": 0.0,
        "tools_ms": 0.0,
        "analyze_ms": 0.0,
        "total_ms": 0.0,
    }

    for entry in agent_trace:
        # Jika trace dari router
        if entry.get("agent") == "router":
            breakdown["router_ms"] += float(entry.get("duration_ms", 0.0))
        # Jika trace spesialis memiliki rincian komponen
        if "gather_duration_ms" in entry:
            breakdown["gather_ms"] += float(entry.get("gather_duration_ms", 0.0))
        if "analyze_duration_ms" in entry:
            breakdown["analyze_ms"] += float(entry.get("analyze_duration_ms", 0.0))
        if "tools_duration_ms" in entry:
            breakdown["tools_ms"] += float(entry.get("tools_duration_ms", 0.0))
        elif entry.get("agent") != "router":
            # Fallback jika hanya tercatat total durasi spesialis
            breakdown["analyze_ms"] += float(entry.get("duration_ms", 0.0))

    breakdown["total_ms"] = round(
        breakdown["router_ms"] + breakdown["gather_ms"] + breakdown["tools_ms"] + breakdown["analyze_ms"],
        2,
    )
    for k in breakdown:
        breakdown[k] = round(breakdown[k], 2)

    return breakdown
