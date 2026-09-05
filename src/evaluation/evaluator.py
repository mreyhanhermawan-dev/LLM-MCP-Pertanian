"""Evaluator komparatif: Rule-Simple vs Rule-Multi vs (opsional) AI Agent Multi-Agent.

Statistik sesuai dokumen 17 §10.3–10.4:
- Accuracy + Wilson CI 95%
- McNemar exact test (berpasangan antar sistem)
- FP/FN: FP = siram saat tak perlu (boros); FN = irigasi terlewat (stres)
- Latency per skenario (agent)
- 🆕 Routing Accuracy: % query di-route ke specialist yang benar
- 🆕 Per-Agent Accuracy Breakdown: accuracy dipisah per specialist agent
- 🆕 Routing Latency: waktu Router Agent menentukan domain

Pemakaian:
    python -m src.evaluation.evaluator                 # baseline saja
    python -m src.evaluation.evaluator --agent         # + AI Agent (perlu Ollama)
    python -m src.evaluation.evaluator --limit 6       # subset cepat
"""
import argparse
import asyncio
import csv
import json
import math
import time
from pathlib import Path

from src.baseline.rule_agent import AGENTS
from src.evaluation.mock_injector import apply_scenario, reset_environment
from src.evaluation.scenarios import (
    ALL_IRIGASI, ALL_SCENARIOS, KNOWLEDGE, build_baseline_ctx,
)

RESULTS_DIR = Path(__file__).resolve().parent / "results"


# ------------------------------------------------------------- statistik
def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple:
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z ** 2 / n
    center = p + z ** 2 / (2 * n)
    spread = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2))
    low = max(0.0, (center - spread) / denom)
    high = min(1.0, (center + spread) / denom)
    return (low, high)


def mcnemar_exact(b: int, c: int) -> float:
    """Exact binomial p-value dua arah; b/c = jumlah pasangan beda hasil."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def classify_error(gt: str, pred: str) -> str:
    """TP | FP(siram saat tak perlu) | FN(terlewat) | CONFUSED(tunda-vs-jangan)."""
    if gt == pred:
        return "TP"
    if pred == "SIRAM" and gt != "SIRAM":
        return "FP"
    if pred != "SIRAM" and gt == "SIRAM":
        return "FN"
    return "CONFUSED"


# ------------------------------------------------------------- baseline
def run_baselines(scenarios) -> list[dict]:
    rows = []
    for name in ("rule_simple", "rule_multi"):
        correct = 0
        for sc in scenarios:
            ctx, _gen_kritis = build_baseline_ctx(sc)
            t0 = time.perf_counter()
            out = AGENTS[name](ctx)
            latency_ms = (time.perf_counter() - t0) * 1000
            pred = out["keputusan"]
            ok = pred == sc.gt_decision
            correct += ok
            rows.append({
                "sistem": name, "id": sc.id, "kategori": sc.kategori,
                "domain": sc.domain,
                "gt": sc.gt_decision, "prediksi": pred,
                "hasil": classify_error(sc.gt_decision, pred),
                "benar": int(ok), "latency_ms": round(latency_ms, 2),
                "durasi_menit": out.get("duration_min"),
            })
        lo, hi = wilson_ci(correct, len(scenarios))
        print(f"[{name}] accuracy {correct}/{len(scenarios)} "
              f"= {correct / len(scenarios):.1%} "
              f"(CI95 {lo:.1%}-{hi:.1%})")
    return rows


def compare_agents(rows) -> dict:
    """McNemar rule_simple vs rule_multi."""
    def by_sys(name):
        return {r["id"]: r["benar"] for r in rows if r["sistem"] == name}
    a, b = by_sys("rule_simple"), by_sys("rule_multi")
    only_a = sum(1 for k in a if a[k] and not b[k])
    only_b = sum(1 for k in a if b[k] and not a[k])
    p = mcnemar_exact(only_a, only_b)
    verdict = "signifikan" if p < 0.05 else "tidak signifikan"
    print(f"McNemar simple-vs-multi: b={only_a} c={only_b} "
          f"-> p={p:.4f} ({verdict})")
    return {"b_only_simple_benar": only_a,
            "c_only_multi_benar": only_b,
            "p_value": round(p, 4), "alpha": 0.05}


# ------------------------------------------------------------- agent (multi-agent)
async def run_knowledge_demo(session, scenarios_k) -> list[dict]:
    """Demo knowledge retrieval — metrik kasar keyword (bukan evaluasi ketat)."""
    from src.agent.parent_graph import extract_final
    rows = []
    for sc in scenarios_k:
        try:
            r = await session.start(sc.query, f"eval-kb-{sc.id}")
            final = extract_final(r) or {}
            routed_to = r.get("routed_to") or "general"
            answer = ((final.get("rekomendasi_awal") or {}).get("jawaban")
                      or "") + (final.get("explanation") or "")
            hits = [kw for kw in sc.expect_keywords
                    if kw.lower() in answer.lower()]
            rows.append({"id": sc.id, "query": sc.query,
                         "domain_gt": sc.domain,
                         "routed_to": routed_to,
                         "routing_benar": int(routed_to == sc.domain),
                         "keyword_diharapkan": sc.expect_keywords,
                         "keyword_ditemukan": hits,
                         "relevan": int(len(hits) > 0),
                         "jawaban": answer[:500]})
        except Exception as e:  # noqa: BLE001
            rows.append({"id": sc.id, "query": sc.query, "relevan": 0,
                         "routed_to": "error", "routing_benar": 0,
                         "jawaban": f"ERROR: {e}"})
        print(f"[kb {sc.id}] relevan={rows[-1]['relevan']} "
              f"routed={rows[-1].get('routed_to')}")
    return rows


async def run_agent_system(scenarios) -> list[dict]:
    """AI Agent Multi-Agent dengan auto-approve HITL; DB di-reset tiap skenario."""
    from src.agent.parent_graph import (
        MultiAgentSession, extract_final, extract_interrupt,
    )
    async with MultiAgentSession() as session:
        results = []
        for sc in scenarios:
            reset_environment()
            apply_scenario(sc)
            tid = f"eval-{sc.id}"
            t0 = time.perf_counter()
            try:
                r1 = await session.start(sc.query, tid)
                payload = extract_interrupt(r1)

                # Ambil informasi routing (dokumen 17 §10.3)
                routed_to = r1.get("routed_to") or "general"
                routing_method = r1.get("routing_method") or "unknown"
                routing_confidence = r1.get("routing_confidence") or 0.0
                agent_trace = r1.get("agent_trace") or []

                # Hitung routing latency dari agent_trace
                routing_latency_ms = 0.0
                for tr in agent_trace:
                    if tr.get("agent") == "router":
                        routing_latency_ms = float(
                            tr.get("duration_ms", 0.0))
                        break

                decision, log = None, []
                if payload:
                    decision = (payload.get("recommendation") or {}) \
                        .get("keputusan")
                    log = r1.get("tool_call_log") or []
                    await session.resume(tid, {"action": "approve"})
                else:
                    final = extract_final(r1) or {}
                    decision = (final.get("rekomendasi_awal") or {}) \
                        .get("keputusan")
                latency_s = time.perf_counter() - t0
                ok = decision == sc.gt_decision
                routing_ok = routed_to == sc.domain
                results.append({
                    "sistem": "ai_agent", "id": sc.id,
                    "kategori": sc.kategori,
                    "domain_gt": sc.domain,
                    "routed_to": routed_to,
                    "routing_benar": int(routing_ok),
                    "routing_method": routing_method,
                    "routing_confidence": round(routing_confidence, 2),
                    "routing_latency_ms": round(routing_latency_ms, 2),
                    "gt": sc.gt_decision, "prediksi": decision,
                    "hasil": (classify_error(sc.gt_decision, decision)
                              if decision else "NO_PARSE"),
                    "benar": int(ok),
                    "latency_ms": round(latency_s * 1000, 1),
                    "durasi_menit": None,
                    "tool_calls": json.dumps(log, ensure_ascii=False),
                })
                print(f"[agent {sc.id}] pred={decision} gt={sc.gt_decision} "
                      f"routed={routed_to}(gt={sc.domain}) "
                      f"({latency_s:.1f}s)")
            except Exception as e:  # noqa: BLE001
                results.append({
                    "sistem": "ai_agent", "id": sc.id,
                    "kategori": sc.kategori,
                    "domain_gt": sc.domain,
                    "routed_to": "error",
                    "routing_benar": 0,
                    "routing_method": "error",
                    "routing_confidence": 0.0,
                    "routing_latency_ms": -1,
                    "gt": sc.gt_decision,
                    "prediksi": "ERROR", "hasil": "ERROR", "benar": 0,
                    "latency_ms": -1, "durasi_menit": None,
                    "tool_calls": f"{type(e).__name__}: {e}",
                })
                print(f"[agent {sc.id}] ERROR: {type(e).__name__}: {e}")
    return results


# ------------------------------------------------------------- routing accuracy
def compute_routing_accuracy(agent_rows: list[dict]) -> dict:
    """Routing Accuracy (dokumen 17 §10.3): % query di-route ke agent yang benar."""
    total = len(agent_rows)
    correct = sum(r.get("routing_benar", 0) for r in agent_rows)
    lo, hi = wilson_ci(correct, total) if total else (0.0, 0.0)

    # Per-method breakdown
    keyword_rows = [r for r in agent_rows if r.get("routing_method") == "keyword"]
    llm_rows = [r for r in agent_rows if r.get("routing_method") == "llm"]
    fallback_rows = [r for r in agent_rows if r.get("routing_method") == "fallback"]

    return {
        "total": total,
        "benar": correct,
        "accuracy": round(correct / total, 4) if total else 0,
        "wilson_ci95": [round(lo, 4), round(hi, 4)],
        "by_method": {
            "keyword": {
                "n": len(keyword_rows),
                "benar": sum(r.get("routing_benar", 0) for r in keyword_rows),
            },
            "llm": {
                "n": len(llm_rows),
                "benar": sum(r.get("routing_benar", 0) for r in llm_rows),
            },
            "fallback": {
                "n": len(fallback_rows),
                "benar": sum(r.get("routing_benar", 0) for r in fallback_rows),
            },
        },
    }


# ------------------------------------------------------------- per-agent accuracy
def compute_per_agent_accuracy(agent_rows: list[dict]) -> dict:
    """Per-Agent Accuracy Breakdown (dokumen 17 §10.3): accuracy per specialist."""
    agents = {"irrigation", "disease", "fertilizer", "general"}
    breakdown = {}
    for agent_name in agents:
        sub = [r for r in agent_rows if r.get("routed_to") == agent_name]
        if not sub:
            breakdown[agent_name] = {"n": 0, "benar": 0, "accuracy": None}
            continue
        correct = sum(r["benar"] for r in sub)
        n = len(sub)
        lo, hi = wilson_ci(correct, n)
        breakdown[agent_name] = {
            "n": n,
            "benar": correct,
            "accuracy": round(correct / n, 4),
            "wilson_ci95": [round(lo, 4), round(hi, 4)],
        }
    return breakdown


# ------------------------------------------------------------- routing latency
def compute_routing_latency(agent_rows: list[dict]) -> dict:
    """Routing Latency (dokumen 17 §10.4): statistik latensi routing."""
    keyword_lats = [r["routing_latency_ms"] for r in agent_rows
                    if r.get("routing_method") == "keyword"
                    and r.get("routing_latency_ms", -1) >= 0]
    llm_lats = [r["routing_latency_ms"] for r in agent_rows
                if r.get("routing_method") == "llm"
                and r.get("routing_latency_ms", -1) >= 0]
    all_lats = [r["routing_latency_ms"] for r in agent_rows
                if r.get("routing_latency_ms", -1) >= 0]

    return {
        "all": {"n": len(all_lats), "median_ms": _median(all_lats)},
        "keyword": {"n": len(keyword_lats), "median_ms": _median(keyword_lats)},
        "llm": {"n": len(llm_lats), "median_ms": _median(llm_lats)},
    }


# ------------------------------------------------------------- laporan
def summarize(rows: list[dict]) -> dict:
    summary = {}
    for sistem in {r["sistem"] for r in rows}:
        sub = [r for r in rows if r["sistem"] == sistem]
        n = len(sub)
        correct = sum(r["benar"] for r in sub)
        lo, hi = wilson_ci(correct, n)
        summary[sistem] = {
            "n": n, "benar": correct, "accuracy": round(correct / n, 4)
            if n else 0,
            "wilson_ci95": [round(lo, 4), round(hi, 4)],
            "fp": sum(1 for r in sub if r["hasil"] == "FP"),
            "fn": sum(1 for r in sub if r["hasil"] == "FN"),
            "confused": sum(1 for r in sub if r["hasil"] == "CONFUSED"),
            "accuracy_sederhana": _acc(sub, "sederhana"),
            "accuracy_kompleks": _acc(sub, "kompleks"),
            "latency_median_ms": _median([r["latency_ms"] for r in sub
                                          if r["latency_ms"] >= 0]),
        }
    return summary


def _acc(sub, kategori):
    xs = [r for r in sub if r["kategori"] == kategori]
    if not xs:
        return None
    return round(sum(r["benar"] for r in xs) / len(xs), 4)


def _median(xs):
    if not xs:
        return None
    s = sorted(xs)
    mid = len(s) // 2
    return round(s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2, 2)


# ------------------------------------------------------------- main
async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", action="store_true",
                    help="ikut sertakan AI Agent (butuh Ollama + model)")
    ap.add_argument("--limit", type=int, default=None,
                    help="batasi jumlah skenario irigasi (subset cepat)")
    args = ap.parse_args()

    RESULTS_DIR.mkdir(exist_ok=True)
    scenarios = ALL_IRIGASI[:args.limit] if args.limit else ALL_IRIGASI

    print(f"=== Evaluasi {len(scenarios)} skenario irigasi ===")
    rows = run_baselines(scenarios)
    mcnemar = compare_agents(rows)

    agent_rows, kb_rows = [], []
    routing_stats, per_agent_stats, routing_latency_stats = None, None, None
    if args.agent:
        print("=== Skenario AI Agent Multi-Agent (HITL auto-approve) ===")
        agent_rows = await run_agent_system(scenarios)

        from src.agent.parent_graph import MultiAgentSession
        async with MultiAgentSession() as sess:
            kb_rows = await run_knowledge_demo(sess, KNOWLEDGE)

        all_rows = rows + agent_rows
        summary = summarize(all_rows)

        # 🆕 Routing Accuracy (dokumen 17 §10.3)
        all_agent_with_kb = agent_rows + [
            {"routed_to": r.get("routed_to", "general"),
             "routing_benar": r.get("routing_benar", 0),
             "routing_method": "unknown",
             "routing_latency_ms": -1,
             "benar": r.get("relevan", 0),
             "kategori": "knowledge"}
            for r in kb_rows
        ]
        routing_stats = compute_routing_accuracy(all_agent_with_kb)
        print(f"\n🆕 Routing Accuracy: {routing_stats['benar']}"
              f"/{routing_stats['total']} "
              f"= {routing_stats['accuracy']:.1%}")

        # 🆕 Per-Agent Accuracy Breakdown (dokumen 17 §10.3)
        per_agent_stats = compute_per_agent_accuracy(agent_rows)
        print("🆕 Per-Agent Accuracy:")
        for agent, stats in per_agent_stats.items():
            if stats["n"] > 0:
                print(f"   {agent}: {stats['benar']}/{stats['n']} "
                      f"= {stats['accuracy']:.1%}")

        # 🆕 Routing Latency (dokumen 17 §10.4)
        routing_latency_stats = compute_routing_latency(agent_rows)
        print(f"🆕 Routing Latency (median): "
              f"keyword={routing_latency_stats['keyword']['median_ms']}ms, "
              f"llm={routing_latency_stats['llm']['median_ms']}ms")

        # uji McNemar agent vs rule_multi
        multi = {r["id"]: r["benar"] for r in rows
                 if r["sistem"] == "rule_multi"}
        ag = {r["id"]: r["benar"] for r in agent_rows}
        common = set(multi) & set(ag)
        b = sum(1 for k in common if multi[k] and not ag[k])
        c = sum(1 for k in common if ag[k] and not multi[k])
        mcnemar_agent = {"b_only_multi_benar": b,
                         "c_only_agent_benar": c,
                         "p_value": round(mcnemar_exact(b, c), 4)}
    else:
        all_rows = rows
        summary = summarize(all_rows)
        mcnemar_agent = None

    out_json = {
        "jumlah_skenario_irigasi": len(scenarios),
        "ringkasan": summary,
        "mcnemar_simple_vs_multi": mcnemar,
        "mcnemar_multi_vs_agent": mcnemar_agent,
        "routing_accuracy": routing_stats,
        "per_agent_accuracy": per_agent_stats,
        "routing_latency": routing_latency_stats,
        "rows": all_rows,
        "knowledge_demo": kb_rows,
        "catatan": ("Evaluator multi-agent (dokumen 17). "
                    "Baseline mengodekan pedoman yang sama dengan ground truth "
                    "(dokumen 16 §8); diferensiator LLM: explainability, "
                    "interaksi natural, generalisasi — ukur via kuesioner "
                    "Lampiran A dan knowledge demo."),
    }
    out_path = RESULTS_DIR / "eval_results.json"
    out_path.write_text(json.dumps(out_json, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    csv_path = RESULTS_DIR / "eval_results.csv"
    if all_rows:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            writer.writeheader()
            writer.writerows(all_rows)

    print("\n=== Ringkasan ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nHasil tersimpan:\n- {out_path}\n- {csv_path}")


if __name__ == "__main__":
    asyncio.run(main())
