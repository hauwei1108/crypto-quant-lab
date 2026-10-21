"""LowVolLsV1: volatility ranks across peers, risk-balanced stakes, no lookahead.

Peers come from a fake DataProvider (same pattern as test_cross_sectional.py).
Synthetic data only; nothing here is research evidence.
"""

import math

import numpy as np
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv
from test_cross_sectional import FakeDataProvider, FakeWallets

NAME = "LowVolLsV1"
PEERS = {f"P{i}/USDT:USDT": i for i in range(12)}
SIGNALS = ["enter_long", "exit_long", "enter_short", "exit_short"]


@pytest.fixture(scope="module")
def frames():
    frames = {}
    for pair, seed in PEERS.items():
        df = make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=seed)
        # Spread the volatilities: pair i moves (0.5 + 0.15 i) times as much as its draw.
        log_close = np.log(df["close"] / 100.0) * (0.5 + 0.15 * seed)
        scale = np.exp(log_close) * 100.0 / df["close"]
        for col in ["open", "high", "low", "close"]:
            df[col] = df[col] * scale
        frames[pair] = df
    frames["P11/USDT:USDT"] = frames["P11/USDT:USDT"].iloc[400:].reset_index(drop=True)  # late listing
    return frames


def _analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in SIGNALS:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def _vol(df, w):
    return np.log(df["close"] / df["close"].shift(1)).rolling(w).std() * math.sqrt(6 * 365)


def test_ranks_and_median_against_listed_peers(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    pair = "P3/USDT:USDT"
    df = _analyze(s, frames[pair], pair)
    vols = {
        p: f[["date"]]
        .join(_vol(f, s.vol_window).rename("v"))
        .set_index("date")["v"]
        .reindex(df["date"])
        .to_numpy()
        for p, f in frames.items()
    }
    own = vols[pair]
    others = [v for p, v in vols.items() if p != pair]
    with np.errstate(invalid="ignore"):
        lower = sum((v < own).astype(int) for v in others)
        higher = sum((v > own).astype(int) for v in others)
    valid = np.isfinite(own)
    assert (df["rank_long"].to_numpy()[valid] == 1 + lower[valid]).all()
    assert (df["rank_short"].to_numpy()[valid] == 1 + higher[valid]).all()
    stacked = np.vstack(list(vols.values()))
    expected_median = np.nanmedian(stacked[:, valid], axis=0)
    assert np.allclose(df["vol_median"].to_numpy()[valid], expected_median)
    n = df["n_ranked"].to_numpy()
    assert n[valid].min() == len(frames) - 1 and n.max() == len(frames)


def test_lowest_vol_goes_long_highest_goes_short(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    low = _analyze(s, frames["P0/USDT:USDT"], "P0/USDT:USDT")
    high = _analyze(s, frames["P10/USDT:USDT"], "P10/USDT:USDT")
    assert low["enter_long"].sum() > 0 and low["enter_short"].sum() == 0
    assert high["enter_short"].sum() > 0 and high["enter_long"].sum() == 0
    for df in (low, high):
        signals = df[SIGNALS].eq(1).any(axis=1)
        assert (df.loc[signals, "date"].dt.hour == s.rebalance_hour).all()
        assert (df.loc[df[["enter_long", "enter_short"]].eq(1).any(axis=1), "n_ranked"] >= s.min_ranked).all()


def test_no_lookahead_across_pairs(frames):
    s = load_strategy(NAME)
    pair = "P5/USDT:USDT"
    s.dp = FakeDataProvider(frames)
    full = _analyze(s, frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[full[SIGNALS].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        s.dp = FakeDataProvider(frames, until=frames[pair]["date"].iloc[i])
        part = _analyze(s, frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"


def test_risk_scale():
    s = load_strategy(NAME)
    assert s.risk_scale(0.4, 0.8) == 1.0  # calmer than the median: full slot
    assert s.risk_scale(1.6, 0.8) == 0.5
    assert s.risk_scale(float("nan"), 0.8) == 1.0
    assert s.risk_scale(0.0, 0.8) == 1.0


class FakeAnalyzedDp:
    def __init__(self, vol, vol_median):
        import pandas as pd

        self.df = pd.DataFrame({"vol": [vol], "vol_median": [vol_median]})

    def get_analyzed_dataframe(self, pair, timeframe):
        return self.df, None


def test_stake_is_slot_of_total_equity_scaled_by_vol(monkeypatch):
    s = load_strategy(NAME)
    monkeypatch.setattr(s, "wallets", FakeWallets(1200.0), raising=False)
    monkeypatch.setitem(s.config, "max_open_trades", 12)

    def stake(max_stake=1e6, side="short"):
        return s.custom_stake_amount("P0/USDT:USDT", None, 1.0, 400.0, 5.0, max_stake, 1.0, None, side)

    monkeypatch.setattr(s, "dp", FakeAnalyzedDp(1.6, 0.8), raising=False)
    assert stake() == pytest.approx(50.0)
    monkeypatch.setattr(s, "dp", FakeAnalyzedDp(0.4, 0.8), raising=False)
    assert stake(side="long") == pytest.approx(100.0)
    assert stake(max_stake=30.0) == 30.0
    monkeypatch.setattr(s, "dp", None, raising=False)
    monkeypatch.setattr(s, "wallets", None, raising=False)
    assert stake() == 400.0
