"""Small fixed take-profit after a sharp dip in an uptrend, 24 spot pairs (4h, long-only).

Hypothesis (H31): a "many small wins, the occasional bigger loss" payoff.
When a pair in an uptrend (close above its 200-candle, ~33-day SMA) closes
very oversold on a 2-period RSI (< 10), it bounces +3% before it falls -6%
often enough (break-even win rate about 69% after 0.1%/side fees) that the net
expectancy per trade is positive, and the OOS daily-mean block-bootstrap CI
lower bound is above 0 after 0.2%/side stress fees.

How it differs from earlier runs: H2 (1h Bollinger + RSI, 6 pairs) and H5
(4h RSI(14) < 35 pullback in an uptrend, 6 pairs) exited on an indicator and
let winners and losers run to similar sizes; here the payoff is fixed in
advance (take +3%, cut at -6%, give up after 5 days) to target a high win
rate, on the 24-pair pool. Same dip-buying family, different payoff.

Rules (fixed before any run; no hyperopt):
- entry: RSI(2) < 10 and close > SMA(200) on 4h;
- exit: +3% take-profit (minimal_roi), -6% stoploss, or 5 days in the trade
  (custom_exit); no exit signal; one trade per pair, 24 equal slots.

Idea credit: short-period RSI dip-buying with a trend filter (L. Connors,
"Short Term Trading Strategies That Work", 2008). Implemented from scratch.

Designed after 32 uses of the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

import talib.abstract as ta
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class QuickRevertV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = False

    minimal_roi = {"0": 0.03}
    stoploss = -0.06
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = False
    exit_profit_only = False
    startup_candle_count = 200

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    rsi_period = 2
    rsi_entry = 10
    trend_period = 200  # ~33 days of 4h candles
    max_hold = timedelta(days=5)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=self.rsi_period)
        dataframe["sma_trend"] = ta.SMA(dataframe, timeperiod=self.trend_period)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["rsi"] < self.rsi_entry)
            & (dataframe["close"] > dataframe["sma_trend"])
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
            return "time_5d"
        return None
