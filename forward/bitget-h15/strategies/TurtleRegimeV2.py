"""TurtleRegimeV1 with volatility-target sizing on 4h (long-only, spot).

Hypothesis (H10): TurtleRegimeV1's entries and exits, with each position sized
to a 50% annualized volatility target (14-day realized volatility of 4h log
returns, capped at one equal-weight slot), raise the OOS annualized daily
Sharpe of the realized equity curve and lift the daily-mean block-bootstrap
CI lower bound above 0 after 0.2%/side costs.

Under the daily-equity gates (2026-10-20) sizing does move the significance
gate: daily returns are P&L / equity, so equalizing risk across BTC and the
more volatile alts changes the daily return series, not only drawdown. The
trade set is identical to V1 (no volatility entry filter).

Designed after TurtleRegimeV1 (20261019-134013_TurtleRegimeV1) and
DonchianBreakoutV2 (20261020-020907_DonchianBreakoutV2) were seen on the same
OOS window, so a PASS needs holdout confirmation before paper.

Idea credit: classic Turtle / Donchian channel rules; volatility-managed trend
(e.g. Grobys et al. 2025; Zarattini, Pagani & Barbon 2025). Implemented from
scratch; no third-party strategy code copied.

Version rule: any change to entry/exit/risk logic -> new class/file (V3, ...).
"""

import math

import numpy as np
import talib.abstract as ta
from freqtrade.strategy import IntParameter, IStrategy
from pandas import DataFrame

CANDLES_PER_YEAR = 6 * 365


class TurtleRegimeV2(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "4h"  # 6 candles per day
    can_short = False

    # Exit via signal / stoploss only; ROI effectively disabled.
    minimal_roi = {"0": 100}
    stoploss = -0.15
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

    # Windows in 4h candles: 120 = 20 days, 60 = 10 days, 300 = 50 days.
    entry_window = IntParameter(60, 180, default=120, space="buy", optimize=True)
    exit_window = IntParameter(30, 90, default=60, space="sell", optimize=True)
    regime_period = IntParameter(300, 300, default=300, space="buy", optimize=False)

    vol_window = 84  # 4h candles = 14 days
    target_vol = 0.50  # annualized

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # shift(1): channels are built from *previous* candles only (no lookahead).
        for window in self.entry_window.range:
            dataframe[f"dc_high_{window}"] = dataframe["high"].rolling(window).max().shift(1)
        for window in self.exit_window.range:
            dataframe[f"dc_low_{window}"] = dataframe["low"].rolling(window).min().shift(1)
        dataframe["ema_regime"] = ta.EMA(dataframe, timeperiod=self.regime_period.value)
        log_ret = np.log(dataframe["close"] / dataframe["close"].shift(1))
        dataframe["realized_vol"] = log_ret.rolling(self.vol_window).std() * math.sqrt(CANDLES_PER_YEAR)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe[f"dc_high_{self.entry_window.value}"])
            & (dataframe["close"] > dataframe["ema_regime"])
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
