"""EMA trend-following baseline (long-only, spot).

Hypothesis: on BTC/ETH 1h, a fast/slow EMA crossover filtered by a long
trend EMA captures persistent trends after fees.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class EmaTrendV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    # Exit via signal / stoploss only; ROI effectively disabled.
    minimal_roi = {"0": 100}
    stoploss = -0.08
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 200

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    fast_period = IntParameter(5, 30, default=12, space="buy", optimize=True)
    slow_period = IntParameter(31, 100, default=48, space="buy", optimize=True)
    trend_period = IntParameter(100, 200, default=200, space="buy", optimize=False)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        periods = set(self.fast_period.range) | set(self.slow_period.range)
        periods |= set(self.trend_period.range)
        for period in periods:
            dataframe[f"ema_{period}"] = ta.EMA(dataframe, timeperiod=period)
        return dataframe

    def _fast_above_slow(self, dataframe: DataFrame):
        return dataframe[f"ema_{self.fast_period.value}"] > dataframe[f"ema_{self.slow_period.value}"]

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        above = self._fast_above_slow(dataframe)
        cross_up = above & ~above.shift(1, fill_value=True)
        dataframe.loc[
            cross_up
            & (dataframe["close"] > dataframe[f"ema_{self.trend_period.value}"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        above = self._fast_above_slow(dataframe)
        cross_down = ~above & above.shift(1, fill_value=False)
        dataframe.loc[cross_down & (dataframe["volume"] > 0), "exit_long"] = 1
        return dataframe
