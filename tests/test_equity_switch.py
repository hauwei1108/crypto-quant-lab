"""TsMomentumEqV1 (H33): equity-curve switch and unchanged H14 signals. Synthetic data only."""

from datetime import datetime, timedelta, timezone

from conftest import load_strategy
from make_synthetic_data import make_ohlcv

T0 = datetime(2024, 3, 1, tzinfo=timezone.utc)


def test_switch_rule():
    s = load_strategy("TsMomentumEqV1")
    rule = s.equity_allows_entry
    assert rule([], T0)  # no closed trades: flat equity, entries allowed
    # a loss yesterday puts equity below its 30-day average -> pause
    assert not rule([(T0 - timedelta(days=1), -10.0)], T0)
    # a gain yesterday -> above average -> allowed
    assert rule([(T0 - timedelta(days=1), 10.0)], T0)
    # a loss 31 days ago is already in every point of the window -> flat -> allowed
    assert rule([(T0 - timedelta(days=31), -10.0)], T0)
    # trades closed after `now` are ignored (no lookahead)
    assert rule([(T0 + timedelta(hours=1), -10.0)], T0)


def test_signals_match_h14():
    eq, base = load_strategy("TsMomentumEqV1"), load_strategy("TsMomentumV3")
    df = make_ohlcv("2024-01-01", 1500, "4h", 100.0, seed=5)
    meta = {"pair": "ETH/USDT"}
    a = eq.advise_exit(eq.advise_entry(eq.advise_indicators(df.copy(), meta), meta), meta)
    b = base.advise_exit(base.advise_entry(base.advise_indicators(df.copy(), meta), meta), meta)
    assert (a["enter_long"].fillna(0) == b["enter_long"].fillna(0)).all()
    assert (a["exit_long"].fillna(0) == b["exit_long"].fillna(0)).all()
    assert eq.stoploss == base.stoploss and eq.equity_ma_days == 30
