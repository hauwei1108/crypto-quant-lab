"""Cross-sectional strategies read peer pairs through the DataProvider.

The generic contract tests run without a DataProvider; these tests give the
strategy a fake one so the ranking and BTC-regime merge are exercised, and
check that removing future candles from *every* pair leaves past rows as is.
Synthetic data only; nothing here is research evidence.
"""

import numpy as np
import pytest
from conftest import load_strategy
from make_synthetic_data import make_ohlcv

PEERS = {"BTC/USDT": 1, "ETH/USDT": 2, "BNB/USDT": 3}
NAME = "CsMomentumV1"


class FakeDataProvider:
    def __init__(self, frames, until=None):
        self.frames, self.until = frames, until

    def current_whitelist(self):
        return list(self.frames)

    def get_pair_dataframe(self, pair, timeframe=None, candle_type=""):
        df = self.frames[pair]
        return df if self.until is None else df[df["date"] <= self.until].copy()


@pytest.fixture(scope="module")
def frames():
    return {pair: make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=seed) for pair, seed in PEERS.items()}


def _analyze(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    df[["enter_long", "exit_long"]] = df[["enter_long", "exit_long"]].fillna(0).astype(int)
    return df


def test_rank_uses_peers(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["ETH/USDT"], "ETH/USDT")
    w = s.mom_window.value
    valid = df[f"mom_{w}"].notna()
    assert set(df.loc[valid, f"rank_{w}"].unique()) == {1, 2, 3}
    # Rank must match a direct recomputation on the same candle.
    moms = {p: f["close"] / f["close"].shift(w) - 1 for p, f in frames.items()}
    expected = 1 + sum((moms[p] > moms["ETH/USDT"]).astype(int) for p in frames if p != "ETH/USDT")
    assert (df.loc[valid, f"rank_{w}"] == expected[valid]).all()
    assert df["enter_long"].sum() > 0 and df["exit_long"].sum() > 0


def test_regime_comes_from_btc(frames):
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["ETH/USDT"], "ETH/USDT")
    btc = frames["BTC/USDT"]
    btc_up = (btc["close"] > btc["close"].rolling(s.regime_period).mean()).astype(int)
    assert (df["regime_up"].to_numpy() == btc_up.to_numpy()).all()


def test_no_lookahead_across_pairs(frames):
    s = load_strategy(NAME)
    pair = "BNB/USDT"
    s.dp = FakeDataProvider(frames)
    full = _analyze(s, frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[(full["enter_long"] == 1) | (full["exit_long"] == 1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        cut = frames[pair]["date"].iloc[i]
        s.dp = FakeDataProvider(frames, until=cut)
        part = _analyze(s, frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"


BTC_REGIME = "TurtleRegimeV3"


def test_btc_regime_filter_reads_btc(frames):
    s = load_strategy(BTC_REGIME)
    s.dp = FakeDataProvider(frames)
    df = _analyze(s, frames["ETH/USDT"], "ETH/USDT")
    btc = frames["BTC/USDT"]
    btc_up = (btc["close"] > btc["close"].rolling(s.btc_regime_period).mean()).astype(int)
    assert (df["btc_regime_up"].to_numpy() == btc_up.to_numpy()).all()
    assert df["enter_long"].sum() > 0
    assert (df.loc[df["enter_long"] == 1, "btc_regime_up"] == 1).all()
    # The filter must bind on this data, i.e. some V2-style entries are dropped.
    v2 = _analyze(load_strategy("TurtleRegimeV2"), frames["ETH/USDT"], "ETH/USDT")
    assert v2["enter_long"].sum() > df["enter_long"].sum()


def test_btc_regime_no_lookahead_across_pairs(frames):
    s = load_strategy(BTC_REGIME)
    pair = "ETH/USDT"
    s.dp = FakeDataProvider(frames)
    full = _analyze(s, frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[(full["enter_long"] == 1) | (full["exit_long"] == 1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        cut = frames[pair]["date"].iloc[i]
        s.dp = FakeDataProvider(frames, until=cut)
        part = _analyze(s, frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"


LS = "CsMomentumLsV1"
LS_PEERS = {f"P{i}/USDT:USDT": i for i in range(12)}


class FakeWallets:
    def __init__(self, total):
        self.total = total

    def get_total_stake_amount(self):
        return self.total


@pytest.fixture(scope="module")
def ls_frames():
    frames = {pair: make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=seed) for pair, seed in LS_PEERS.items()}
    # A late listing: its candles start 400 candles after the others.
    frames["P11/USDT:USDT"] = frames["P11/USDT:USDT"].iloc[400:].reset_index(drop=True)
    return frames


def _analyze_ls(strategy, df, pair):
    meta = {"pair": pair}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    cols = ["enter_long", "exit_long", "enter_short", "exit_short"]
    for col in cols:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


def test_ls_ranks_long_and_short_against_listed_peers(ls_frames):
    s = load_strategy(LS)
    s.dp = FakeDataProvider(ls_frames)
    pair = "P0/USDT:USDT"
    df = _analyze_ls(s, ls_frames[pair], pair)
    w = s.mom_window
    moms = {
        p: f[["date"]]
        .join(f["close"] / f["close"].shift(w) - 1)
        .set_index("date")["close"]
        .reindex(df["date"])
        .to_numpy()
        for p, f in ls_frames.items()
    }
    own = moms[pair]
    others = [m for p, m in moms.items() if p != pair]
    with np.errstate(invalid="ignore"):
        higher = sum((m > own).astype(int) for m in others)
        lower = sum((m < own).astype(int) for m in others)
    valid = np.isfinite(own)
    assert (df["rank_long"].to_numpy()[valid] == 1 + higher[valid]).all()
    assert (df["rank_short"].to_numpy()[valid] == 1 + lower[valid]).all()
    # The late listing is left out of the count until it has momentum.
    n = df["n_ranked"].to_numpy()
    assert n[valid].min() == len(ls_frames) - 1 and n.max() == len(ls_frames)


def test_ls_trades_both_sides_only_on_rebalance_candles(ls_frames):
    s = load_strategy(LS)
    s.dp = FakeDataProvider(ls_frames)
    pair = "P3/USDT:USDT"
    df = _analyze_ls(s, ls_frames[pair], pair)
    signals = df[["enter_long", "exit_long", "enter_short", "exit_short"]].eq(1).any(axis=1)
    assert df["enter_long"].sum() > 0 and df["enter_short"].sum() > 0
    assert (df.loc[signals, "date"].dt.hour == s.rebalance_hour).all()
    assert (df.loc[df["enter_long"] == 1, "rank_long"] <= s.top_k).all()
    assert (df.loc[df["enter_short"] == 1, "rank_short"] <= s.top_k).all()
    assert not (df["enter_long"].eq(1) & df["enter_short"].eq(1)).any()
    assert (df.loc[(df["enter_long"] == 1) | (df["enter_short"] == 1), "n_ranked"] >= s.min_ranked).all()


def test_ls_no_lookahead_across_pairs(ls_frames):
    s = load_strategy(LS)
    pair = "P5/USDT:USDT"
    s.dp = FakeDataProvider(ls_frames)
    full = _analyze_ls(s, ls_frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    signal_rows = full.index[full[["enter_long", "exit_long", "enter_short", "exit_short"]].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        cut = ls_frames[pair]["date"].iloc[i]
        s.dp = FakeDataProvider(ls_frames, until=cut)
        part = _analyze_ls(s, ls_frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"


def test_ls_stake_is_equal_slot_of_total_equity(monkeypatch):
    s = load_strategy(LS)
    monkeypatch.setattr(s, "wallets", FakeWallets(1200.0), raising=False)
    monkeypatch.setitem(s.config, "max_open_trades", 12)

    def stake(max_stake=1e6, side="long"):
        return s.custom_stake_amount(
            "P0/USDT:USDT", None, 1.0, 400.0, 5.0, max_stake, 1.0, None, side
        )  # fmt: skip

    assert stake(side="long") == stake(side="short") == 100.0
    assert stake(max_stake=50.0) == 50.0
    monkeypatch.setattr(s, "wallets", None, raising=False)
    assert stake() == 400.0
