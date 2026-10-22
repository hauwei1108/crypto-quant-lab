"""Unit tests for the validation gates in scripts/research.py."""

import json
import random
import statistics

import pytest
from conftest import REPO_ROOT

from research import (
    block_bootstrap_mean_ci,
    bootstrap_mean_ci,
    daily_returns,
    daily_sharpe,
    evaluate_gates,
    yearly_returns,
)

GATES = json.loads((REPO_ROOT / "research" / "validation_gates.json").read_text())
FAST_GATES = dict(GATES, bootstrap_samples=500)

GOOD_IS = {"sharpe": 1.5, "sharpe_daily": 2.0, "total_trades": 120, "profit_total": 0.8}
GOOD_OOS = {"sharpe": 1.0, "sharpe_daily": 1.5, "total_trades": 60, "profit_total": 0.3, "profit_factor": 1.6,
            "max_drawdown_account": 0.12}  # fmt: skip
GOOD_STRESS = {"profit_total": 0.2}
GOOD_PROFITS = [0.02, 0.015, -0.01, 0.03, 0.01, -0.005, 0.025, 0.012] * 8
GOOD_DAILY = [0.004, -0.002, 0.0, 0.003, 0.001, -0.001, 0.002] * 40


def _eval(is_m=GOOD_IS, oos=GOOD_OOS, stress=GOOD_STRESS, profits=GOOD_PROFITS, daily=GOOD_DAILY):
    return evaluate_gates(FAST_GATES, is_m, oos, stress, profits, daily)


def test_all_gates_pass():
    result = _eval()
    assert result["verdict"] == "PASS", result["failure_reasons"]
    assert result["legacy"]["verdict"] == "PASS"
    assert [g["gate"] for g in result["gates"]][-2:] == [
        "oos_bootstrap_daily_mean_ci_lower",
        "oos_to_is_daily_sharpe_ratio",
    ]


def test_too_few_trades_fails():
    result = _eval(oos=dict(GOOD_OOS, total_trades=5), profits=GOOD_PROFITS[:5])
    assert result["verdict"] == "FAIL"
    assert any(r.startswith("oos_min_trades") for r in result["failure_reasons"])


def test_fee_stress_loss_fails():
    result = _eval(stress={"profit_total": -0.01})
    assert result["verdict"] == "FAIL"
    assert any("stress" in r for r in result["failure_reasons"])


def test_negative_is_daily_sharpe_fails_degradation_gate():
    result = _eval(is_m=dict(GOOD_IS, sharpe_daily=-0.2))
    assert any(r.startswith("oos_to_is_daily_sharpe_ratio") for r in result["failure_reasons"])


def test_missing_metric_fails_not_passes():
    assert _eval(oos=dict(GOOD_OOS, profit_factor=None))["verdict"] == "FAIL"
    assert _eval(oos=dict(GOOD_OOS, sharpe_daily=None))["verdict"] == "FAIL"


def test_verdict_uses_daily_bootstrap_not_legacy_trade_bootstrap():
    losing_days = [-x for x in GOOD_DAILY]
    result = _eval(daily=losing_days)
    assert result["verdict"] == "FAIL"
    assert any(r.startswith("oos_bootstrap_daily_mean_ci_lower") for r in result["failure_reasons"])
    assert result["legacy"]["verdict"] == "PASS"  # per-trade numbers alone would have passed


def test_bootstrap_is_deterministic_and_brackets_mean():
    a = bootstrap_mean_ci(GOOD_PROFITS, 2000, 42)
    b = bootstrap_mean_ci(GOOD_PROFITS, 2000, 42)
    assert a == b
    mean = sum(GOOD_PROFITS) / len(GOOD_PROFITS)
    assert a[0] < mean < a[1]
    assert bootstrap_mean_ci([0.01], 100, 1) is None


def test_block_bootstrap_deterministic_and_brackets_mean():
    a = block_bootstrap_mean_ci(GOOD_DAILY, 1000, 42, 10)
    assert a == block_bootstrap_mean_ci(GOOD_DAILY, 1000, 42, 10)
    assert a[0] < statistics.fmean(GOOD_DAILY) < a[1]
    assert block_bootstrap_mean_ci([0.01], 100, 1, 10) is None


def test_block_bootstrap_widens_ci_for_serially_correlated_returns():
    # Regimes: 30-day runs of good or bad days. iid resampling ignores the
    # clustering and reports a CI that is too narrow.
    rng = random.Random(7)
    series = []
    for _ in range(24):
        drift = rng.choice([0.004, -0.003])
        series += [drift + rng.gauss(0, 0.002) for _ in range(30)]
    iid = block_bootstrap_mean_ci(series, 1000, 42, 1)
    block = block_bootstrap_mean_ci(series, 1000, 42, 20)
    assert (block[1] - block[0]) > 1.8 * (iid[1] - iid[0])


def test_daily_returns_compound_and_fill_empty_days():
    trades = [
        {"close_date": "2024-01-02 04:00:00+00:00", "profit_abs": 100.0},
        {"close_date": "2024-01-02 20:00:00+00:00", "profit_abs": -50.0},  # same day: netted
        {"close_date": "2024-01-04 00:00:00+00:00", "profit_abs": 105.0},
    ]
    r = daily_returns(trades, "2024-01-01 00:00:00", "2024-01-06 00:00:00", 1000.0)
    assert len(r) == 5  # 01..05; end is exclusive at midnight
    assert r[0] == 0.0 and r[2] == 0.0 and r[4] == 0.0
    assert abs(r[1] - 0.05) < 1e-12
    assert abs(r[3] - 0.10) < 1e-12  # 105 on equity 1050


def test_daily_returns_include_trade_closed_on_end_day():
    trades = [{"close_date": "2024-01-03 00:00:00+00:00", "profit_abs": 10.0}]
    r = daily_returns(trades, "2024-01-01 00:00:00", "2024-01-03 00:00:00", 1000.0)
    assert len(r) == 3 and r[-1] == 0.01


def test_daily_sharpe_annualizes_with_sqrt_365():
    r = [0.01, -0.005] * 50
    expected = statistics.fmean(r) / statistics.stdev(r) * 365**0.5
    assert abs(daily_sharpe(r) - expected) < 1e-12
    assert daily_sharpe([0.0] * 10) is None
    assert daily_sharpe([0.01]) is None


def test_yearly_returns_compound_on_realized_equity():
    trades = [
        {"close_date": "2021-03-01 00:00:00+00:00", "profit_abs": 100.0},
        {"close_date": "2022-05-01 00:00:00+00:00", "profit_abs": -220.0},
    ]
    years = yearly_returns(trades, "2020-06-01 00:00:00", "2023-07-01 00:00:00", 1000.0)
    assert list(years) == ["2020", "2021", "2022", "2023"]
    assert years["2020"] == 0.0 and years["2023"] == 0.0
    assert years["2021"] == pytest.approx(0.10)
    assert years["2022"] == pytest.approx(-0.20)  # -220 on 1100 equity
