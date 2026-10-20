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

from offline_markets import offline_reload_markets  # noqa: E402


@pytest.fixture
def offline_markets(monkeypatch):
    from freqtrade.exchange.exchange import Exchange

    monkeypatch.setattr(Exchange, "reload_markets", offline_reload_markets)


@pytest.fixture(scope="session")
def synthetic_datadir(tmp_path_factory) -> Path:
    datadir = tmp_path_factory.mktemp("synthetic") / "binance"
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
        ],
        check=True,
    )
    return datadir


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
]


def load_strategy(name: str):
    import json

    from freqtrade.resolvers import StrategyResolver

    config = json.loads(RESEARCH_CONFIG.read_text())
    config.update(
        {"strategy": name, "strategy_path": str(STRATEGY_DIR), "user_data_dir": REPO_ROOT / "user_data"}
    )
    return StrategyResolver.load_strategy(config)
