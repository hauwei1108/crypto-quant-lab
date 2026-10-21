"""Walk-forward LightGBM forecast of the next 24h return (long-only, spot, FreqAI).

Hypothesis (H27): a small gradient-boosted model, retrained every 30 days on
the previous 90 days of each pair (FreqAI walk-forward), that predicts the
next 24-hour return from simple price / volatility / volume features of the
pair, BTC and ETH on 1h and 4h, picks entries whose realised 24h return beats
0.2%/side stress fees often enough that the daily-mean block-bootstrap CI
lower bound is above 0 on the 24-pair spot pool.

Why this is different from H1-H26: no hand-written entry rule. The same
features earlier runs used one at a time (momentum, reversal, volatility,
volume, BTC lead) are combined by a model that only ever sees the past, so the
in-sample backtest is itself out-of-sample prediction (every model is trained
on data before the window it trades).

Rules (fixed before any run; no hyperopt, run once):
- model: freqai LightGBMRegressor, params in user_data/config.research.freqai.json;
- target: close 24 candles ahead / close - 1;
- entry: do_predict == 1 and predicted 24h return > 0.6% (1.5x the 0.4%
  stress round trip);
- exit signal: predicted 24h return < 0; time stop 24 hours (custom_exit);
  stoploss -10%.
Label leak guard: labels of the last 24 training rows look into the next
window; data_split_parameters (shuffle false, test_size 0.1 = last ~9 days)
keeps those rows out of the fitted model (tests/test_freqai.py checks it).

Needs the official freqtradeorg/freqtrade:2026.9_freqai image on the research
box (CLAUDE.md rule 3); research.py switches the image and config.

Designed after 28 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic, features, target or model
settings -> new class/file (V2, ...).
"""

from datetime import timedelta

import numpy as np
import talib.abstract as ta
from freqtrade.strategy import IStrategy
from pandas import DataFrame

LABEL = "&-s_ret24"


class FreqaiReturnV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    # Longest feature window: 72 candles on 4h = 288 1h candles.
    startup_candle_count = 300

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    horizon = 24  # candles; must equal feature_parameters.label_period_candles
    entry_threshold = 0.006
    max_hold = timedelta(hours=24)

    def version(self) -> str:
        return "1.0.0"

    # ------------------------------------------------------------- FreqAI features

    def feature_engineering_expand_all(self, dataframe: DataFrame, period: int, metadata: dict, **kwargs):
        close = dataframe["close"]
        log_ret = np.log(close).diff()
        dataframe["%-ret-period"] = close.pct_change(period)
        dataframe["%-vol-period"] = log_ret.rolling(period).std()
        dataframe["%-rsi-period"] = ta.RSI(dataframe, timeperiod=period)
        dataframe["%-dist_sma-period"] = close / close.rolling(period).mean() - 1
        dataframe["%-relvol-period"] = dataframe["volume"] / dataframe["volume"].rolling(period).mean()
        return dataframe

    def feature_engineering_expand_basic(self, dataframe: DataFrame, metadata: dict, **kwargs):
        dataframe["%-ret1"] = dataframe["close"].pct_change()
        return dataframe

    def set_freqai_targets(self, dataframe: DataFrame, metadata: dict, **kwargs):
        dataframe[LABEL] = dataframe["close"].shift(-self.horizon) / dataframe["close"] - 1
        return dataframe

    # ------------------------------------------------------------- signals

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return self.freqai.start(dataframe, metadata, self)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["do_predict"] == 1)
            & (dataframe[LABEL] > self.entry_threshold)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe[LABEL] < 0, "exit_long"] = 1
        return dataframe

    def custom_exit(self, pair, trade, current_time, current_rate, current_profit, **kwargs):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_stop"
        return None
