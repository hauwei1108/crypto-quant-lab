"""Fade one-hour coin-specific jumps while BTC is flat (USDT-M futures, 1x).

Hypothesis (H23): on the 20-pair perpetual pool, when a coin moves at least 4%
in one hour while BTC/USDT:USDT moves at most 0.5% in that same hour, the move
is coin-specific (a pump, a liquidation cascade, a thin order book) rather
than news about the whole market, and about half of it reverts within hours.
Fading it (short after a jump up, long after a jump down) until half the jump
has reverted, or for at most 12 hours, earns that reversal on many separate events that
do not depend on the market's direction, so the daily-mean block-bootstrap CI
lower bound should be above 0 after 0.15%/side stress costs.

How it differs from H2 (BollingerMeanReversionV1) and H18
(VolumeCapitulationV1): both bought hourly drops on spot and lost because the
drops clustered on market-wide crash days that kept falling (seen before this
design). Here the BTC-flat condition removes market-wide moves by
construction, both directions are traded, and costs are futures costs.

Rules (fixed before any run; no hyperopt):
- jump: the coin's own 1h return >= +4% (short) or <= -4% (long);
- BTC filter: |BTC/USDT:USDT 1h return on the same candle| <= 0.5%;
- exit signal: close back past the midpoint of the latest jump candle in that
  direction (half the jump reverted; the midpoint is kept for 12 candles);
- 12-hour time stop (custom_exit), stoploss -8%;
- one equal slot of total equity; BTC/USDT:USDT itself never trades.
BTC is read from the DataProvider and merged on the candle date. Without a
DataProvider (unit tests only) BTC counts as flat.

Designed after 24 runs on the same OOS window; a PASS needs holdout
confirmation before paper.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

from datetime import timedelta

import numpy as np
from freqtrade.strategy import IStrategy
from pandas import DataFrame

LEADER = "BTC/USDT:USDT"


class IdioJumpFadeV1(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = True  # runs on USDT-M futures (research.py picks the futures config)

    minimal_roi = {"0": 100}
    stoploss = -0.08
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 2

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    jump = 0.04
    btc_flat = 0.005
    max_hold = timedelta(hours=12)
    mid_ttl = 12  # candles a jump midpoint stays the exit target

    def version(self) -> str:
        return "1.0.0"

    def informative_pairs(self):
        if getattr(self, "dp", None) is None:
            return []
        return [(LEADER, self.timeframe)]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        close = dataframe["close"]
        dataframe["ret"] = close.pct_change()
        mid = (close + close.shift(1)) / 2  # half way back through this candle's move
        dataframe["down_mid"] = mid.where(dataframe["ret"] <= -self.jump).ffill(limit=self.mid_ttl)
        dataframe["up_mid"] = mid.where(dataframe["ret"] >= self.jump).ffill(limit=self.mid_ttl)
        dataframe["tradable"] = 1
        if getattr(self, "dp", None) is None:
            # Unit tests only: BTC counts as flat.
            dataframe["btc_ret"] = 0.0
        else:
            if metadata["pair"] == LEADER:
                dataframe["tradable"] = 0
            btc = self.dp.get_pair_dataframe(pair=LEADER, timeframe=self.timeframe)
            if btc is None or btc.empty:
                dataframe["btc_ret"] = np.nan
            else:
                b = btc[["date"]].copy()
                b["btc_ret"] = btc["close"].pct_change()
                aligned = dataframe[["date"]].merge(b, on="date", how="left")
                dataframe["btc_ret"] = aligned["btc_ret"].to_numpy()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = (
            (dataframe["tradable"] == 1)
            & (dataframe["btc_ret"].abs() <= self.btc_flat)
            & (dataframe["volume"] > 0)
        )
        dataframe.loc[ok & (dataframe["ret"] <= -self.jump), "enter_long"] = 1
        dataframe.loc[ok & (dataframe["ret"] >= self.jump), "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        ok = dataframe["volume"] > 0
        dataframe.loc[ok & (dataframe["close"] >= dataframe["down_mid"]), "exit_long"] = 1
        dataframe.loc[ok & (dataframe["close"] <= dataframe["up_mid"]), "exit_short"] = 1
        return dataframe

    def custom_exit(
        self, pair: str, trade, current_time, current_rate: float, current_profit: float, **kwargs
    ):
        if current_time - trade.open_date_utc >= self.max_hold:
            return "time_12h"
        return None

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
