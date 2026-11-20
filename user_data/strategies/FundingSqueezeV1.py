"""Fade crowded positioning by funding rate on 4h (USDT-M futures, 1x).

Hypothesis (H20): on the 20-pair perpetual pool, a pair whose funding over the
last 3 days sums below 0 has crowded shorts (shorts pay longs), and one whose
3-day sum is above 3x the 0.01%/8h base rate has crowded longs. Going long the
first and short the second, until funding is back near the base rate, earns
the squeeze when the crowded side unwinds, plus the funding itself. The
signal is each pair's own funding level over time, not a cross-sectional
rank, so the daily-mean block-bootstrap CI lower bound should be above 0 after
0.15%/side stress costs.

How it differs from FundingCarryLsV1 (H17, 20261020-094704_FundingCarryLsV1):
H17 ranked pairs against each other every day on 7-day funding and always
held 4 per side; this version trades only at absolute extremes of a pair's
own 3-day funding and is flat otherwise. H17's short side lost on price, which
was seen before this design: the short leg here is a known risk.

Rules (fixed before any run; no hyperopt):
- funding_3d: sum of settlements in (open - 3 days, open]; missing if the pair
  has less than 3 days of funding history or its last settlement is older
  than 1 day;
- long when funding_3d < 0; exit when funding_3d >= base (9 x 0.01%);
- short when funding_3d > 3 x base; exit when funding_3d <= base;
- evaluated on every 4h candle; one equal slot of total equity; stoploss -15%.

Designed after 22 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import numpy as np
import pandas as pd
from freqtrade.strategy import IStrategy
from pandas import DataFrame

BASE_3D = 9 * 0.0001  # 9 settlements of 0.01% in 3 days


class FundingSqueezeV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"
    can_short = True  # runs on USDT-M futures (research.py picks the futures config)

    minimal_roi = {"0": 100}
    stoploss = -0.15
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 30

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    funding_window = pd.Timedelta(days=3)
    funding_max_age = pd.Timedelta(days=1)  # older last settlement -> missing
    fallback_window = 18  # 4h candles = 3 days, unit-test stand-in only
    long_below = 0.0
    long_exit = BASE_3D
    short_above = 3 * BASE_3D
    short_exit = BASE_3D

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        tf = self.dp.get_funding_rate_timeframe()
        return [(pair, tf, "funding_rate") for pair in self.dp.current_whitelist()]

    def _funding_3d(self, dates: pd.Series, pair: str) -> np.ndarray:
        """funding_3d of `pair` as known at each candle open in `dates` (NaN if unknown)."""
        fr = self.dp.get_pair_dataframe(
            pair=pair, timeframe=self.dp.get_funding_rate_timeframe(), candle_type="funding_rate"
        )
        nan = np.full(len(dates), np.nan)
        if fr is None or fr.empty:
            return nan
        col = "funding_rate" if "funding_rate" in fr.columns else "open"
        s = fr[["date", col]].dropna().sort_values("date").drop_duplicates("date")
        if s.empty:
            return nan
        summed = s.set_index("date")[col].rolling(self.funding_window).sum()
        summed[summed.index < s["date"].iloc[0] + self.funding_window] = np.nan  # short history
        known = summed.rename("funding_3d").reset_index()
        left = pd.DataFrame({"date": pd.to_datetime(dates).astype(known["date"].dtype)})
        merged = pd.merge_asof(left, known, on="date", direction="backward", tolerance=self.funding_max_age)
        return merged["funding_3d"].to_numpy(dtype=float)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        if getattr(self, "dp", None) is not None:
            dataframe["funding_3d"] = self._funding_3d(dataframe["date"], metadata["pair"])
        else:
            # Unit tests only: no funding data; a scaled 3-day return stands in.
            ret = dataframe["close"] / dataframe["close"].shift(self.fallback_window) - 1
            dataframe["funding_3d"] = ret * 0.05
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = dataframe["funding_3d"].notna() & (dataframe["volume"] > 0)
        dataframe.loc[ok & (dataframe["funding_3d"] < self.long_below), "enter_long"] = 1
        dataframe.loc[ok & (dataframe["funding_3d"] > self.short_above), "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = dataframe["funding_3d"].notna() & (dataframe["volume"] > 0)
        dataframe.loc[ok & (dataframe["funding_3d"] >= self.long_exit), "exit_long"] = 1
        dataframe.loc[ok & (dataframe["funding_3d"] <= self.short_exit), "exit_short"] = 1
        return dataframe

    def leverage(
        self,
        pair: str,
        current_time,
        current_rate: float,
        proposed_leverage: float,
        max_leverage: float,
        entry_tag,
        side: str,
        **kwargs,
    ) -> float:
        return 1.0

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
        # One equal slot of total equity (same rule as CsMomentumLsV1).
        slot = proposed_stake
        wallets = getattr(self, "wallets", None)
        max_open = self.config.get("max_open_trades")
        if wallets is not None and isinstance(max_open, int) and max_open > 0:
            slot = wallets.get_total_stake_amount() / max_open
        return min(slot, max_stake)
