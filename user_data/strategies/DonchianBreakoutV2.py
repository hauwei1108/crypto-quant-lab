"""Donchian breakout with volatility-target sizing (long-only, spot).

Hypothesis (H9): DonchianBreakoutV1's entries and exits, with each position
sized to a 50% annualized volatility target (14-day realized volatility of 1h
returns, capped at one equal-weight slot) and no new entries while realized
volatility is above 100%, raise OOS risk-adjusted return and lift the
per-trade bootstrap CI lower bound above 0 after 0.2%/side costs.

Sizing alone cannot move the per-trade gate: profit_ratio does not depend on
stake. Only the entry filter changes which trades exist; the sizing changes
profit, drawdown and Sharpe.

Designed after DonchianBreakoutV1 (20261019-141343_DonchianBreakoutV1) was seen
on the same OOS window, so a PASS needs holdout confirmation before paper.

Idea credit: volatility-managed momentum / trend (e.g. Grobys et al. 2025,
FMPM; Zarattini, Pagani & Barbon 2025, SFI RP 25-80). Implemented from
scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V3, ...).
"""

import math

import numpy as np
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame

CANDLES_PER_YEAR = 24 * 365


class DonchianBreakoutV2(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "1h"
    can_short = False

    minimal_roi = {"0": 100}
    stoploss = -0.10
    trailing_stop = False

    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 400

    order_types = {
        "entry": "market",
        "exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    entry_window = IntParameter(20, 120, default=55, space="buy", optimize=True)
    exit_window = IntParameter(10, 60, default=20, space="sell", optimize=True)
    volume_window = IntParameter(10, 50, default=20, space="buy", optimize=False)

    vol_window = 336  # 1h candles = 14 days
    target_vol = 0.50  # annualized
    max_entry_vol = 1.00  # annualized; no new entries above this

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # shift(1): channel is built from *previous* candles only (no lookahead).
        for window in self.entry_window.range:
            dataframe[f"dc_high_{window}"] = dataframe["high"].rolling(window).max().shift(1)
        for window in self.exit_window.range:
            dataframe[f"dc_low_{window}"] = dataframe["low"].rolling(window).min().shift(1)
        dataframe["vol_ma"] = dataframe["volume"].rolling(self.volume_window.value).mean()
        log_ret = np.log(dataframe["close"] / dataframe["close"].shift(1))
        dataframe["realized_vol"] = log_ret.rolling(self.vol_window).std() * math.sqrt(CANDLES_PER_YEAR)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe[f"dc_high_{self.entry_window.value}"])
            & (dataframe["volume"] > dataframe["vol_ma"])
            & (dataframe["realized_vol"] <= self.max_entry_vol)
            & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] < dataframe[f"dc_low_{self.exit_window.value}"]) & (dataframe["volume"] > 0),
            "exit_long",
        ] = 1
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
        # One equal-weight slot of total equity, scaled down by volatility. Using total
        # equity (not the free balance behind proposed_stake) keeps cash freed by
        # small positions from inflating later ones.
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
