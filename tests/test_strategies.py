"""Strategy contract tests on synthetic candles (no network, no exchange)."""

import numpy as np
import pytest
from conftest import FREQAI_STRATEGIES, FUTURES_STRATEGIES, STRATEGIES, STRATEGY_DIR, load_strategy
from make_synthetic_data import add_shocks, add_wicks, make_ohlcv

SIGNAL_COLS = ["enter_long", "exit_long", "enter_short", "exit_short"]


def _analyze(strategy, df):
    meta = {"pair": "BTC/USDT:USDT" if strategy.can_short else "BTC/USDT"}
    df = strategy.advise_indicators(df.copy(), meta)
    df = strategy.advise_entry(df, meta)
    df = strategy.advise_exit(df, meta)
    for col in SIGNAL_COLS:
        df[col] = df[col].fillna(0).astype(int) if col in df else 0
    return df


NO_EXIT_SIGNAL = {"WickReboundV2"}

ALLOWED_TIMEFRAMES = {"1h", "4h"}  # must match research/splits.json "timeframes"


# Seed per timeframe: the 4h series with seed 7 is almost all downtrend (no
# signals for trend-filtered strategies); seed 1 has both up and down regimes.
SYNTHETIC_SEED = {"1h": 7, "4h": 1}


@pytest.fixture(scope="module")
def candles_by_tf():
    candles = {
        tf: make_ohlcv("2024-01-01", 1500, tf, 40000.0, seed=SYNTHETIC_SEED[tf]) for tf in SYNTHETIC_SEED
    }
    candles["1h"] = add_wicks(add_shocks(candles["1h"], every=250, recover=0.6))
    return candles


def test_every_strategy_file_is_listed():
    files = sorted(p.stem for p in STRATEGY_DIR.glob("*.py") if not p.name.startswith("_"))
    assert files == sorted([*STRATEGIES, *FREQAI_STRATEGIES])


@pytest.mark.parametrize("name", STRATEGIES)
def test_strategy_contract(name):
    s = load_strategy(name)
    assert s.INTERFACE_VERSION == 3
    if name in FUTURES_STRATEGIES:
        assert s.can_short is True, "futures research strategies are the ones that short"
        lev = s.leverage("BTC/USDT:USDT", None, 100.0, 3.0, 20.0, None, "short")
        assert lev == 1.0, "futures research runs at 1x (CLAUDE.md rule 1)"
    else:
        assert s.can_short is False, "spot research is long-only"
    assert s.timeframe in ALLOWED_TIMEFRAMES, "timeframe must be one downloaded in splits.json"
    assert -0.25 <= s.stoploss < 0, "stoploss must be set and bounded"
    assert s.version() and s.version().count(".") == 2, "version() must return semver"
    assert name.rstrip("0123456789").endswith("V"), "class name must carry its major version"


@pytest.mark.parametrize("name", STRATEGIES)
def test_strategy_generates_entries_and_exits(name, candles_by_tf):
    strategy = load_strategy(name)
    df = _analyze(strategy, candles_by_tf[strategy.timeframe])
    assert df["enter_long"].sum() > 0
    # use_exit_signal False: exits come only from ROI / stoploss. NO_EXIT_SIGNAL:
    # use_exit_signal is True only so Freqtrade calls custom_exit (time stop).
    if strategy.use_exit_signal and name not in NO_EXIT_SIGNAL:
        assert df["exit_long"].sum() > 0
    if strategy.can_short:
        assert df["enter_short"].sum() > 0
        assert df["exit_short"].sum() > 0


@pytest.mark.parametrize("name", STRATEGIES)
def test_no_lookahead_by_truncation(name, candles_by_tf):
    """Candle i must look identical whether or not candles after i exist.

    Checked at every signal candle (where a leak would matter) plus a few
    plain candles, across every indicator and signal column.
    """
    strategy = load_strategy(name)
    candles = candles_by_tf[strategy.timeframe]
    full = _analyze(strategy, candles)
    signal_rows = full.index[full[SIGNAL_COLS].eq(1).any(axis=1)]
    rows = sorted(set(signal_rows[signal_rows >= strategy.startup_candle_count][:40]) | {600, 900, 1200})
    numeric = list(full.select_dtypes(include="number").columns)
    for i in rows:
        part = _analyze(strategy, candles.iloc[: i + 1].copy())
        expected = full.loc[i, numeric].astype(float).to_numpy()
        actual = part.iloc[-1][numeric].astype(float).to_numpy()
        bad = [c for c, e, a in zip(numeric, expected, actual) if not np.isclose(e, a, equal_nan=True)]
        assert not bad, f"lookahead at candle {i}: columns {bad} change when future candles are removed"


# Freqtrade 2026.9 only calls custom_exit when use_exit_signal is True
# (IStrategy.should_exit). These recorded versions set it False, so their time
# stops never fired in the runs listed in FAILED_STRATEGIES.md; they stay as-is
# because they have research records. New strategies must not repeat it.
CUSTOM_EXIT_IGNORED = {"QuickRevertV1", "WickReboundV1"}


@pytest.mark.parametrize("name", STRATEGIES + sorted(FREQAI_STRATEGIES))
def test_custom_exit_is_reachable(name):
    from freqtrade.strategy import IStrategy

    s = load_strategy(name)
    if type(s).custom_exit is IStrategy.custom_exit or name in CUSTOM_EXIT_IGNORED:
        return
    assert s.use_exit_signal, f"{name} overrides custom_exit but use_exit_signal is False"


def test_freqtrade_gates_custom_exit_on_use_exit_signal():
    import inspect

    from freqtrade.strategy import IStrategy

    src = inspect.getsource(IStrategy.should_exit)
    assert src.index("if self.use_exit_signal") < src.index("self.custom_exit")
