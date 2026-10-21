"""TimeOfDayV1 and TurnOfMonthV1: signals depend on the clock only.

Synthetic data only; nothing here is research evidence.
"""

import pandas as pd
from conftest import load_strategy
from make_synthetic_data import make_ohlcv


def _analyze(strategy, df):
    meta = {"pair": "BTC/USDT"}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in ["enter_long", "exit_long"]:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def test_time_of_day_enters_and_exits_on_the_hours():
    s = load_strategy("TimeOfDayV1")
    s.entry_hour.value, s.hold_hours.value = 22, 5
    df = _analyze(s, make_ohlcv("2024-01-01", 24 * 10, "1h", 100.0, seed=1))
    assert (df.loc[df["enter_long"] == 1, "date"].dt.hour == 22).all()
    assert (df.loc[df["exit_long"] == 1, "date"].dt.hour == 3).all()
    assert df["enter_long"].sum() == 10 and df["exit_long"].sum() == 10


def test_turn_of_month_window():
    s = load_strategy("TurnOfMonthV1")
    df = _analyze(s, make_ohlcv("2024-01-01", 6 * 120, "4h", 100.0, seed=1))
    entries = df.loc[df["enter_long"] == 1, "date"]
    exits = df.loc[df["exit_long"] == 1, "date"]
    # Day before the last day of Jan, Feb (leap year), Mar, Apr at 20:00 UTC.
    assert list(entries) == [
        pd.Timestamp(d, tz="UTC")
        for d in ["2024-01-30 20:00", "2024-02-28 20:00", "2024-03-30 20:00", "2024-04-29 20:00"]
    ]
    assert list(exits.dt.day.unique()) == [3] and (exits.dt.hour == 20).all()
    assert len(exits) == 4
