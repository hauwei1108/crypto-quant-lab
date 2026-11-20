"""Hold the 24-pair spot pool through one fixed window of the UTC day (1h, long-only).

Hypothesis (H24): crypto returns are not spread evenly over the 24 hours of the
UTC day; order flow from regional trading sessions and recurring flows (e.g.
the 8-hourly perpetual funding settlements, US and Asia session opens) make
some hours earn more than others (intraday seasonality in bitcoin: Eross,
McGroarty, Urquhart & Wolfe 2019). Holding every pair only through the best
window, chosen on in-sample data alone, earns that drift while being out of
the market the rest of the day, so the daily-mean block-bootstrap CI lower
bound should be above 0 after 0.2%/side stress fees.

How it differs from earlier runs: no price signal at all (no trend,
momentum, reversal, volatility or funding); the only inputs are the clock.

Rules (fixed before any run): enter on the candle whose open hour is
`entry_hour` (filled at the next candle's open), exit on the candle whose
open hour is `entry_hour + hold_hours` (mod 24); stoploss -10%. `entry_hour`
(0-23, buy space) and `hold_hours` (1-12, sell space) are the only free
parameters and are chosen by hyperopt on in-sample data only
(SharpeHyperOptLossDaily); OOS is used once, for validation.

Designed after 26 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame


class TimeOfDayV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 0

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    entry_hour = IntParameter(0, 23, default=0, space="buy", optimize=True)
    hold_hours = IntParameter(1, 12, default=6, space="sell", optimize=True)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["hour"] = dataframe["date"].dt.hour
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["hour"] == self.entry_hour.value) & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        exit_hour = (self.entry_hour.value + self.hold_hours.value) % 24
        dataframe.loc[(dataframe["hour"] == exit_hour) & (dataframe["volume"] > 0), "exit_long"] = 1
        return dataframe
