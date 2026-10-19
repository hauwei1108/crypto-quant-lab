"""Time-series momentum on 4h with an entry/exit hysteresis band (long-only, spot).

Hypothesis: TsMomentumV1 loses many small trades when the 30-day return
hovers around 0 (V1: 139 IS trades, 37% win). Entering only above +3% and
exiting only below -3% removes most of that whipsaw, so the mean trade's
bootstrap CI lower bound is above 0 after 0.2%/side costs.

Designed after seeing V1's OOS run (20261019-123036_TsMomentumV1), so its OOS
result is not a clean test: a PASS needs holdout confirmation before paper.

Idea credit: time-series momentum / "price above long moving average"
trend-following as described in public literature (e.g. Moskowitz, Ooi &
Pedersen 2012). Implemented from scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from freqtrade.strategy import DecimalParameter, IntParameter, IStrategy
from pandas import DataFrame


class TsMomentumV2(IStrategy):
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
    # Hysteresis band around 0 (fractions of the 30-day return).
    entry_band = DecimalParameter(0.0, 0.10, default=0.03, decimals=2, space="buy", optimize=True)
    exit_band = DecimalParameter(0.0, 0.10, default=0.03, decimals=2, space="sell", optimize=True)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for window in self.mom_window.range:
            dataframe[f"mom_{window}"] = dataframe["close"] / dataframe["close"].shift(window) - 1
        dataframe["sma_regime"] = ta.SMA(dataframe, timeperiod=self.regime_period.value)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe[f"mom_{self.mom_window.value}"] > self.entry_band.value)
            & (dataframe["close"] > dataframe["sma_regime"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Exit only when momentum falls clearly below 0 (hysteresis vs V1).
        dataframe.loc[
            (dataframe[f"mom_{self.mom_window.value}"] < -self.exit_band.value) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
