"""Donchian channel breakout baseline (long-only, spot).

Hypothesis: on BTC/ETH 1h, a close above the prior N-candle high with
above-average volume starts a move large enough to beat fees.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class DonchianBreakoutV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 150

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    entry_window = IntParameter(20, 120, default=55, space="buy", optimize=True)
    exit_window = IntParameter(10, 60, default=20, space="sell", optimize=True)
    volume_window = IntParameter(10, 50, default=20, space="buy", optimize=False)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # shift(1): channel is built from *previous* candles only (no lookahead).
        for window in self.entry_window.range:
            dataframe[f"dc_high_{window}"] = dataframe["high"].rolling(window).max().shift(1)
        for window in self.exit_window.range:
            dataframe[f"dc_low_{window}"] = dataframe["low"].rolling(window).min().shift(1)
        dataframe["vol_ma"] = dataframe["volume"].rolling(self.volume_window.value).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe[f"dc_high_{self.entry_window.value}"])
            & (dataframe["volume"] > dataframe["vol_ma"])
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
