"""Hold the 24-pair spot pool over the turn of each month (4h, long-only).

Hypothesis (H25): new money arrives around the turn of the month (salaries,
monthly savings plans and fund subscriptions, month-end rebalancing), which
in equities concentrates returns in the last trading day and the first
three of the next month (Ariel 1987; Lakonishok & Smidt 1988). If the same
flows reach crypto, holding every pair from the start of the last calendar
day of a month to the end of the third day of the next earns that drift
while staying out of the market the other ~26 days, so the daily-mean
block-bootstrap CI lower bound should be above 0 after 0.2%/side stress fees.

How it differs from earlier runs: a calendar rule only; no price signal.

Rules (fixed before any run; no hyperopt):
- entry signal on the 4h candle that opens at 20:00 UTC on the day before the
  last day of the month (filled at 00:00 UTC of the last day);
- exit signal on the 4h candle that opens at 20:00 UTC on day 3 (filled at
  00:00 UTC of day 4); stoploss -15%.

Designed after 26 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import pandas as pd
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class TurnOfMonthV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.15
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

    signal_hour = 20  # open hour of the last 4h candle of a UTC day
    exit_day = 3  # last day of the new month that is held

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        date = dataframe["date"]
        last_candle = date.dt.hour == self.signal_hour
        # Day before the last day of the month: the next calendar day is the last one.
        tomorrow = date + pd.Timedelta(days=1)
        dataframe["tom_entry"] = (last_candle & tomorrow.dt.is_month_end).astype(int)
        dataframe["tom_exit"] = (last_candle & (date.dt.day == self.exit_day)).astype(int)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe["tom_entry"] == 1) & (dataframe["volume"] > 0), "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe["tom_exit"] == 1) & (dataframe["volume"] > 0), "exit_long"] = 1
        return dataframe
