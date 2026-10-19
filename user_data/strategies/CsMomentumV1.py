"""Cross-sectional momentum rotation across the research pairs on 4h (long-only, spot).

Hypothesis: among the 6 research pairs, holding only the ones ranked in the
top 2 by 30-day return, while BTC is above its ~50-day SMA, earns a return
source different from plain trend-following (relative strength between coins
instead of the market's direction), with an OOS mean-trade bootstrap CI lower
bound above 0 after 0.2%/side costs.

Rank = 1 + number of other whitelist pairs whose momentum on the same candle
is strictly higher. Peers are read from the DataProvider and merged on the
candle date, so a candle only sees peer candles with the same timestamp.
Without a DataProvider (unit tests) the pair is ranked against itself only.

Designed after the 4h trend runs (20261019-132931_TsMomentumV2,
20261019-134013_TurtleRegimeV1) were seen on the same OOS window, so the OOS
window is not fully fresh for this research line; a PASS needs holdout
confirmation before paper.

Idea credit: cross-sectional ("relative strength") momentum as described in
public literature (e.g. Jegadeesh & Titman 1993; Liu, Tsyvinski & Wu 2022 for
crypto). Implemented from scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import numpy as np
import talib.abstract as ta
from freqtrade.strategy import CategoricalParameter, IntParameter, IStrategy
from pandas import DataFrame

REGIME_PAIR = "BTC/USDT"


class CsMomentumV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.20  # wide catastrophe stop; regular exits come from the signal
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

    # Lookback in 4h candles: 90 = 15 days, 180 = 30 days, 270 = 45 days.
    mom_window = CategoricalParameter([90, 180, 270], default=180, space="buy", optimize=True)
    top_k = IntParameter(1, 3, default=2, space="buy", optimize=True)
    # Exit once the pair drops below this rank (hysteresis vs top_k).
    exit_rank = IntParameter(2, 5, default=4, space="sell", optimize=True)
    regime_period = 300  # 4h candles, ~50 days

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(pair, self.timeframe) for pair in self.dp.current_whitelist()]

    def _peers(self, pair: str) -> dict:
        if getattr(self, "dp", None) is None:
            return {}
        frames = {}
        for peer in self.dp.current_whitelist():
            if peer == pair:
                continue
            df = self.dp.get_pair_dataframe(pair=peer, timeframe=self.timeframe)
            if df is not None and not df.empty:
                frames[peer] = df[["date", "close"]]
        return frames

    @staticmethod
    def _aligned(dataframe: DataFrame, peer: DataFrame, column: str) -> np.ndarray:
        return dataframe[["date"]].merge(peer[["date", column]], on="date", how="left")[column].to_numpy()

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        peers = self._peers(metadata["pair"])
        for window in self.mom_window.range:
            col = f"mom_{window}"
            dataframe[col] = dataframe["close"] / dataframe["close"].shift(window) - 1
            ahead = np.zeros(len(dataframe), dtype=int)
            own = dataframe[col].to_numpy()
            for peer in peers.values():
                peer_mom = (peer["close"] / peer["close"].shift(window) - 1).rename(col)
                theirs = self._aligned(dataframe, peer[["date"]].join(peer_mom), col)
                with np.errstate(invalid="ignore"):
                    ahead += np.nan_to_num(theirs, nan=-np.inf) > own
            dataframe[f"rank_{window}"] = 1 + ahead

        dataframe["sma_regime"] = ta.SMA(dataframe, timeperiod=self.regime_period)
        regime = peers.get(REGIME_PAIR)
        if regime is None:
            dataframe["regime_up"] = (dataframe["close"] > dataframe["sma_regime"]).astype(int)
        else:
            regime = regime.copy()
            regime_sma = ta.SMA(regime, timeperiod=self.regime_period)
            regime["regime_up"] = (regime["close"] > regime_sma).astype(int)
            aligned = self._aligned(dataframe, regime, "regime_up")
            dataframe["regime_up"] = np.nan_to_num(aligned, nan=0).astype(int)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        w = self.mom_window.value
        dataframe.loc[
            (dataframe[f"rank_{w}"] <= self.top_k.value)
            & (dataframe[f"mom_{w}"] > 0)
            & (dataframe["regime_up"] == 1)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        w = self.mom_window.value
        dataframe.loc[
            (
                (dataframe[f"rank_{w}"] > self.exit_rank.value)
                | (dataframe[f"mom_{w}"] < 0)
                | (dataframe["regime_up"] == 0)
            )
            & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
        return dataframe
