"""Low-volatility minus high-volatility on 4h (USDT-M futures, 1x).

Hypothesis (H19): across the 20-pair perpetual pool, holding long the 4 pairs
with the lowest 30-day realized volatility and short the 4 with the highest,
rebalanced once a day with risk-balanced stakes, earns the low-risk anomaly:
lottery-seeking buyers overpay for the most volatile coins (Baker, Bradley &
Wurgler 2011; Frazzini & Pedersen 2014 "betting against beta"). The return
comes from the volatility ranking, not from price trends or funding, so its
daily-mean block-bootstrap CI lower bound should be above 0 after 0.15%/side
stress costs.

How it differs from earlier runs: CsMomentumLsV1 (H16,
20261020-081355_CsMomentumLsV1) used the same pool, rebalance clock and
hysteresis but ranked on 30-day return; FundingCarryLsV1 (H17,
20261020-094704_FundingCarryLsV1) ranked on funding. Only the ranking variable
and the stake rule are new.

Ranks: rank_long = 1 + number of other whitelist pairs whose volatility on the
same candle is strictly lower; rank_short is the same with "higher". Pairs
without volatility yet are left out of both counts, and nothing trades until
`min_ranked` pairs have it. Peers come from the DataProvider merged on the
candle date. Without a DataProvider (unit tests only) the pair's own rolling
median volatility stands in for the cross-section.

Stakes: one slot of total equity (total / max_open_trades) times
min(1, cross-sectional median volatility / own volatility). The low-volatility
longs get a full slot and the high-volatility shorts a smaller one, so each
side carries roughly the same risk without any position above 1x.

Designed after 20 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import math

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame

FALLBACK_RANK = 10_000  # "not ranked" when there are no peers (unit tests)


class LowVolLsV1(IStrategy):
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

    vol_window = 180  # 4h candles = 30 days
    top_k = 4  # pairs entered per side
    exit_rank = 6  # close once the rank on that side is worse than this
    min_ranked = 10  # pairs with volatility needed before anything trades
    rebalance_hour = 0  # UTC hour of the candle open on which signals count

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(pair, self.timeframe) for pair in self.dp.current_whitelist()]

    def _vol(self, df: DataFrame):
        log_ret = np.log(df["close"] / df["close"].shift(1))
        return log_ret.rolling(self.vol_window).std() * math.sqrt(6 * 365)

    def _peer_vol(self, dataframe: DataFrame, pair: str) -> list:
        if getattr(self, "dp", None) is None:
            return []
        out = []
        for peer in self.dp.current_whitelist():
            if peer == pair:
                continue
            df = self.dp.get_pair_dataframe(pair=peer, timeframe=self.timeframe)
            if df is None or df.empty:
                continue
            aligned = dataframe[["date"]].merge(
                df[["date"]].join(self._vol(df).rename("vol")), on="date", how="left"
            )
            out.append(aligned["vol"].to_numpy())
        return out

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        vol = self._vol(dataframe)
        dataframe["vol"] = vol
        own = vol.to_numpy()
        peers = self._peer_vol(dataframe, metadata["pair"])
        if peers:
            higher = np.zeros(len(dataframe), dtype=int)
            lower = np.zeros(len(dataframe), dtype=int)
            with np.errstate(invalid="ignore"):
                for theirs in peers:
                    higher += theirs > own  # NaN on either side compares False
                    lower += theirs < own
                stacked = np.vstack(peers + [own])
                ranked = np.isfinite(stacked).sum(axis=0)
                median = np.full(len(dataframe), np.nan)
                any_ranked = ranked > 0
                median[any_ranked] = np.nanmedian(stacked[:, any_ranked], axis=0)
            dataframe["rank_long"] = np.where(np.isfinite(own), 1 + lower, FALLBACK_RANK)
            dataframe["rank_short"] = np.where(np.isfinite(own), 1 + higher, FALLBACK_RANK)
            dataframe["n_ranked"] = ranked
            dataframe["vol_median"] = median
        else:
            # Unit tests only: own rolling median volatility stands in for the cross-section.
            median = vol.rolling(self.vol_window).median().to_numpy()
            with np.errstate(invalid="ignore"):
                dataframe["rank_long"] = np.where(own < median, 1, FALLBACK_RANK)
                dataframe["rank_short"] = np.where(own > median, 1, FALLBACK_RANK)
            dataframe["n_ranked"] = np.where(np.isfinite(median), self.min_ranked, 0)
            dataframe["vol_median"] = median
        dataframe["rebalance"] = (dataframe["date"].dt.hour == self.rebalance_hour).astype(int)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = (
            (dataframe["rebalance"] == 1)
            & dataframe["vol"].notna()
            & (dataframe["n_ranked"] >= self.min_ranked)
            & (dataframe["volume"] > 0)
        )
        dataframe.loc[ok & (dataframe["rank_long"] <= self.top_k), "enter_long"] = 1
        dataframe.loc[ok & (dataframe["rank_short"] <= self.top_k), "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = (dataframe["rebalance"] == 1) & (dataframe["volume"] > 0)
        dataframe.loc[ok & (dataframe["rank_long"] > self.exit_rank), "exit_long"] = 1
        dataframe.loc[ok & (dataframe["rank_short"] > self.exit_rank), "exit_short"] = 1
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

    @staticmethod
    def risk_scale(vol: float, vol_median: float) -> float:
        if not (math.isfinite(vol) and math.isfinite(vol_median)) or vol <= 0 or vol_median <= 0:
            return 1.0
        return min(1.0, vol_median / vol)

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
        # One slot of total equity (as in CsMomentumLsV1), scaled down for pairs more
        # volatile than the cross-sectional median on the signal candle.
        slot = proposed_stake
        wallets = getattr(self, "wallets", None)
        max_open = self.config.get("max_open_trades")
        if wallets is not None and isinstance(max_open, int) and max_open > 0:
            slot = wallets.get_total_stake_amount() / max_open
        scale = 1.0
        if getattr(self, "dp", None) is not None:
            df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
            if df is not None and not df.empty and "vol" in df:
                scale = self.risk_scale(float(df["vol"].iat[-1]), float(df["vol_median"].iat[-1]))
        return min(slot * scale, max_stake)
