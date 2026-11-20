"""BtcLeadLagV1: BTC read from a fake DataProvider, BTC never trades, no lookahead.

Synthetic data only; nothing here is research evidence.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv
from test_cross_sectional import FakeDataProvider

NAME = "BtcLeadLagV1"
SIGNALS = ["enter_long", "exit_long"]


@pytest.fixture(scope="module")
def frames():
    btc = make_ohlcv("2024-01-01", 1500, "1h", 40000.0, seed=3)
    # Wider BTC hours so the +1.5% trigger fires often enough to test.
    for col in ["open", "high", "low", "close"]:
        btc[col] = 40000.0 * (btc[col] / 40000.0) ** 2.5
    return {"BTC/USDT": btc, "ETH/USDT": make_ohlcv("2024-01-01", 1500, "1h", 2000.0, seed=4)}


def _analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in SIGNALS:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def test_entries_follow_btc_jump_and_alt_lag(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["ETH/USDT"], "ETH/USDT")
    btc_ret = frames["BTC/USDT"]["close"].pct_change().to_numpy()
    assert np.allclose(df["btc_ret"].to_numpy(), btc_ret, equal_nan=True)
    entries = df["enter_long"] == 1
    assert entries.sum() > 0
    assert (df.loc[entries, "btc_ret"] >= s.btc_jump).all()
    assert (df.loc[entries, "ret"] < s.lag_ratio * df.loc[entries, "btc_ret"]).all()
    exits = df["exit_long"] == 1
    assert (df.loc[exits, "ret_6"] >= df.loc[exits, "btc_ret_6"]).all()


def test_btc_itself_never_trades(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["BTC/USDT"], "BTC/USDT")
    assert df["enter_long"].sum() == 0


def test_no_lookahead_across_pairs(frames):
    s = load_strategy(NAME)
    pair = "ETH/USDT"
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


def test_time_stop_after_6_hours():
    s = load_strategy(NAME)
    opened = datetime(2024, 3, 1, tzinfo=timezone.utc)
    trade = SimpleNamespace(open_date_utc=opened)
    assert s.custom_exit("ETH/USDT", trade, opened + timedelta(hours=5), 1.0, 0.0) is None
    assert s.custom_exit("ETH/USDT", trade, opened + timedelta(hours=6), 1.0, 0.0) == "time_6h"
