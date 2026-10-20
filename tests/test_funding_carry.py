"""FundingCarryLsV1 reads every pair's funding-rate history through the DataProvider.

A fake DataProvider serves synthetic 4h candles and 8-hourly funding rates;
the tests check the 7-day funding sum, the tie-broken ranks, the median side
rule, stale-data handling and that truncating every pair's funding at a
candle's open time leaves that candle unchanged. Synthetic data only; nothing
here is research evidence.
"""

import numpy as np
import pandas as pd
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv

NAME = "FundingCarryLsV1"
PAIRS = [f"P{i}/USDT:USDT" for i in range(12)]
SIGNALS = ["enter_long", "exit_long", "enter_short", "exit_short"]


class FakeDataProvider:
    def __init__(self, candles, funding, until=None):
        self.candles, self.funding, self.until = candles, funding, until

    def current_whitelist(self):
        return list(self.candles)

    def get_funding_rate_timeframe(self):
        return "1h"

    def get_pair_dataframe(self, pair, timeframe=None, candle_type=""):
        assert candle_type == "funding_rate" and timeframe == "1h"
        df = self.funding[pair]
        return df if self.until is None else df[df["date"] <= self.until].copy()


def make_funding(start, days, seed, base):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start, periods=days * 3, freq="8h", tz="UTC")
    # Quiet stretches settle exactly at the base rate (ties), others drift apart.
    rates = np.where(rng.random(len(dates)) < 0.3, 0.0001, base + rng.normal(0, 0.0002, len(dates)))
    return pd.DataFrame({"date": dates, "funding_rate": rates, "open": rates})


@pytest.fixture(scope="module")
def data():
    candles = {p: make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=i) for i, p in enumerate(PAIRS)}
    funding = {p: make_funding("2023-12-20", 260, 100 + i, 0.0001 * (i % 4)) for i, p in enumerate(PAIRS)}
    funding[PAIRS[11]] = funding[PAIRS[11]].iloc[150:].reset_index(drop=True)  # late listing
    funding[PAIRS[10]] = funding[PAIRS[10]].iloc[:500].reset_index(drop=True)  # data stops early
    return candles, funding


def analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in SIGNALS:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def expected_funding_7d(funding, dates):
    """Direct recomputation: sum of settlements in (open - 7d, open], NaN if history < 7d or stale > 1d."""
    out = []
    first = funding["date"].iloc[0]
    for d in dates:
        past = funding[funding["date"] <= d]
        if past.empty or d - past["date"].iloc[-1] > pd.Timedelta(days=1):
            out.append(np.nan)
            continue
        last = past["date"].iloc[-1]
        if last < first + pd.Timedelta(days=7):
            out.append(np.nan)
            continue
        window = past[past["date"] > last - pd.Timedelta(days=7)]
        out.append(window["funding_rate"].sum())
    return np.array(out)


def test_funding_sum_and_tie_broken_ranks(data):
    candles, funding = data
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, funding)
    pair = PAIRS[2]
    df = analyze(s, candles[pair], pair)
    rows = np.arange(0, len(df), 37)
    dates = df["date"].iloc[rows]
    scores = {p: expected_funding_7d(funding[p], dates) for p in PAIRS}
    own = scores[pair]
    assert np.allclose(df["funding_7d"].to_numpy()[rows], own, equal_nan=True)
    idx = PAIRS.index(pair)
    with np.errstate(invalid="ignore"):
        tie = [(scores[p] == own) & (PAIRS.index(p) < idx) for p in PAIRS if p != pair]
        higher = sum((scores[p] > own) | t for p, t in zip([q for q in PAIRS if q != pair], tie))
        lower = sum((scores[p] < own) | t for p, t in zip([q for q in PAIRS if q != pair], tie))
    valid = np.isfinite(own)
    assert valid.sum() > 20
    assert (df["rank_short"].to_numpy()[rows][valid] == 1 + higher[valid]).all()
    assert (df["rank_long"].to_numpy()[rows][valid] == 1 + lower[valid]).all()
    stacked = np.vstack([scores[p] for p in PAIRS])
    assert (df["n_ranked"].to_numpy()[rows] == np.isfinite(stacked).sum(axis=0)).all()


def test_late_and_stale_funding_is_missing(data):
    candles, funding = data
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, funding)
    late = analyze(s, candles[PAIRS[11]], PAIRS[11])
    first = funding[PAIRS[11]]["date"].iloc[0]
    assert late.loc[late["date"] < first + pd.Timedelta(days=7), "funding_7d"].isna().all()
    assert late["funding_7d"].notna().any()
    stale = analyze(s, candles[PAIRS[10]], PAIRS[10])
    last = funding[PAIRS[10]]["date"].iloc[-1]
    assert stale.loc[stale["date"] > last + pd.Timedelta(days=1), "funding_7d"].isna().all()
    after = stale["date"] > last + pd.Timedelta(days=1)
    assert not stale.loc[after, ["enter_long", "enter_short"]].eq(1).any().any()


def test_trades_both_sides_on_the_right_side_of_the_median(data):
    candles, funding = data
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, funding)
    entries = {"long": 0, "short": 0}
    for pair in PAIRS:
        df = analyze(s, candles[pair], pair)
        signals = df[SIGNALS].eq(1).any(axis=1)
        assert (df.loc[signals, "date"].dt.hour == s.rebalance_hour).all()
        el, es = df["enter_long"] == 1, df["enter_short"] == 1
        assert not (el & es).any()
        assert (df.loc[el, "rank_long"] <= s.top_k).all()
        assert (df.loc[es, "rank_short"] <= s.top_k).all()
        assert (df.loc[el, "funding_7d"] < df.loc[el, "funding_median"]).all()
        assert (df.loc[es, "funding_7d"] > df.loc[es, "funding_median"]).all()
        assert (df.loc[el | es, "n_ranked"] >= s.min_ranked).all()
        entries["long"] += int(el.sum())
        entries["short"] += int(es.sum())
    assert entries["long"] > 0 and entries["short"] > 0


def test_no_spread_no_position():
    candles = {p: make_ohlcv("2024-01-01", 600, "4h", 100.0, seed=i) for i, p in enumerate(PAIRS)}
    dates = pd.date_range("2023-12-20", periods=3 * 120, freq="8h", tz="UTC")
    flat = pd.DataFrame({"date": dates, "funding_rate": 0.0001, "open": 0.0001})
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(candles, {p: flat for p in PAIRS})
    for pair in PAIRS:
        df = analyze(s, candles[pair], pair)
        assert df["funding_7d"].notna().any()
        assert not df[["enter_long", "enter_short"]].eq(1).any().any()


def test_no_lookahead_across_pairs(data):
    candles, funding = data
    s = load_strategy(NAME)
    pair = PAIRS[5]
    s.dp = FakeDataProvider(candles, funding)
    full = analyze(s, candles[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[full[SIGNALS].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= 100][:30]) | {300, 600, 900})
    for i in rows:
        cut = candles[pair]["date"].iloc[i]
        s.dp = FakeDataProvider(candles, funding, until=cut)
        part = analyze(s, candles[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"
