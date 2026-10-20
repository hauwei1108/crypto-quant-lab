"""Volatility-target sizing (DonchianBreakoutV2, TurtleRegimeV2/V3, TsMomentumV3, TsMomentumLsV1).

The generic contract tests cover signals and lookahead; these check the stake
callback and DonchianBreakoutV2's high-volatility entry filter. Synthetic data
only.
"""

import math

import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv

NAME = "DonchianBreakoutV2"
VOL_TARGET = ["DonchianBreakoutV2", "TurtleRegimeV2", "TurtleRegimeV3", "TsMomentumV3", "TsMomentumLsV1"]
CANDLES_PER_YEAR = {"1h": 24 * 365, "4h": 6 * 365}


class FakeDataProvider:
    def __init__(self, df):
        self.df = df

    def get_analyzed_dataframe(self, pair, timeframe):
        return self.df, None


class FakeWallets:
    def __init__(self, total):
        self.total = total

    def get_total_stake_amount(self):
        return self.total


@pytest.fixture(scope="module", params=VOL_TARGET)
def strategy(request):
    return load_strategy(request.param)


@pytest.fixture(scope="module")
def analyzed(strategy):
    df = make_ohlcv("2024-01-01", 2000, strategy.timeframe, 100.0, seed=7)
    return strategy.advise_indicators(df, {"pair": "BTC/USDT"})


def _stake(strategy, proposed=500.0, max_stake=10_000.0):
    return strategy.custom_stake_amount(
        pair="BTC/USDT",
        current_time=None,
        current_rate=100.0,
        proposed_stake=proposed,
        min_stake=10.0,
        max_stake=max_stake,
        leverage=1.0,
        entry_tag=None,
        side="long",
    )


def test_vol_scale(strategy):
    assert strategy.vol_scale(0.25) == 1.0
    assert strategy.vol_scale(1.0) == pytest.approx(0.5)
    assert strategy.vol_scale(float("nan")) == 1.0
    assert strategy.vol_scale(None) == 1.0


def test_realized_vol_is_annualized_std(strategy, analyzed):
    w = strategy.vol_window
    log_ret = (analyzed["close"] / analyzed["close"].shift(1)).apply(math.log)
    expected = log_ret.iloc[-w:].std() * math.sqrt(CANDLES_PER_YEAR[strategy.timeframe])
    assert analyzed["realized_vol"].iat[-1] == pytest.approx(expected)


def test_stake_uses_total_equity_slot_and_last_candle_vol(strategy, analyzed, monkeypatch):
    monkeypatch.setattr(strategy, "dp", FakeDataProvider(analyzed), raising=False)
    monkeypatch.setattr(strategy, "wallets", FakeWallets(6000.0), raising=False)
    monkeypatch.setitem(strategy.config, "max_open_trades", 6)
    vol = analyzed["realized_vol"].iat[-1]
    assert _stake(strategy) == pytest.approx(1000.0 * strategy.vol_scale(vol))
    assert _stake(strategy, max_stake=50.0) == 50.0


def test_stake_falls_back_without_dp_or_wallets(strategy, monkeypatch):
    monkeypatch.setattr(strategy, "dp", None, raising=False)
    monkeypatch.setattr(strategy, "wallets", None, raising=False)
    assert _stake(strategy, proposed=500.0) == 500.0


def test_no_entries_above_max_vol(strategy, analyzed):
    if strategy.__class__.__name__ != NAME:
        pytest.skip("only DonchianBreakoutV2 filters entries on volatility")
    df = strategy.advise_entry(analyzed.copy(), {"pair": "BTC/USDT"})
    entries = df["enter_long"] == 1
    assert entries.any() and (df["realized_vol"] > strategy.max_entry_vol).any()
    assert (df.loc[entries, "realized_vol"] <= strategy.max_entry_vol).all()
