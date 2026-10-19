"""Smoke backtests: every strategy runs through real freqtrade backtesting.

Synthetic prices + stubbed market metadata: proves the code path works,
says nothing about profitability.
"""

import json

import pytest
from conftest import RESEARCH_CONFIG, STRATEGIES, STRATEGY_DIR
from freqtrade.commands import Arguments
from freqtrade.commands.optimize_commands import start_backtesting

from research import load_backtest_stats


@pytest.mark.parametrize("name", STRATEGIES)
def test_backtest_runs(name, offline_markets, synthetic_datadir, tmp_path):
    userdir, out = tmp_path / "ud", tmp_path / "bt"
    userdir.mkdir()
    out.mkdir()
    args = Arguments(
        [
            "backtesting",
            "-c", str(RESEARCH_CONFIG),
            "--userdir", str(userdir),
            "--datadir", str(synthetic_datadir),
            "--strategy-path", str(STRATEGY_DIR),
            "-s", name,
            "--timerange", "20240201-",
            "--fee", "0.001",
            "--export", "trades",
            "--backtest-directory", str(out),
        ]
    ).get_parsed_arg()  # fmt: skip
    start_backtesting(args)

    latest = json.loads((out / ".last_result.json").read_text())["latest_backtest"]
    stats = load_backtest_stats(out / latest, name)
    assert stats["total_trades"] > 0
    assert all(t["fee_open"] == 0.001 and t["fee_close"] == 0.001 for t in stats["trades"])
