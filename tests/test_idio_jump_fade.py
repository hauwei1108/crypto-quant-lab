"""IdioJumpFadeV1: BTC read from a fake DataProvider, BTC-flat filter, no lookahead.

Synthetic data only; nothing here is research evidence.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv
from test_cross_sectional import FakeDataProvider

NAME = "IdioJumpFadeV1"
SIGNALS = ["enter_long", "enter_short"]
ALT = "ETH/USDT:USDT"
BTC = "BTC/USDT:USDT"


@pytest.fixture(scope="module")
def frames():
    btc = make_ohlcv("2024-01-01", 1500, "1h", 40000.0, seed=3)
    alt = make_ohlcv("2024-01-01", 1500, "1h", 2000.0, seed=4)
    # Wider alt hours so the 4% jumps occur often enough to test.
    for col in ["open", "high", "low", "close"]:
        alt[col] = 2000.0 * (alt[col] / 2000.0) ** 4
    return {BTC: btc, ALT: alt}


def _analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in SIGNALS:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def test_entries_fade_jumps_only_when_btc_flat(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames[ALT], ALT)
    btc_ret = frames[BTC]["close"].pct_change().to_numpy()
    assert np.allclose(df["btc_ret"].to_numpy(), btc_ret, equal_nan=True)
    longs, shorts = df["enter_long"] == 1, df["enter_short"] == 1
    assert longs.sum() > 0 and shorts.sum() > 0
    assert (df.loc[longs, "ret"] <= -s.jump).all()
    assert (df.loc[shorts, "ret"] >= s.jump).all()
    assert (df.loc[longs | shorts, "btc_ret"].abs() <= s.btc_flat).all()
    # Jumps while BTC is not flat are skipped.
    jumps = df["ret"].abs() >= s.jump
    assert (jumps & (df["btc_ret"].abs() > s.btc_flat)).sum() > 0
    assert not (longs | shorts)[jumps & (df["btc_ret"].abs() > s.btc_flat)].any()
    # Exits fire once half of the latest jump has reverted.
    exits_long = df.get("exit_long", 0) == 1
    assert exits_long.sum() > 0
    assert (df.loc[exits_long, "close"] >= df.loc[exits_long, "down_mid"]).all()
    i = df.index[longs][0]
    assert df.loc[i, "down_mid"] == pytest.approx((df.loc[i, "close"] + df.loc[i - 1, "close"]) / 2)


def test_btc_itself_never_trades(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames[BTC], BTC)
    assert df[SIGNALS].sum().sum() == 0


def test_no_lookahead_across_pairs(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    full = _analyze(s, frames[ALT], ALT)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[full[SIGNALS].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        s.dp = FakeDataProvider(frames, until=frames[ALT]["date"].iloc[i])
        part = _analyze(s, frames[ALT].iloc[: i + 1].copy(), ALT)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"


def test_time_stop_after_12_hours_and_leverage_1():
    s = load_strategy(NAME)
    opened = datetime(2024, 3, 1, tzinfo=timezone.utc)
    trade = SimpleNamespace(open_date_utc=opened)
    assert s.custom_exit(ALT, trade, opened + timedelta(hours=11), 1.0, 0.0) is None
    assert s.custom_exit(ALT, trade, opened + timedelta(hours=12), 1.0, 0.0) == "time_12h"
    assert s.leverage(ALT, None, 1.0, 5.0, 10.0, None, "short") == 1.0
