"""VolumeCapitulationV1: shock entries, mean exit and the 48-hour time stop.

Synthetic data only; nothing here is research evidence.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from conftest import load_strategy
from make_synthetic_data import add_shocks, make_ohlcv

NAME = "VolumeCapitulationV1"
SHOCKS = (800, 1000, 1200)


@pytest.fixture(scope="module")
def analyzed():
    s = load_strategy(NAME)
    df = add_shocks(make_ohlcv("2024-01-01", 1400, "1h", 100.0, seed=7), first=SHOCKS[0], every=200)
    meta = {"pair": "BTC/USDT"}
    df = s.advise_entry(s.advise_indicators(df, meta), meta)
    return s, s.advise_exit(df, meta)


def test_enters_only_on_shock_candles(analyzed):
    _, df = analyzed
    entries = set(df.index[df["enter_long"] == 1])
    assert entries == set(SHOCKS)


def test_entry_needs_both_price_and_volume_shock(analyzed):
    s, df = analyzed
    row = df.loc[SHOCKS[0]]
    assert row["ret"] <= -s.shock_sigma * row["ret_std"]
    assert row["volume"] >= s.volume_mult * row["vol_median"]
    # Nothing before the lookback is filled.
    assert df.loc[: s.lookback - 1, "enter_long"].fillna(0).eq(0).all()


def test_exit_when_back_at_mean(analyzed):
    _, df = analyzed
    exits = df["exit_long"] == 1
    assert exits.any()
    assert (df.loc[exits, "close"] >= df.loc[exits, "close_mean"]).all()
    assert df.loc[SHOCKS[0], "exit_long"] != 1  # the shock candle closes far below its mean


def test_time_stop_after_48_hours():
    s = load_strategy(NAME)
    opened = datetime(2024, 3, 1, tzinfo=timezone.utc)
    trade = SimpleNamespace(open_date_utc=opened)
    assert s.custom_exit("BTC/USDT", trade, opened + timedelta(hours=47), 1.0, 0.0) is None
    assert s.custom_exit("BTC/USDT", trade, opened + timedelta(hours=48), 1.0, 0.0) == "time_48h"
