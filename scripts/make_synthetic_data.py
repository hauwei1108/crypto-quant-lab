"""Generate synthetic OHLCV for CI smoke tests.

SYNTHETIC DATA IS NOT RESEARCH EVIDENCE. It only proves the pipeline runs.
Requires freqtrade to be importable (CI / local venv / container).

Usage:
    python scripts/make_synthetic_data.py --datadir /tmp/synth/binance \
        --start 2024-01-01 --days 120 [--trading-mode futures]

Writes every pair of research/splits.json (spot pairs, or the futures block).
Futures mode writes BTC/USDT:USDT-style futures candles (same prices as spot),
plus the 1h mark-price candles and 8-hourly funding rates freqtrade needs to
backtest futures.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from freqtrade.data.history import get_datahandler
from freqtrade.enums import CandleType

PAIRS = {
    "BTC/USDT": 40000.0,
    "ETH/USDT": 2500.0,
    "BNB/USDT": 300.0,
    "XRP/USDT": 0.5,
    "ADA/USDT": 0.4,
    "LTC/USDT": 70.0,
}
EXTRA_BASE_PRICE = 10.0  # any other research pair
SPLITS = Path(__file__).resolve().parents[1] / "research" / "splits.json"


def research_pairs(futures: bool) -> dict:
    """Pairs of research/splits.json -> base price; the original six keep their seeds."""
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    wanted = [p.split(":")[0] for p in (splits["futures"]["pairs"] if futures else splits["pairs"])]
    ordered = [p for p in PAIRS if p in wanted] + [p for p in wanted if p not in PAIRS]
    return {p: PAIRS.get(p, EXTRA_BASE_PRICE) for p in ordered}


def make_ohlcv(start: str, periods: int, freq: str, base: float, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    # Regime-switching drift so trend/mean-reversion/breakout all get trades.
    drift = np.repeat(rng.normal(0, 0.002, periods // 200 + 1), 200)[:periods]
    rets = drift + rng.normal(0, 0.01, periods)
    close = base * np.exp(np.cumsum(rets))
    open_ = np.concatenate([[base], close[:-1]])
    spread = np.abs(rng.normal(0, 0.004, periods)) * close
    high = np.maximum(open_, close) + spread
    low = np.minimum(open_, close) - spread
    volume = rng.lognormal(mean=6, sigma=0.5, size=periods)
    dates = pd.date_range(start=start, periods=periods, freq=freq, tz="UTC")
    return pd.DataFrame(
        {"date": dates, "open": open_, "high": high, "low": low, "close": close, "volume": volume}
    )


def add_shocks(
    df: pd.DataFrame, first: int = 800, every: int = 250, drop: float = 0.06, recover: float = 0.0
) -> pd.DataFrame:
    """Insert rare one-candle crashes on 8x volume.

    Gaussian returns never reach the 3-sigma, 3x-volume hours that event
    strategies (VolumeCapitulationV1) trade. Prices after each shock keep their
    shape, shifted down by `drop`; with `recover` > 0, prices from two candles
    later on win back that fraction of the drop (for strategies that exit on a
    partial rebound, e.g. IdioJumpFadeV1).
    """
    df = df.copy()
    prices = ["open", "high", "low", "close"]
    for k in range(first, len(df), every):
        df.loc[k:, prices] *= 1 - drop
        df.loc[k, "open"] /= 1 - drop
        df.loc[k, "high"] = df.loc[k, "open"]
        df.loc[k, "volume"] *= 8
        if recover:
            df.loc[k + 2 :, prices] *= 1 + recover * drop / (1 - drop)
    return df


def add_wicks(df: pd.DataFrame, first: int = 900, every: int = 300, depth: float = 0.05) -> pd.DataFrame:
    """Give rare candles a long lower wick (low far below the body, close unchanged).

    Gaussian candles never plunge and recover inside one hour, which
    WickReboundV1 trades. Only the low of each wick candle changes.
    """
    df = df.copy()
    for k in range(first, len(df), every):
        df.loc[k, "low"] = min(df.loc[k, "open"], df.loc[k, "close"]) * (1 - depth)
    return df


def add_market_wave(df: pd.DataFrame, start: int = 540, fall: int = 60, rise: int = 48) -> pd.DataFrame:
    """Apply one shared sell-off and rebound (same candles on every pair).

    Independent random walks never move together, so market-wide measures
    (BreadthThrustV1's share of pairs above their SMA) never swing from low to
    high. Prices fall 25% over `fall` candles, then win it back plus 5% over
    `rise` candles; only 4h spot data uses this.
    """
    df = df.copy()
    log_factor = np.zeros(len(df))
    bottom, top = start + fall, start + fall + rise
    log_factor[start:bottom] = np.linspace(0, np.log(0.75), fall)
    log_factor[bottom:top] = np.linspace(np.log(0.75), np.log(1.05), rise)
    log_factor[top:] = np.log(1.05)
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col] * np.exp(log_factor)
    return df


FUNDING_RATE = 0.0001  # per 8h settlement, a typical positive (longs pay) rate
FUNDING_SPREAD = 0.0001  # pair-to-pair and day-to-day variation so funding ranks are not all tied
FUNDING_SWING = 0.0004


def write_futures_extras(handler, pair: str, start: str, days: int, base: float, seed: int) -> None:
    mark = make_ohlcv(start, days * 24, "1h", base, seed)
    handler.ohlcv_store(pair, "1h", mark, CandleType.MARK)
    dates = pd.date_range(start=start, periods=days * 3, freq="8h", tz="UTC")
    rng = np.random.default_rng(seed + 1000)
    rates = FUNDING_RATE + FUNDING_SPREAD * ((seed % 5) - 2) / 2 + rng.normal(0, FUNDING_SPREAD, len(dates))
    # Slow crowding cycles reach both negative and several-times-base funding
    # (FundingSqueezeV1 trades only at those extremes).
    rates += FUNDING_SWING * np.sin(np.arange(len(dates)) / 25.0 + seed)
    funding = pd.DataFrame({"date": dates, "funding_rate": rates})
    handler.ohlcv_store(pair, "1h", funding, CandleType.FUNDING_RATE)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datadir", required=True)
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--days", type=int, default=120)
    parser.add_argument("--timeframes", nargs="+", default=["1h"])
    parser.add_argument("--trading-mode", choices=["spot", "futures"], default="spot")
    args = parser.parse_args()
    futures = args.trading_mode == "futures"

    datadir = Path(args.datadir)
    datadir.mkdir(parents=True, exist_ok=True)
    handler = get_datahandler(datadir, "feather")
    freq_map = {"1h": ("1h", 24), "4h": ("4h", 6)}
    for seed, (spot_pair, base) in enumerate(research_pairs(futures).items()):
        pair = f"{spot_pair}:USDT" if futures else spot_pair
        candle_type = CandleType.FUTURES if futures else CandleType.SPOT
        for tf in args.timeframes:
            freq, per_day = freq_map[tf]
            df = make_ohlcv(args.start, args.days * per_day, freq, base, seed)
            if tf == "1h" and futures:
                # Shocks at different candles per pair, so BTC is flat during the
                # other pairs' shocks (IdioJumpFadeV1); only 1h futures data uses this.
                df = add_shocks(df, first=800 + 17 * seed, recover=0.6)
            elif tf == "1h":
                df = add_wicks(add_shocks(df))
            elif not futures:
                df = add_market_wave(df)
            handler.ohlcv_store(pair, tf, df, candle_type)
            print(f"wrote synthetic {pair} {tf}: {len(df)} candles")
        if futures:
            write_futures_extras(handler, pair, args.start, args.days, base, seed)


if __name__ == "__main__":
    main()
