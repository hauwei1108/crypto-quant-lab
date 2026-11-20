"""Buy a 1h candle that plunged and already recovered (long lower wick), 24 spot pairs.

Hypothesis (H34): a 1h candle whose low is at least 3% below its open but which
closes with the lower wick taking at least 60% of its range marks forced
selling that was absorbed inside the hour (a "wick" / stop-hunt). Buying the
next candle's open and holding 12 hours earns enough of the continued rebound
that the OOS daily-mean block-bootstrap CI lower bound is above 0 after
0.2%/side stress fees.

How it differs from earlier runs: H18 (VolumeCapitulationV1) bought a 1h
*close* far below its 30-day volatility with high volume, i.e. before any
recovery, and was stopped out by follow-through selling; H23 (IdioJumpFadeV1)
faded single-coin jumps only when BTC was flat, on futures. Here the entry
needs the recovery to have happened inside the same candle (candle shape), on
spot, with no volatility or volume filter.

Rules (fixed before any run; no hyperopt, run once):
- signal candle: low / open - 1 <= -3% and min(open, close) - low >= 60% of
  (high - low);
- entry: next candle open (freqtrade default); one trade per pair, 24 slots;
- exit: 12 hours in the trade (custom_exit); no exit signal, no take-profit;
- stoploss -20% (catastrophe only; the idea source reports that tight stops
  destroy this edge).

Idea credit: public Threads post (allencheng7575, 2026) describing a 1h
"wick rebound" test on 12 coins; implemented from scratch from that verbal
description, no code copied.

Designed after 33 uses (V2 run is the 37th) of the same OOS window; a PASS needs holdout
confirmation before paper.

V2 (2026-11-05): identical rules; only fixes V1's implementation bug.
V1 set use_exit_signal = False, and Freqtrade 2026.9 only calls custom_exit
when use_exit_signal is True, so V1's 12-hour exit never fired (run
20261104-123316_WickReboundV1 held trades for months). V2 sets it True;
populate_exit_trend still never emits an exit signal. The user chose to run
V2 once (2026-11-05).

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

from freqtrade.strategy import IStrategy
from pandas import DataFrame


class WickReboundV2(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True  # needed for custom_exit; no exit signal is emitted
    exit_profit_only = False
    startup_candle_count = 2

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    min_drop = 0.03
    min_wick_share = 0.6
    max_hold = timedelta(hours=12)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        body_low = dataframe[["open", "close"]].min(axis=1)
        dataframe["candle_range"] = dataframe["high"] - dataframe["low"]
        dataframe["lower_wick"] = body_low - dataframe["low"]
        dataframe["drop"] = dataframe["low"] / dataframe["open"] - 1
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["drop"] <= -self.min_drop)
            & (dataframe["candle_range"] > 0)
            & (dataframe["lower_wick"] >= self.min_wick_share * dataframe["candle_range"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["exit_long"] = 0
        return dataframe

    def custom_exit(
        self, pair: str, trade, current_time, current_rate: float, current_profit: float, **kwargs
    ):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_12h"
        return None
