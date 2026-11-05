"""Smoke backtests: every strategy runs through real freqtrade backtesting.

Synthetic prices + stubbed market metadata: proves the code path works,
says nothing about profitability.
"""

import json

import pytest
from conftest import FUTURES_STRATEGIES, STRATEGIES, STRATEGY_DIR, config_for
from freqtrade.commands import Arguments
from freqtrade.commands.optimize_commands import start_backtesting

from research import load_backtest_stats


@pytest.mark.parametrize("name", STRATEGIES)
def test_backtest_runs(name, offline_markets, synthetic_datadir, tmp_path):
    fee = 0.0005 if name in FUTURES_STRATEGIES else 0.001
    userdir, out = tmp_path / "ud", tmp_path / "bt"
    userdir.mkdir()
    out.mkdir()
    args = Arguments(
        [
            "backtesting",
            "-c", str(config_for(name)),
            "--userdir", str(userdir),
            "--datadir", str(synthetic_datadir),
            "--strategy-path", str(STRATEGY_DIR),
            "-s", name,
            "--timerange", "20240201-",
            "--fee", str(fee),
            "--export", "trades",
            "--backtest-directory", str(out),
        ]
    ).get_parsed_arg()  # fmt: skip
    start_backtesting(args)

    latest = json.loads((out / ".last_result.json").read_text())["latest_backtest"]
    stats = load_backtest_stats(out / latest, name)
    assert stats["total_trades"] > 0
    assert all(t["fee_open"] == fee and t["fee_close"] == fee for t in stats["trades"])
    if name in FUTURES_STRATEGIES:
        trades = stats["trades"]
        assert {t["leverage"] for t in trades} == {1.0}
        assert any(t["is_short"] for t in trades) and any(not t["is_short"] for t in trades)
        assert any(t["funding_fees"] for t in trades), "funding must be charged"
    if name == "WickReboundV2":  # the 12h time stop must actually fire in a real backtest
        reasons = {t["exit_reason"] for t in stats["trades"]}
        assert "time_12h" in reasons
        overrun = [t for t in stats["trades"] if t["trade_duration"] > 13 * 60]
        assert all(t["exit_reason"] in ("stop_loss", "force_exit") for t in overrun)
