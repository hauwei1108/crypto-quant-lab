"""H14 (TsMomentumV3 on 24 pairs) with a walk-forward model filter on entries (4h, spot, FreqAI).

Hypothesis (H35): a small gradient-boosted model, retrained every 30 days on
the previous 180 days (FreqAI walk-forward, one model per pair), that predicts
the next 9-day return (H14's average holding time) from price / volatility /
volume features of the pair, BTC and ETH, separates H14 entries that win from
those that lose. Taking an H14 entry only when the prediction exceeds the 0.4%
stress round trip lifts the OOS daily-mean block-bootstrap CI lower bound above
0 after 0.2%/side stress fees.

Why this is not H27: H27 (FreqaiReturnV1) let the model generate every trade
and failed in-sample and out-of-sample. Here the trades still come from H14's
rule; the model can only veto entries (it never adds one and never exits).
This is the single further FreqAI attempt allowed by the H27 registration.

Rules (fixed before any run; no hyperopt, run once):
- entry: H14 entry (30-day return > +3% and close > 300-candle SMA) and
  do_predict == 1 and predicted 54-candle return > 0.4%;
- exit: H14 exit (30-day return < -3%), stoploss -20%, volatility-scaled stake
  exactly as TsMomentumV3 with default parameters;
- model: freqai LightGBMRegressor, settings in
  user_data/config.research.freqai.TsMomentumMlV1.json.
Label leak guard: the last 54 training rows have labels from the next window;
data_split_parameters (shuffle false, test_size 0.15 = last 162 rows) keeps
them out of the fitted model (tests/test_freqai.py checks it).
The first 180 days of data only train the first model, so the in-sample
backtest effectively starts mid-2020 (the OOS window is unaffected).

Needs the official freqtradeorg/freqtrade:2026.9_freqai image on the research
box (CLAUDE.md rule 3).

Designed after 33 uses of the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic, features, target or model
settings -> new class/file (V2, ...).
"""

import math

import numpy as np
import talib.abstract as ta
from freqtrade.strategy import IStrategy
from pandas import DataFrame

LABEL = "&-s_ret54"
CANDLES_PER_YEAR = 6 * 365


class TsMomentumMlV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20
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

    # H14 = TsMomentumV3 defaults
    mom_window = 180
    regime_period = 300
    entry_band = 0.03
    exit_band = 0.03
    vol_window = 84
    target_vol = 0.50

    horizon = 54  # candles = 9 days; must equal feature_parameters.label_period_candles
    entry_threshold = 0.004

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
        dataframe = self.freqai.start(dataframe, metadata, self)
        dataframe["mom"] = dataframe["close"] / dataframe["close"].shift(self.mom_window) - 1
        dataframe["sma_regime"] = ta.SMA(dataframe, timeperiod=self.regime_period)
        log_ret = np.log(dataframe["close"] / dataframe["close"].shift(1))
        dataframe["realized_vol"] = log_ret.rolling(self.vol_window).std() * math.sqrt(CANDLES_PER_YEAR)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["mom"] > self.entry_band)
            & (dataframe["close"] > dataframe["sma_regime"])
            & (dataframe["do_predict"] == 1)
            & (dataframe[LABEL] > self.entry_threshold)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe["mom"] < -self.exit_band) & (dataframe["volume"] > 0), "exit_long"] = 1
        return dataframe

    def vol_scale(self, realized_vol: float) -> float:
        if realized_vol is None or not math.isfinite(realized_vol) or realized_vol <= 0:
            return 1.0
        return min(1.0, self.target_vol / realized_vol)

    def custom_stake_amount(
        self,
        pair: str,
        current_time,
        current_rate: float,
        proposed_stake: float,
        min_stake,
        max_stake: float,
        leverage: float,
        entry_tag,
        side: str,
        **kwargs,
    ) -> float:
        slot = proposed_stake
        wallets = getattr(self, "wallets", None)
        max_open = self.config.get("max_open_trades")
        if wallets is not None and isinstance(max_open, int) and max_open > 0:
            slot = wallets.get_total_stake_amount() / max_open
        dp = getattr(self, "dp", None)
        realized_vol = None
        if dp is not None:
            df, _ = dp.get_analyzed_dataframe(pair=pair, timeframe=self.timeframe)
            if df is not None and not df.empty and "realized_vol" in df:
                realized_vol = float(df["realized_vol"].iat[-1])
        return min(slot * self.vol_scale(realized_vol), max_stake)
