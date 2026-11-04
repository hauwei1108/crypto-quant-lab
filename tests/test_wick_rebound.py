"""WickReboundV1 (H34): candle-shape entry and 12h time stop. Synthetic data only."""

from datetime import datetime, timedelta, timezone

import pandas as pd
from conftest import load_strategy

NAME = "WickReboundV1"


def _frame(rows):
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["volume"] = 1.0
    df["date"] = pd.date_range("2024-01-01", periods=len(df), freq="1h", tz="UTC")
    return df


def test_entry_needs_drop_and_recovered_wick():
    s = load_strategy(NAME)
    df = _frame(
        [
            [100, 101, 96, 100],  # -4% low, wick 4 of 5 = 80% -> entry
            [100, 101, 96, 97],  # -4% low, wick 1 of 5 = 20% -> no
            [100, 101, 98, 100.5],  # -2% low -> no
            [100, 100, 97, 99.8],  # -3% low, wick 2.8 of 3 -> entry
        ]
    )
    meta = {"pair": "ETH/USDT"}
    out = s.advise_entry(s.advise_indicators(df, meta), meta)
    assert out["enter_long"].fillna(0).tolist() == [1, 0, 0, 1]


def test_time_stop_12h():
    s = load_strategy(NAME)

    class T:
        open_date_utc = datetime(2024, 1, 1, tzinfo=timezone.utc)

    t = T()
    assert s.custom_exit("ETH/USDT", t, t.open_date_utc + timedelta(hours=11), 1.0, 0.0) is None
    assert s.custom_exit("ETH/USDT", t, t.open_date_utc + timedelta(hours=12), 1.0, 0.0) == "time_12h"
    assert s.use_exit_signal is False and s.minimal_roi == {0: 100} and s.stoploss == -0.20
