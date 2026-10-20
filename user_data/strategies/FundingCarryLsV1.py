"""Market-neutral funding-rate carry on 4h (USDT-M futures, 1x).

Hypothesis (H17, pre-registered in research/proposals/2026-10-20-h17-funding-carry.md):
across the 20-pair perpetual pool, holding short the 4 pairs whose perpetuals
paid the most funding over the last 7 days and long the 4 that paid the least,
in equal dollar slots rebalanced once a day, earns the funding spread (shorts
receive what crowded longs pay) plus any underperformance of crowded coins.
The return source is a payment from leveraged longs, not the market's
direction, so OOS P&L should not cluster in a few alt rallies.

Signal: funding_7d = sum of the pair's funding rates settled in the 7 days up
to and including the candle's open time, i.e. funding paid per unit of long
notional over a week. Summing (not averaging) per settlement keeps pairs with
4h and 8h settlement intervals comparable. Only settlements at or before the
candle open count, and a value older than a day (stale or missing data) is
treated as missing, as is a pair with less than 7 days of funding history.

Ranks: rank_short = 1 + number of other pairs with higher funding_7d, plus the
peers with equal funding_7d that come earlier in the whitelist (ties are common:
in quiet markets most pairs settle at the 0.01% base rate). rank_long is the
same with "lower". A position also needs its pair on the right side of the
cross-sectional median (short: above, long: below); when every pair pays the
same rate there is no spread and nothing is held. Peers are read from the
DataProvider. Without a DataProvider (unit tests only) the sign of the pair's
own 7-day return stands in for its side.

Book structure is copied unchanged from CsMomentumLsV1 (H16) so that only the
ranking variable differs: 00:00 UTC rebalance, top_k 4 per side, exit past
rank 6, at least 10 ranked pairs, equal slots of total equity, 1x, -20% stop.

Designed after every OOS run up to H16 was seen on the same window; a PASS
needs holdout confirmation before paper.

Idea credit: crypto carry / funding-rate literature (e.g. Schmeling, Schrimpf
& Todorov 2023, "Crypto carry"). Implemented from scratch; no third-party
strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import numpy as np
import pandas as pd
from freqtrade.strategy import IStrategy
from pandas import DataFrame

FALLBACK_RANK = 10_000  # "not ranked" when there are no peers (unit tests)


class FundingCarryLsV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = True  # runs on USDT-M futures (research.py picks the futures config)

    minimal_roi = {"0": 100}
    stoploss = -0.20  # wide catastrophe stop on either side; regular exits come from the ranks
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

    funding_window = pd.Timedelta(days=7)
    funding_max_age = pd.Timedelta(days=1)  # older last settlement -> missing
    fallback_window = 42  # 4h candles = 7 days, unit-test stand-in only
    top_k = 4  # pairs entered per side
    exit_rank = 6  # close once the rank on that side is worse than this
    min_ranked = 10  # pairs with a funding signal needed before anything trades
    rebalance_hour = 0  # UTC hour of the candle open on which signals count

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        tf = self.dp.get_funding_rate_timeframe()
        return [(pair, tf, "funding_rate") for pair in self.dp.current_whitelist()]

    def _funding_7d(self, dates: pd.Series, pair: str) -> np.ndarray:
        """funding_7d of `pair` as known at each candle open in `dates` (NaN if unknown)."""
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
        known = summed.rename("funding_7d").reset_index()
        left = pd.DataFrame({"date": pd.to_datetime(dates).astype(known["date"].dtype)})
        merged = pd.merge_asof(left, known, on="date", direction="backward", tolerance=self.funding_max_age)
        return merged["funding_7d"].to_numpy(dtype=float)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        pair = metadata["pair"]
        if getattr(self, "dp", None) is not None:
            whitelist = list(self.dp.current_whitelist())
            scores = {p: self._funding_7d(dataframe["date"], p) for p in whitelist}
            own = scores[pair] if pair in scores else self._funding_7d(dataframe["date"], pair)
            own_idx = whitelist.index(pair) if pair in whitelist else len(whitelist)
            higher = np.zeros(len(dataframe), dtype=int)
            lower = np.zeros(len(dataframe), dtype=int)
            with np.errstate(invalid="ignore"):
                for idx, peer in enumerate(whitelist):
                    if peer == pair:
                        continue
                    theirs = scores[peer]
                    tie_first = (theirs == own) & (idx < own_idx)  # NaN compares False
                    higher += (theirs > own) | tie_first
                    lower += (theirs < own) | tie_first
                stacked = np.vstack([scores[p] for p in whitelist] + ([] if pair in scores else [own]))
                ranked = np.isfinite(stacked).sum(axis=0)
                median = np.full(len(dataframe), np.nan)
                any_ranked = ranked > 0
                median[any_ranked] = np.nanmedian(stacked[:, any_ranked], axis=0)
            dataframe["funding_7d"] = own
            dataframe["funding_median"] = median
            dataframe["rank_long"] = np.where(np.isfinite(own), 1 + lower, FALLBACK_RANK)
            dataframe["rank_short"] = np.where(np.isfinite(own), 1 + higher, FALLBACK_RANK)
            dataframe["n_ranked"] = ranked
        else:
            # Unit tests only: no funding data, the 7-day return's sign picks the side.
            ret = (dataframe["close"] / dataframe["close"].shift(self.fallback_window) - 1).to_numpy()
            dataframe["funding_7d"] = ret
            dataframe["funding_median"] = 0.0
            dataframe["rank_long"] = np.where(ret < 0, 1, FALLBACK_RANK)
            dataframe["rank_short"] = np.where(ret > 0, 1, FALLBACK_RANK)
            dataframe["n_ranked"] = np.where(np.isfinite(ret), self.min_ranked, 0)
        dataframe["rebalance"] = (dataframe["date"].dt.hour == self.rebalance_hour).astype(int)
        return dataframe

    def _sides(self, dataframe: DataFrame):
        below = dataframe["funding_7d"] < dataframe["funding_median"]  # NaN -> False
        above = dataframe["funding_7d"] > dataframe["funding_median"]
        return below, above

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = (
            (dataframe["rebalance"] == 1)
            & dataframe["funding_7d"].notna()
            & (dataframe["n_ranked"] >= self.min_ranked)
            & (dataframe["volume"] > 0)
        )
        below, above = self._sides(dataframe)
        dataframe.loc[ok & below & (dataframe["rank_long"] <= self.top_k), "enter_long"] = 1
        dataframe.loc[ok & above & (dataframe["rank_short"] <= self.top_k), "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = (dataframe["rebalance"] == 1) & (dataframe["volume"] > 0)
        below, above = self._sides(dataframe)
        dataframe.loc[ok & ((dataframe["rank_long"] > self.exit_rank) | ~below), "exit_long"] = 1
        dataframe.loc[ok & ((dataframe["rank_short"] > self.exit_rank) | ~above), "exit_short"] = 1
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
        # One equal slot of total equity for either side, so long and short dollars
        # match (same rule as CsMomentumLsV1).
        slot = proposed_stake
        wallets = getattr(self, "wallets", None)
        max_open = self.config.get("max_open_trades")
        if wallets is not None and isinstance(max_open, int) and max_open > 0:
            slot = wallets.get_total_stake_amount() / max_open
        return min(slot, max_stake)
