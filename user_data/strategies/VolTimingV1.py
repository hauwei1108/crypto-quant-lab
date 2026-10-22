"""Hold the 24-pair spot pool only while market volatility is below normal (4h, long-only).

Hypothesis (H29): in equities, scaling market exposure down when recent
volatility is high raises risk-adjusted returns, because volatility moves a
lot more than expected return does (Moreira & Muir 2017). In crypto, high-vol
stretches are where the large drawdowns sit. Holding every pair only while the
equal-weight market's 7-day volatility is below its own 30-day median, and
being flat otherwise, should keep most of the drift while cutting drawdowns,
so the daily-mean block-bootstrap CI lower bound is above 0 after 0.2%/side
stress fees.

How it differs from earlier runs: earlier runs scaled trend positions by
volatility (H10-H12) or ranked coins by volatility (H19); here the market's
own volatility switches the whole pool on or off, with no price-direction
signal.

Rules (fixed before any run; no hyperopt):
- market return = mean 4h log return over the pairs that have one (at least
  10, or every pair when fewer are listed);
- vol = 42-candle (7-day) std of the market return; ref = 180-candle (30-day)
  rolling median of vol;
- checked once a day on the 20:00 UTC candle: entry when vol < ref, exit
  signal when vol > ref; stoploss -20%; one equal slot of 24 per pair.
Peers are read from the DataProvider and merged on the candle date. Without a
DataProvider (unit tests only) the market is the pair itself.

Designed after 28 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class VolTimingV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 222

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    vol_window = 42  # 7 days of 4h candles
    ref_window = 180  # 30 days
    check_hour = 20  # last 4h candle of the UTC day
    min_pairs = 10

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(pair, self.timeframe) for pair in self.dp.current_whitelist()]

    @staticmethod
    def _log_ret(df: DataFrame) -> DataFrame:
        return DataFrame({"date": df["date"], "ret": np.log(df["close"] / df["close"].shift(1))})

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        columns = [self._log_ret(dataframe)["ret"].to_numpy()]
        if getattr(self, "dp", None) is not None:
            for peer in self.dp.current_whitelist():
                if peer == metadata["pair"]:
                    continue
                df = self.dp.get_pair_dataframe(pair=peer, timeframe=self.timeframe)
                if df is None or df.empty:
                    continue
                merged = dataframe[["date"]].merge(self._log_ret(df), on="date", how="left")
                columns.append(merged["ret"].to_numpy())
        stack = np.vstack(columns)
        count = np.sum(~np.isnan(stack), axis=0)
        with np.errstate(invalid="ignore"):
            mean = np.nansum(stack, axis=0) / np.where(count > 0, count, np.nan)
        need = min(self.min_pairs, len(columns))
        dataframe["mkt_ret"] = np.where(count >= need, mean, np.nan)
        dataframe["mkt_vol"] = dataframe["mkt_ret"].rolling(self.vol_window).std()
        dataframe["vol_ref"] = dataframe["mkt_vol"].rolling(self.ref_window).median()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["date"].dt.hour == self.check_hour)
            & (dataframe["mkt_vol"] < dataframe["vol_ref"])
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["date"].dt.hour == self.check_hour)
            & (dataframe["mkt_vol"] > dataframe["vol_ref"])
            & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
