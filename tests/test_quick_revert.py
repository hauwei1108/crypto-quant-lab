"""QuickRevertV1 (H31): fixed payoff and entry rule. Synthetic data only; not research evidence."""

from datetime import datetime, timedelta, timezone

import talib.abstract as ta
from conftest import load_strategy
from make_synthetic_data import make_ohlcv

NAME = "QuickRevertV1"


def test_payoff_is_fixed():
    s = load_strategy(NAME)
    assert s.minimal_roi == {0: 0.03}
    assert s.stoploss == -0.06
    assert s.trailing_stop is False
    assert s.use_exit_signal is False


def test_entries_are_oversold_in_uptrend():
    s = load_strategy(NAME)
    df = make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=3)
    meta = {"pair": "ETH/USDT"}
    df = s.advise_entry(s.advise_indicators(df, meta), meta)
    entries = df[df["enter_long"] == 1]
    assert len(entries) > 0
    assert (entries["rsi"] < 10).all() and (entries["close"] > entries["sma_trend"]).all()
    assert (df["rsi"] == ta.RSI(df, timeperiod=2)).sum() == df["rsi"].notna().sum()


def test_time_stop():
    s = load_strategy(NAME)

    class T:
        open_date_utc = datetime(2024, 1, 1, tzinfo=timezone.utc)

    t = T()
    assert s.custom_exit("ETH/USDT", t, t.open_date_utc + timedelta(days=4, hours=20), 1.0, 0.0) is None
    assert s.custom_exit("ETH/USDT", t, t.open_date_utc + timedelta(days=5), 1.0, 0.0) == "time_5d"
