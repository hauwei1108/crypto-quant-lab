"""Alts that lag a sharp BTC hour catch up on 1h (long-only, spot).

Hypothesis (H21): on the 24-pair spot pool, when BTC/USDT rises at least 1.5%
in one hour and an alt rises less than half as much in that same hour, the
alt catches up over the next hours (slow information diffusion from the most
liquid coin, e.g. Brauneis & Mestel 2018; Sifat, Mohamad & Shariff 2019 on
BTC leading alts). Buying the lagging alt at that close and selling once it
has matched BTC's 6-hour move (or after 6 hours) earns that catch-up, on many
short, separate events, so the daily-mean block-bootstrap CI lower bound
should be above 0 after 0.2%/side stress fees.

How it differs from earlier runs: no trend, momentum, mean-reversion or
funding signal; holding time is hours. BTC/USDT itself never trades.

Rules (fixed before any run; no hyperopt):
- entry: BTC 1h return >= +1.5% and the alt's 1h return on the same candle
  < 0.5 x BTC's;
- exit signal: alt's 6-candle return >= BTC's 6-candle return;
- time stop 6 hours (custom_exit), stoploss -5%.
BTC is read from the DataProvider and merged on the candle date. Without a
DataProvider (unit tests only) the pair's own previous candle stands in.

Designed after 22 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame

LEADER = "BTC/USDT"


class BtcLeadLagV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.05
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 24

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    btc_jump = 0.015
    lag_ratio = 0.5
    catchup_window = 6  # candles
    max_hold = timedelta(hours=6)

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(LEADER, self.timeframe)]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        close = dataframe["close"]
        dataframe["ret"] = close.pct_change()
        dataframe["ret_6"] = close / close.shift(self.catchup_window) - 1
        dataframe["tradable"] = 1
        if getattr(self, "dp", None) is None:
            # Unit tests only: the pair's own previous candle plays BTC.
            dataframe["btc_ret"] = dataframe["ret"].shift(1)
            dataframe["btc_ret_6"] = dataframe["ret_6"].shift(1)
        else:
            if metadata["pair"] == LEADER:
                dataframe["tradable"] = 0
            btc = self.dp.get_pair_dataframe(pair=LEADER, timeframe=self.timeframe)
            if btc is None or btc.empty:
                dataframe["btc_ret"] = np.nan
                dataframe["btc_ret_6"] = np.nan
            else:
                b = btc[["date"]].copy()
                b["btc_ret"] = btc["close"].pct_change()
                b["btc_ret_6"] = btc["close"] / btc["close"].shift(self.catchup_window) - 1
                aligned = dataframe[["date"]].merge(b, on="date", how="left")
                dataframe["btc_ret"] = aligned["btc_ret"].to_numpy()
                dataframe["btc_ret_6"] = aligned["btc_ret_6"].to_numpy()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["tradable"] == 1)
            & (dataframe["btc_ret"] >= self.btc_jump)
            & (dataframe["ret"] < self.lag_ratio * dataframe["btc_ret"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["ret_6"] >= dataframe["btc_ret_6"]) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe

    def custom_exit(
        self, pair: str, trade, current_time, current_rate: float, current_profit: float, **kwargs
    ):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_6h"
        return None
