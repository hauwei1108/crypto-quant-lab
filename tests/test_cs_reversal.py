"""CsReversalLsV1: 7-day ranks with the sides swapped, no lookahead.

Reuses the fake DataProvider and frames from test_cross_sectional.py.
Synthetic data only; nothing here is research evidence.
"""

import numpy as np
from conftest import load_strategy
from test_cross_sectional import FakeDataProvider, _analyze_ls, ls_frames  # noqa: F401

NAME = "CsReversalLsV1"


def test_losers_rank_first_for_longs(ls_frames):  # noqa: F811
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(ls_frames)
    pair = "P0/USDT:USDT"
    df = _analyze_ls(s, ls_frames[pair], pair)
    w = s.mom_window
    assert w == 42
    rets = {
        p: f[["date"]]
        .join(f["close"] / f["close"].shift(w) - 1)
        .set_index("date")["close"]
        .reindex(df["date"])
        .to_numpy()
        for p, f in ls_frames.items()
    }
    own = rets[pair]
    others = [m for p, m in rets.items() if p != pair]
    with np.errstate(invalid="ignore"):
        higher = sum((m > own).astype(int) for m in others)
        lower = sum((m < own).astype(int) for m in others)
    valid = np.isfinite(own)
    assert (df["rank_long"].to_numpy()[valid] == 1 + lower[valid]).all()
    assert (df["rank_short"].to_numpy()[valid] == 1 + higher[valid]).all()


def test_trades_both_sides_on_rebalance_candles(ls_frames):  # noqa: F811
    s = load_strategy(NAME)
    s.dp = FakeDataProvider(ls_frames)
    pair = "P3/USDT:USDT"
    df = _analyze_ls(s, ls_frames[pair], pair)
    signals = df[["enter_long", "exit_long", "enter_short", "exit_short"]].eq(1).any(axis=1)
    assert df["enter_long"].sum() > 0 and df["enter_short"].sum() > 0
    assert (df.loc[signals, "date"].dt.hour == s.rebalance_hour).all()
    assert (df.loc[df["enter_long"] == 1, "rank_long"] <= s.top_k).all()
    assert (df.loc[df["enter_short"] == 1, "rank_short"] <= s.top_k).all()
    assert not (df["enter_long"].eq(1) & df["enter_short"].eq(1)).any()


def test_no_lookahead_across_pairs(ls_frames):  # noqa: F811
    s = load_strategy(NAME)
    pair = "P5/USDT:USDT"
    s.dp = FakeDataProvider(ls_frames)
    full = _analyze_ls(s, ls_frames[pair], pair)
    numeric = list(full.select_dtypes(include="number").columns)
    cols = ["enter_long", "exit_long", "enter_short", "exit_short"]
    signal_rows = full.index[full[cols].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= s.startup_candle_count][:30]) | {600, 900, 1200})
    for i in rows:
        s.dp = FakeDataProvider(ls_frames, until=ls_frames[pair]["date"].iloc[i])
        part = _analyze_ls(s, ls_frames[pair].iloc[: i + 1].copy(), pair)
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: {bad}"
