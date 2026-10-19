"""Unit tests for the validation gates in scripts/research.py."""

import json

from conftest import REPO_ROOT

from research import bootstrap_mean_ci, evaluate_gates

GATES = json.loads((REPO_ROOT / "research" / "validation_gates.json").read_text())

GOOD_IS = {"sharpe": 1.5, "total_trades": 120, "profit_total": 0.8}
GOOD_OOS = {"sharpe": 1.0, "total_trades": 60, "profit_total": 0.3, "profit_factor": 1.6,
            "max_drawdown_account": 0.12}  # fmt: skip
GOOD_STRESS = {"profit_total": 0.2}
GOOD_PROFITS = [0.02, 0.015, -0.01, 0.03, 0.01, -0.005, 0.025, 0.012] * 8


def test_all_gates_pass():
    result = evaluate_gates(GATES, GOOD_IS, GOOD_OOS, GOOD_STRESS, GOOD_PROFITS)
    assert result["verdict"] == "PASS", result["failure_reasons"]


def test_too_few_trades_fails():
    oos = dict(GOOD_OOS, total_trades=5)
    result = evaluate_gates(GATES, GOOD_IS, oos, GOOD_STRESS, GOOD_PROFITS[:5])
    assert result["verdict"] == "FAIL"
    assert any(r.startswith("oos_min_trades") for r in result["failure_reasons"])


def test_fee_stress_loss_fails():
    result = evaluate_gates(GATES, GOOD_IS, GOOD_OOS, {"profit_total": -0.01}, GOOD_PROFITS)
    assert result["verdict"] == "FAIL"
    assert any("stress" in r for r in result["failure_reasons"])


def test_negative_is_sharpe_fails_degradation_gate():
    result = evaluate_gates(GATES, dict(GOOD_IS, sharpe=-0.2), GOOD_OOS, GOOD_STRESS, GOOD_PROFITS)
    assert any(r.startswith("oos_to_is_sharpe_ratio") for r in result["failure_reasons"])


def test_missing_metric_fails_not_passes():
    result = evaluate_gates(GATES, GOOD_IS, dict(GOOD_OOS, profit_factor=None), GOOD_STRESS, GOOD_PROFITS)
    assert result["verdict"] == "FAIL"


def test_bootstrap_is_deterministic_and_brackets_mean():
    a = bootstrap_mean_ci(GOOD_PROFITS, 2000, 42)
    b = bootstrap_mean_ci(GOOD_PROFITS, 2000, 42)
    assert a == b
    mean = sum(GOOD_PROFITS) / len(GOOD_PROFITS)
    assert a[0] < mean < a[1]
    assert bootstrap_mean_ci([0.01], 100, 1) is None
