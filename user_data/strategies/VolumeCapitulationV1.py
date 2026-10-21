"""Rebound after a capitulation hour on 1h (long-only, spot).

Hypothesis (H18): on the 24-pair spot pool, an hour whose return is at least
3 standard deviations below the pair's own 30-day hourly volatility, on at
least 3x its 30-day median hourly volume, marks forced selling (liquidation
cascades, panic market orders). Buying the close of that hour and selling once
price is back at its 24-hour mean (or after 48 hours) is paid for providing
liquidity, not for the market's direction. Holding periods are hours, so P&L
lands on many separate days, and the daily-mean block-bootstrap CI lower
bound should be above 0 after 0.2%/side stress fees.

How it differs from earlier runs: every trend strategy (H1, H3-H15) earns
price continuation over weeks and its OOS profit sat in a few 2024 rallies
(20261020-074142_TsMomentumV3). BollingerMeanReversionV1 (H2,
20261019-140255_BollingerMeanReversionV1) bought every lower-band touch with
no volume condition and lost in IS and OOS; this version only buys the rare
high-volume shock and exits on time.

Rules (all fixed before any run; no hyperopt):
- shock: 1h return <= -3 x std of the previous 720 hourly returns (current
  candle excluded) and volume >= 3 x median volume of the previous 720 candles;
- exit signal: close >= mean of the last 24 closes;
- time stop 48 hours (custom_exit), stoploss -10%.

Designed after 20 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Idea credit: short-term reversal after liquidity shocks (Nagel 2012, "Evaporating
liquidity"; Caporale & Plastun 2019 on crypto overreactions). Implemented from
scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

from freqtrade.strategy import IStrategy
from pandas import DataFrame


class VolumeCapitulationV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 720  # 30 days; 1h data starts 61 days before the IS start

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    lookback = 720  # 1h candles = 30 days
    shock_sigma = 3.0
    volume_mult = 3.0
    mean_window = 24  # exit once close is back at the 24-hour mean
    max_hold = timedelta(hours=48)

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ret = dataframe["close"].pct_change()
        dataframe["ret"] = ret
        dataframe["ret_std"] = ret.rolling(self.lookback).std().shift(1)
        dataframe["vol_median"] = dataframe["volume"].rolling(self.lookback).median().shift(1)
        dataframe["close_mean"] = dataframe["close"].rolling(self.mean_window).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["ret"] <= -self.shock_sigma * dataframe["ret_std"])
            & (dataframe["volume"] >= self.volume_mult * dataframe["vol_median"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] >= dataframe["close_mean"]) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe

    def custom_exit(
        self, pair: str, trade, current_time, current_rate: float, current_profit: float, **kwargs
    ):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_48h"
        return None
