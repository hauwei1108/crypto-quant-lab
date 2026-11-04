"""FreqAI strategies (H27): walk-forward smoke backtest and the label-leak guard.

Synthetic prices: proves the FreqAI code path runs end to end, says nothing
about profitability.
"""

import json

import pytest
from conftest import FREQAI_STRATEGIES, REPO_ROOT, RESEARCH_CONFIG, STRATEGY_DIR, load_strategy

pytest.importorskip("lightgbm", reason="needs freqtrade[freqai] (requirements-dev.txt)")

from freqtrade.commands import Arguments  # noqa: E402
from freqtrade.commands.optimize_commands import start_backtesting  # noqa: E402

import research  # noqa: E402
from research import load_backtest_stats  # noqa: E402

ROWS_PER_DAY = {"1h": 24, "4h": 6}


def _config_path(name: str):
    return REPO_ROOT / research.freqai_config(research.Settings(), name)


def _freqai_cfg(name: str) -> dict:
    return json.loads(_config_path(name).read_text())["freqai"]


def test_each_freqai_strategy_has_its_own_identifier():
    paths = {_config_path(n) for n in FREQAI_STRATEGIES}
    assert len(paths) == len(FREQAI_STRATEGIES), "two FreqAI strategies would share models"
    assert _config_path("TsMomentumMlV1").name == "config.research.freqai.TsMomentumMlV1.json"
    assert _config_path("FreqaiReturnV1").name == "config.research.freqai.json"
    ids = {_freqai_cfg(n)["identifier"] for n in FREQAI_STRATEGIES}
    assert len(ids) == len(FREQAI_STRATEGIES)


@pytest.mark.parametrize("name", sorted(FREQAI_STRATEGIES))
def test_label_rows_never_reach_the_fitted_model(name):
    """The last label_period rows of a training window have labels from the next
    window; shuffle false + test_size puts at least that many rows in the test set."""
    cfg = _freqai_cfg(name)
    split = cfg["data_split_parameters"]
    assert split["shuffle"] is False
    rows_per_day = ROWS_PER_DAY[load_strategy(name).timeframe]
    test_rows = int(cfg["train_period_days"] * rows_per_day * split["test_size"])
    assert test_rows >= 2 * cfg["feature_parameters"]["label_period_candles"]


@pytest.mark.parametrize("name", sorted(FREQAI_STRATEGIES))
def test_model_is_deterministic_and_small(name):
    cfg = _freqai_cfg(name)
    params = cfg["model_training_parameters"]
    assert params["random_state"] == 42 and params["deterministic"] is True
    assert params["n_jobs"] <= 2, "research box container has 2 CPUs"
    assert cfg["data_kitchen_thread_count"] <= 2
    assert cfg["live_retrain_hours"] == 0 and cfg.get("continual_learning", False) is False


@pytest.mark.parametrize("name", sorted(FREQAI_STRATEGIES))
def test_freqai_strategy_contract(name):
    s = load_strategy(name)
    assert s.can_short is False and s.timeframe in ROWS_PER_DAY
    assert s.timeframe in _freqai_cfg(name)["feature_parameters"]["include_timeframes"]
    assert s.horizon == _freqai_cfg(name)["feature_parameters"]["label_period_candles"]
    assert -0.25 <= s.stoploss < 0


@pytest.mark.parametrize("name", sorted(FREQAI_STRATEGIES))
def test_freqai_backtest_runs(name, offline_markets, synthetic_datadir, tmp_path):
    userdir, out = tmp_path / "ud", tmp_path / "bt"
    userdir.mkdir()
    out.mkdir()
    # Synthetic data covers 200 days: shorten the training window so a model fits in.
    cfg = json.loads(_config_path(name).read_text())
    cfg["freqai"]["train_period_days"] = min(cfg["freqai"]["train_period_days"], 90)  # H27 keeps its own 90
    cfg_path = tmp_path / "freqai.json"
    cfg_path.write_text(json.dumps(cfg))
    args = Arguments(
        [
            "backtesting",
            "-c", str(RESEARCH_CONFIG),
            "-c", str(cfg_path),
            "--userdir", str(userdir),
            "--datadir", str(synthetic_datadir),
            "--strategy-path", str(STRATEGY_DIR),
            "-s", name,
            "--timerange", "20240601-20240715",
            "--fee", "0.001",
            "--export", "trades",
            "--backtest-directory", str(out),
        ]
    ).get_parsed_arg()  # fmt: skip
    start_backtesting(args)

    latest = json.loads((out / ".last_result.json").read_text())["latest_backtest"]
    stats = load_backtest_stats(out / latest, name)
    assert all(t["fee_open"] == 0.001 for t in stats["trades"])
    if name == "FreqaiReturnV1":
        assert stats["total_trades"] > 0
        assert max(t["trade_duration"] for t in stats["trades"]) <= 25 * 60  # 24h time stop (+1 candle)
