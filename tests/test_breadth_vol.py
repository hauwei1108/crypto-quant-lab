"""BreadthThrustV1 (H28) and VolTimingV1 (H29): market measures across peers, no lookahead.

Peers come from a fake DataProvider (same pattern as test_cross_sectional.py).
A shared market factor makes the pairs move together so breadth swings and
thrusts actually happen. Synthetic data only; nothing here is research evidence.
"""

import numpy as np
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv
from test_cross_sectional import FakeDataProvider

PEERS = {f"P{i}/USDT": i for i in range(12)}


@pytest.fixture(scope="module")
def frames():
    market = make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=99)
    factor = (market["close"] / 100.0) ** 3  # amplify the common move
    frames = {}
    for pair, seed in PEERS.items():
        df = make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=seed)
        for col in ["open", "high", "low", "close"]:
            df[col] = df[col] * factor
        frames[pair] = df
    frames["P11/USDT"] = frames["P11/USDT"].iloc[400:].reset_index(drop=True)  # late listing
    return frames


def _analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    df[["enter_long", "exit_long"]] = df[["enter_long", "exit_long"]].fillna(0).astype(int)
    return df


def _aligned(frames, dates, series_of):
    return np.vstack(
        [
            f[["date"]].join(series_of(f).rename("v")).set_index("date")["v"].reindex(dates).to_numpy()
            for f in frames.values()
        ]
    )


def test_breadth_matches_direct_count(frames):
    s = load_strategy("BreadthThrustV1")
    s.dp = FakeDataProvider(frames)
    pair = "P3/USDT"
    df = _analyze(s, frames[pair], pair)

    def above(f):
        sma = f["close"].rolling(s.sma_period).mean()
        return (f["close"] > sma).astype(float).where(sma.notna())

    stack = _aligned(frames, df["date"], above)
    count = np.sum(~np.isnan(stack), axis=0)
    valid = count >= s.min_pairs
    expected = np.nanmean(stack[:, valid], axis=0)
    assert np.allclose(df["breadth"].to_numpy()[valid], expected)
    assert df["breadth"].isna().sum() == (~valid).sum()


def test_breadth_thrust_entries_and_exits(frames):
    s = load_strategy("BreadthThrustV1")
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["P3/USDT"], "P3/USDT")
    entries = df[df["enter_long"] == 1]
    assert len(entries) > 0, "the shared factor should produce at least one thrust"
    assert (entries["breadth"] >= s.high).all() and (entries["breadth_low"] <= s.low).all()
    assert (df.loc[df["exit_long"] == 1, "breadth"] < s.exit_level).all()
    assert df["exit_long"].sum() > 0


def test_breadth_time_stop():
    from datetime import datetime, timedelta, timezone

    s = load_strategy("BreadthThrustV1")

    class T:
        open_date_utc = datetime(2024, 1, 1, tzinfo=timezone.utc)

    t = T()
    assert s.custom_exit("P0/USDT", t, t.open_date_utc + timedelta(days=19, hours=20), 1.0, 0.0) is None
    assert s.custom_exit("P0/USDT", t, t.open_date_utc + timedelta(days=20), 1.0, 0.0) == "time_20d"


def test_vol_timing_uses_market_return(frames):
    s = load_strategy("VolTimingV1")
    s.dp = FakeDataProvider(frames)
    pair = "P3/USDT"
    df = _analyze(s, frames[pair], pair)
    stack = _aligned(frames, df["date"], lambda f: np.log(f["close"] / f["close"].shift(1)))
    count = np.sum(~np.isnan(stack), axis=0)
    valid = count >= s.min_pairs
    assert np.allclose(df["mkt_ret"].to_numpy()[valid], np.nanmean(stack[:, valid], axis=0))
    vol = df["mkt_ret"].rolling(s.vol_window).std()
    assert np.allclose(df["mkt_vol"], vol, equal_nan=True)
    assert np.allclose(df["vol_ref"], vol.rolling(s.ref_window).median(), equal_nan=True)


def test_vol_timing_signals_once_a_day(frames):
    s = load_strategy("VolTimingV1")
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["P3/USDT"], "P3/USDT")
    entries, exits = df[df["enter_long"] == 1], df[df["exit_long"] == 1]
    assert len(entries) > 0 and len(exits) > 0
    assert (entries["date"].dt.hour == s.check_hour).all() and (exits["date"].dt.hour == s.check_hour).all()
    assert (entries["mkt_vol"] < entries["vol_ref"]).all()
    assert (exits["mkt_vol"] > exits["vol_ref"]).all()


@pytest.mark.parametrize("name", ["BreadthThrustV1", "VolTimingV1"])
def test_no_lookahead_across_pairs(frames, name):
    s = load_strategy(name)
    pair = "P5/USDT"
    s.dp = FakeDataProvider(frames)
    full = _analyze(s, frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[(full["enter_long"] == 1) | (full["exit_long"] == 1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        s.dp = FakeDataProvider(frames, until=frames[pair]["date"].iloc[i])
        part = _analyze(s, frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"
