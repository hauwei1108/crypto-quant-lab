"""Buy the whole 24-pair spot pool after a market breadth thrust (4h, long-only).

Hypothesis (H28): when the share of pairs trading above their own 20-day SMA
jumps from at most 25% to at least 75% within 10 days, a broad, fast
participation shift has happened (the "breadth thrust" idea from equity
technical analysis, e.g. Zweig 1986). If that marks the start of a market-wide
up-leg in crypto too, holding every pair for up to 20 days afterwards should
earn more than its costs, so the daily-mean block-bootstrap CI lower bound is
above 0 after 0.2%/side stress fees.

How it differs from earlier runs: the trigger is a cross-pair participation
measure, not one coin's trend (H4-H15) or BTC's regime (H11, H12); it fires a
few times a year and then holds the pool, so turnover is low.

Rules (fixed before any run; no hyperopt):
- breadth = share of pairs with close > own 120-candle (20-day) SMA, over the
  pairs that have one (at least 10, or every pair when fewer are listed);
- entry when breadth >= 0.75 and its 60-candle (10-day) minimum <= 0.25;
- exit signal when breadth < 0.5; 20-day time stop (custom_exit);
  stoploss -20%; one equal slot of 24 per pair.
Peers are read from the DataProvider and merged on the candle date. Without a
DataProvider (unit tests only) breadth is the pair's own 0/1 state.

Designed after 28 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class BreadthThrustV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 180

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    sma_period = 120  # 20 days of 4h candles
    thrust_window = 60  # 10 days
    low, high, exit_level = 0.25, 0.75, 0.5
    min_pairs = 10
    max_hold = timedelta(days=20)

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(pair, self.timeframe) for pair in self.dp.current_whitelist()]

    def _above(self, df: DataFrame) -> DataFrame:
        sma = df["close"].rolling(self.sma_period).mean()
        above = (df["close"] > sma).astype(float).where(sma.notna())
        return DataFrame({"date": df["date"], "above": above})

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        columns = [self._above(dataframe)["above"].to_numpy()]
        if getattr(self, "dp", None) is not None:
            for peer in self.dp.current_whitelist():
                if peer == metadata["pair"]:
                    continue
                df = self.dp.get_pair_dataframe(pair=peer, timeframe=self.timeframe)
                if df is None or df.empty:
                    continue
                merged = dataframe[["date"]].merge(self._above(df), on="date", how="left")
                columns.append(merged["above"].to_numpy())
        stack = np.vstack(columns)
        count = np.sum(~np.isnan(stack), axis=0)
        with np.errstate(invalid="ignore"):
            share = np.nansum(stack, axis=0) / np.where(count > 0, count, np.nan)
        need = min(self.min_pairs, len(columns))
        dataframe["breadth"] = np.where(count >= need, share, np.nan)
        dataframe["breadth_low"] = dataframe["breadth"].rolling(self.thrust_window).min()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["breadth"] >= self.high)
            & (dataframe["breadth_low"] <= self.low)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe["breadth"] < self.exit_level) & (dataframe["volume"] > 0), "exit_long"] = 1
        return dataframe

    def custom_exit(
        self, pair: str, trade, current_time, current_rate: float, current_profit: float, **kwargs
    ):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_20d"
        return None
