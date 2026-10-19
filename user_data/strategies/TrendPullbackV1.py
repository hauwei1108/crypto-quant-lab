"""Buy-the-dip inside an uptrend on 4h (long-only, spot).

Hypothesis: on BTC/ETH 4h, when price is above its ~50-day SMA and the
~25-day SMA is above the ~50-day SMA, an RSI(14) pullback below 35 rebounds
to RSI 65 often enough to beat 0.2%/side costs, while the trend filter avoids
catching falling knives in bear markets.

Idea credit: RSI/Bollinger dip-buying strategies such as BbandRsi in
freqtrade/freqtrade-strategies (GPL-3.0) plus a trend filter. Implemented
from scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class TrendPullbackV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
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

    rsi_entry = IntParameter(20, 45, default=35, space="buy", optimize=True)
    rsi_exit = IntParameter(55, 80, default=65, space="sell", optimize=True)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Longest window is 300 x 4h = 50 days: data starts 2019-11-01, so only
        # ~366 4h candles exist before the IS start (2020-01-01).
        dataframe["sma_fast"] = ta.SMA(dataframe, timeperiod=150)  # 25 days
        dataframe["sma_slow"] = ta.SMA(dataframe, timeperiod=300)  # 50 days
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe["sma_slow"])
            & (dataframe["sma_fast"] > dataframe["sma_slow"])
            & (dataframe["rsi"] < self.rsi_entry.value)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["rsi"] > self.rsi_exit.value) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
