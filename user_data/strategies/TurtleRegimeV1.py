"""Turtle-style Donchian breakout on 4h with a long-trend regime filter (long-only, spot).

Hypothesis: on BTC/ETH 4h, a close above the prior 20-day high while price is
above its ~50-day EMA starts trends large enough that, with few trades
(exit on a 10-day low), the edge survives 0.2%/side costs.

Idea credit: classic Turtle / Donchian channel rules (public domain trading
idea). Implemented from scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class TurtleRegimeV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = False

    # Exit via signal / stoploss only; ROI effectively disabled.
    minimal_roi = {"0": 100}
    stoploss = -0.15
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 300

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    # Windows in 4h candles: 120 = 20 days, 60 = 10 days, 300 = 50 days.
    entry_window = IntParameter(60, 180, default=120, space="buy", optimize=True)
    exit_window = IntParameter(30, 90, default=60, space="sell", optimize=True)
    regime_period = IntParameter(300, 300, default=300, space="buy", optimize=False)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # shift(1): channels are built from *previous* candles only (no lookahead).
        for window in self.entry_window.range:
            dataframe[f"dc_high_{window}"] = dataframe["high"].rolling(window).max().shift(1)
        for window in self.exit_window.range:
            dataframe[f"dc_low_{window}"] = dataframe["low"].rolling(window).min().shift(1)
        dataframe["ema_regime"] = ta.EMA(dataframe, timeperiod=self.regime_period.value)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe[f"dc_high_{self.entry_window.value}"])
            & (dataframe["close"] > dataframe["ema_regime"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] < dataframe[f"dc_low_{self.exit_window.value}"]) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
