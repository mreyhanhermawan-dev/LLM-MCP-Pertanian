"""Unit test untuk framework evaluasi (dokumen 17 §10.3–10.4).

Menguji:
- wilson_ci
- mcnemar_exact (distribusi binomial berpasangan)
- classify_error
- compute_routing_accuracy, compute_per_agent_accuracy, compute_routing_latency
- run_baselines, compare_agents, & summarize
"""
import pytest
from src.evaluation.evaluator import (
    wilson_ci,
    mcnemar_exact,
    classify_error,
    compute_routing_accuracy,
    compute_per_agent_accuracy,
    compute_routing_latency,
    run_baselines,
    compare_agents,
    summarize,
)
from src.evaluation.scenarios import ALL_SCENARIOS


def test_wilson_ci_bounds():
    # 0 / 10 -> lower bound 0
    low, high = wilson_ci(0, 10)
    assert low == 0.0
    assert high > 0.0

    # 10 / 10 -> upper bound 1
    low, high = wilson_ci(10, 10)
    assert low < 1.0
    assert high == 1.0

    # 5 / 10 -> simetris di sekitar 0.5
    low, high = wilson_ci(5, 10)
    assert 0.0 < low < 0.5
    assert 0.5 < high < 1.0

    # n == 0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_mcnemar_exact_symmetry():
    # b == 0, c == 0 -> p-value = 1.0
    assert mcnemar_exact(0, 0) == 1.0

    # b == c -> p-value = 1.0
    assert mcnemar_exact(5, 5) == 1.0

    # b = 0, c = 10 -> sangat signifikan (p < 0.01)
    p = mcnemar_exact(0, 10)
    assert p < 0.01


def test_classify_error():
    assert classify_error("SIRAM", "SIRAM") == "TP"
    assert classify_error("JANGAN_SIRAM", "SIRAM") == "FP"
    assert classify_error("SIRAM", "JANGAN_SIRAM") == "FN"
    assert classify_error("TUNDA", "JANGAN_SIRAM") == "CONFUSED"


def test_routing_accuracy_and_per_agent_breakdown():
    mock_agent_rows = [
        {"domain_gt": "irrigation", "routed_to": "irrigation", "routing_benar": 1, "routing_method": "keyword", "routing_latency_ms": 0.5, "benar": 1},
        {"domain_gt": "irrigation", "routed_to": "irrigation", "routing_benar": 1, "routing_method": "keyword", "routing_latency_ms": 0.4, "benar": 1},
        {"domain_gt": "disease", "routed_to": "disease", "routing_benar": 1, "routing_method": "llm", "routing_latency_ms": 120.0, "benar": 1},
        {"domain_gt": "fertilizer", "routed_to": "general", "routing_benar": 0, "routing_method": "fallback", "routing_latency_ms": 150.0, "benar": 0},
    ]

    routing_acc = compute_routing_accuracy(mock_agent_rows)
    assert routing_acc["total"] == 4
    assert routing_acc["benar"] == 3
    assert routing_acc["accuracy"] == 0.75
    assert routing_acc["by_method"]["keyword"]["n"] == 2
    assert routing_acc["by_method"]["keyword"]["benar"] == 2
    assert routing_acc["by_method"]["llm"]["n"] == 1
    assert routing_acc["by_method"]["fallback"]["benar"] == 0

    per_agent = compute_per_agent_accuracy(mock_agent_rows)
    assert per_agent["irrigation"]["n"] == 2
    assert per_agent["irrigation"]["accuracy"] == 1.0
    assert per_agent["disease"]["n"] == 1
    assert per_agent["disease"]["accuracy"] == 1.0
    assert per_agent["general"]["n"] == 1
    assert per_agent["general"]["accuracy"] == 0.0

    latency_stats = compute_routing_latency(mock_agent_rows)
    assert latency_stats["all"]["n"] == 4
    assert latency_stats["keyword"]["n"] == 2
    assert latency_stats["keyword"]["median_ms"] == pytest.approx(0.45, 0.05)


def test_run_baselines_subset():
    subset = ALL_SCENARIOS[:5]
    rows = run_baselines(subset)
    assert len(rows) == 10  # 5 skenario * 2 sistem (rule_simple & rule_multi)

    cmp_res = compare_agents(rows)
    assert "p_value" in cmp_res
    assert "b_only_simple_benar" in cmp_res
    assert "c_only_multi_benar" in cmp_res

    summary = summarize(rows)
    assert "rule_simple" in summary
    assert "rule_multi" in summary
    assert summary["rule_simple"]["n"] == 5
    assert summary["rule_multi"]["n"] == 5
