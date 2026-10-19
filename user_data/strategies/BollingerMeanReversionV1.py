"""Bollinger Band mean-reversion baseline (long-only, spot).

Hypothesis: on BTC/ETH 1h, closes below the lower band with oversold RSI
revert toward the middle band often enough to beat fees.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import DecimalParameter, IntParameter, IStrategy
from pandas import DataFrame


class BollingerMeanReversionV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.06
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 100

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    bb_window = IntParameter(15, 40, default=20, space="buy", optimize=False)
    bb_std = DecimalParameter(1.5, 3.0, default=2.0, decimals=1, space="buy", optimize=True)
    rsi_entry = IntParameter(15, 40, default=30, space="buy", optimize=True)
    rsi_exit = IntParameter(50, 80, default=60, space="sell", optimize=True)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        window = self.bb_window.value
        dataframe["bb_mid"] = dataframe["close"].rolling(window).mean()
        dataframe["bb_sd"] = dataframe["close"].rolling(window).std(ddof=0)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        lower = dataframe["bb_mid"] - self.bb_std.value * dataframe["bb_sd"]
        dataframe.loc[
            (dataframe["close"] < lower)
            & (dataframe["rsi"] < self.rsi_entry.value)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            ((dataframe["close"] > dataframe["bb_mid"]) | (dataframe["rsi"] > self.rsi_exit.value))
            & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
