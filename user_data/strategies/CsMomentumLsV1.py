"""Market-neutral cross-sectional momentum on 4h (USDT-M futures, 1x).

Hypothesis (H16): across the 20-pair perpetual pool, holding long the 4 pairs
with the highest 30-day return and short the 4 with the lowest, in equal
dollar slots and rebalanced once a day, earns the spread between coins rather
than the market's direction. Its OOS P&L should then be spread over time
instead of clustering in a few alt rallies, and lift the daily-mean
block-bootstrap CI lower bound above 0 after 0.15%/side stress costs.

Long-only trend on spot raised the daily Sharpe to 1.61 on 24 pairs but stayed
about 2 bp/day short of the significance gate because the profit came from a
few market-wide episodes in 2024 (20261020-074142_TsMomentumV3). Netting a
short book of the weakest coins against the long book removes most of that
common market move.

Ranks: rank_long = 1 + number of other whitelist pairs whose momentum on the
same candle is strictly higher; rank_short is the same with "lower". Pairs
without momentum yet (not listed, or still in their lookback) are left out of
both counts, and no pair trades until at least `min_ranked` pairs have
momentum. Peers are read from the DataProvider and merged on the candle date,
so a candle only sees peer candles with the same timestamp. Without a
DataProvider (unit tests only) the sign of the pair's own momentum stands in
for its rank.

Entries and exits are evaluated only on the candle that opens at 00:00 UTC
(daily rebalance). Hysteresis: a position is closed when its rank falls past
`exit_rank`, so each side holds between `top_k` and `exit_rank` pairs and the
book is roughly, not exactly, dollar neutral. Stakes are equal slots of total
equity (no volatility scaling) so long and short dollars match.

Designed after every spot OOS run and H13 were seen on the same window; a PASS
needs holdout confirmation before paper.

Idea credit: cross-sectional momentum (Jegadeesh & Titman 1993; Liu,
Tsyvinski & Wu 2022 for crypto). Implemented from scratch; no third-party
strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame

FALLBACK_RANK = 10_000  # "not ranked" when there are no peers (unit tests)


class CsMomentumLsV1(IStrategy):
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

    mom_window = 180  # 4h candles = 30 days
    top_k = 4  # pairs entered per side
    exit_rank = 6  # close once the rank on that side is worse than this
    min_ranked = 10  # pairs with momentum needed before anything trades
    rebalance_hour = 0  # UTC hour of the candle open on which signals count

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(pair, self.timeframe) for pair in self.dp.current_whitelist()]

    def _peer_momentum(self, dataframe: DataFrame, pair: str) -> list:
        if getattr(self, "dp", None) is None:
            return []
        out = []
        for peer in self.dp.current_whitelist():
            if peer == pair:
                continue
            df = self.dp.get_pair_dataframe(pair=peer, timeframe=self.timeframe)
            if df is None or df.empty:
                continue
            mom = (df["close"] / df["close"].shift(self.mom_window) - 1).rename("mom")
            aligned = dataframe[["date"]].merge(df[["date"]].join(mom), on="date", how="left")
            out.append(aligned["mom"].to_numpy())
        return out

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        mom = dataframe["close"] / dataframe["close"].shift(self.mom_window) - 1
        dataframe["mom"] = mom
        own = mom.to_numpy()
        peers = self._peer_momentum(dataframe, metadata["pair"])
        if peers:
            higher = np.zeros(len(dataframe), dtype=int)
            lower = np.zeros(len(dataframe), dtype=int)
            ranked = np.isfinite(own).astype(int)
            with np.errstate(invalid="ignore"):
                for theirs in peers:
                    higher += theirs > own  # NaN on either side compares False
                    lower += theirs < own
                    ranked += np.isfinite(theirs)
            dataframe["rank_long"] = 1 + higher
            dataframe["rank_short"] = 1 + lower
            dataframe["n_ranked"] = ranked
        else:
            dataframe["rank_long"] = np.where(own > 0, 1, FALLBACK_RANK)
            dataframe["rank_short"] = np.where(own < 0, 1, FALLBACK_RANK)
            dataframe["n_ranked"] = np.where(np.isfinite(own), self.min_ranked, 0)
        dataframe["rebalance"] = (dataframe["date"].dt.hour == self.rebalance_hour).astype(int)
        return dataframe

    def _tradable(self, dataframe: DataFrame):
        return (
            (dataframe["rebalance"] == 1)
            & dataframe["mom"].notna()
            & (dataframe["n_ranked"] >= self.min_ranked)
            & (dataframe["volume"] > 0)
        )

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = self._tradable(dataframe)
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
        # match. Using total equity (not the free balance behind proposed_stake)
        # keeps cash freed by closed positions from inflating later ones.
        slot = proposed_stake
        wallets = getattr(self, "wallets", None)
        max_open = self.config.get("max_open_trades")
        if wallets is not None and isinstance(max_open, int) and max_open > 0:
            slot = wallets.get_total_stake_amount() / max_open
        return min(slot, max_stake)
