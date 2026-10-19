"""Time-series momentum on 4h (long-only, spot).

Hypothesis: on BTC/ETH 4h, holding only while the trailing 30-day return is
positive and price is above its ~50-day SMA (cash otherwise) keeps most of
the bull-market upside with very few trades, so after 0.2%/side costs OOS PF
is at least 1.1 with a smaller drawdown than buy-and-hold.

Idea credit: time-series momentum / "price above long moving average"
trend-following as described in public literature (e.g. Moskowitz, Ooi &
Pedersen 2012). Implemented from scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class TsMomentumV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20  # wide catastrophe stop; regular exits come from the signal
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

    # Lookback in 4h candles: 180 = 30 days.
    mom_window = IntParameter(60, 240, default=180, space="buy", optimize=True)
    regime_period = IntParameter(300, 300, default=300, space="buy", optimize=False)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for window in self.mom_window.range:
            dataframe[f"mom_{window}"] = dataframe["close"] / dataframe["close"].shift(window) - 1
        dataframe["sma_regime"] = ta.SMA(dataframe, timeperiod=self.regime_period.value)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe[f"mom_{self.mom_window.value}"] > 0)
            & (dataframe["close"] > dataframe["sma_regime"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Exit only when momentum itself turns negative (not on every dip below
        # the SMA) to avoid churning around the regime line.
        dataframe.loc[
            (dataframe[f"mom_{self.mom_window.value}"] < 0) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
