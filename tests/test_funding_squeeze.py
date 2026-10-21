"""FundingSqueezeV1: own 3-day funding sum, extreme-level entries, no lookahead.

Reuses the fake funding DataProvider from test_funding_carry.py.
Synthetic data only; nothing here is research evidence.
"""

import numpy as np
import pandas as pd
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv
from test_funding_carry import SIGNALS, FakeDataProvider, analyze

NAME = "FundingSqueezeV1"
PAIRS = [f"P{i}/USDT:USDT" for i in range(3)]


def make_funding(start, days, seed, base):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start, periods=days * 3, freq="8h", tz="UTC")
    # Slow swings between negative and very high funding so both sides trigger.
    swing = 0.0004 * np.sin(np.arange(len(dates)) / 25.0)
    rates = base + swing + rng.normal(0, 0.00005, len(dates))
    return pd.DataFrame({"date": dates, "funding_rate": rates, "open": rates})


@pytest.fixture(scope="module")
def data():
    candles = {p: make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=i) for i, p in enumerate(PAIRS)}
    funding = {p: make_funding("2023-12-20", 260, 200 + i, 0.0001) for i, p in enumerate(PAIRS)}
    funding[PAIRS[2]] = funding[PAIRS[2]].iloc[:500].reset_index(drop=True)  # data stops early
    return candles, funding


def expected_funding_3d(funding, dates):
    out = []
    first = funding["date"].iloc[0]
    for d in dates:
        past = funding[funding["date"] <= d]
        if past.empty or d - past["date"].iloc[-1] > pd.Timedelta(days=1):
            out.append(np.nan)
            continue
        last = past["date"].iloc[-1]
        if last < first + pd.Timedelta(days=3):
            out.append(np.nan)
            continue
        window = past[past["date"] > last - pd.Timedelta(days=3)]
        out.append(window["funding_rate"].sum())
    return np.array(out)


def test_funding_3d_matches_direct_sum(data):
    candles, funding = data
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, funding)
    for pair in (PAIRS[0], PAIRS[2]):
        df = analyze(s, candles[pair], pair)
        rows = list(range(0, 1500, 37))
        expected = expected_funding_3d(funding[pair], df["date"].iloc[rows])
        assert np.allclose(df["funding_3d"].iloc[rows].to_numpy(), expected, equal_nan=True)
    stale = analyze(s, candles[PAIRS[2]], PAIRS[2])
    assert stale["funding_3d"].iloc[-1:].isna().all()  # funding stopped -> no signal
    assert stale[SIGNALS].iloc[-50:].eq(0).all().all()


def test_entries_and_exits_follow_thresholds(data):
    candles, funding = data
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, funding)
    df = analyze(s, candles[PAIRS[0]], PAIRS[0])
    f = df["funding_3d"]
    assert df["enter_long"].sum() > 0 and df["enter_short"].sum() > 0
    assert (f[df["enter_long"] == 1] < 0).all()
    assert (f[df["enter_short"] == 1] > s.short_above).all()
    assert (f[df["exit_long"] == 1] >= s.long_exit).all()
    assert (f[df["exit_short"] == 1] <= s.short_exit).all()
    assert not (df["enter_long"].eq(1) & df["enter_short"].eq(1)).any()


def test_no_lookahead_in_funding(data):
    candles, funding = data
    s = load_strategy(NAME)
    pair = PAIRS[1]
    s.dp = FakeDataProvider(candles, funding)
    full = analyze(s, candles[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[full[SIGNALS].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        s.dp = FakeDataProvider(candles, funding, until=candles[pair]["date"].iloc[i])
        part = analyze(s, candles[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"
