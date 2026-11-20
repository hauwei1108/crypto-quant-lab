"""Shared pytest fixtures.

Smoke backtests stub only the Binance *market metadata* (see offline_markets.py).
Price data is synthetic. Nothing here is research evidence.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
STRATEGY_DIR = REPO_ROOT / "user_data" / "strategies"
RESEARCH_CONFIG = REPO_ROOT / "user_data" / "config.research.json"
FUTURES_CONFIG = REPO_ROOT / "user_data" / "config.research.futures.json"
FREQAI_CONFIG = REPO_ROOT / "user_data" / "config.research.freqai.json"

from offline_markets import offline_reload_markets  # noqa: E402


@pytest.fixture
def offline_markets(monkeypatch):
    from freqtrade.exchange.exchange import Exchange

    monkeypatch.setattr(Exchange, "reload_markets", offline_reload_markets)


def _make_synthetic(datadir: Path, trading_mode: str) -> Path:
    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "make_synthetic_data.py"),
            "--datadir",
            str(datadir),
            "--start",
            "2024-01-01",
            "--days",
            "200",
            "--timeframes",
            "1h",
            "4h",
            "--trading-mode",
            trading_mode,
        ],
        check=True,
    )
    return datadir


@pytest.fixture(scope="session")
def synthetic_datadir(tmp_path_factory) -> Path:
    """Spot and futures synthetic data side by side (freqtrade keeps futures in a subdir)."""
    datadir = tmp_path_factory.mktemp("synthetic") / "binance"
    _make_synthetic(datadir, "spot")
    return _make_synthetic(datadir, "futures")


STRATEGIES = [
    "EmaTrendV1",
    "BollingerMeanReversionV1",
    "DonchianBreakoutV1",
    "TurtleRegimeV1",
    "TrendPullbackV1",
    "TsMomentumV1",
    "TsMomentumV2",
    "CsMomentumV1",
    "DonchianBreakoutV2",
    "TurtleRegimeV2",
    "TurtleRegimeV3",
    "TsMomentumV3",
    "TsMomentumLsV1",
    "CsMomentumLsV1",
    "FundingCarryLsV1",
    "VolumeCapitulationV1",
    "LowVolLsV1",
    "FundingSqueezeV1",
    "BtcLeadLagV1",
    "CsReversalLsV1",
    "IdioJumpFadeV1",
    "TimeOfDayV1",
    "TurnOfMonthV1",
    "BreadthThrustV1",
    "VolTimingV1",
    "QuickRevertV1",
    "TsMomentumEqV1",
    "WickReboundV1",
    "WickReboundV2",
]
# can_short = True -> USDT-M futures, 1x
FUTURES_STRATEGIES = {
    "TsMomentumLsV1",
    "CsMomentumLsV1",
    "FundingCarryLsV1",
    "LowVolLsV1",
    "FundingSqueezeV1",
    "CsReversalLsV1",
    "IdioJumpFadeV1",
}
# FreqAI (walk-forward ML) strategies: not in STRATEGIES because their signals
# need a trained model; covered by tests/test_freqai.py instead.
FREQAI_STRATEGIES = {
    "FreqaiReturnV1",
    "TsMomentumMlV1",
}


def config_for(name: str) -> Path:
    return FUTURES_CONFIG if name in FUTURES_STRATEGIES else RESEARCH_CONFIG


def load_strategy(name: str):
    import json

    from freqtrade.resolvers import StrategyResolver

    config = json.loads(config_for(name).read_text())
    config.update(
        {"strategy": name, "strategy_path": str(STRATEGY_DIR), "user_data_dir": REPO_ROOT / "user_data"}
    )
    return StrategyResolver.load_strategy(config)
