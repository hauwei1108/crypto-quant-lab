"""Generate synthetic OHLCV for CI smoke tests.

SYNTHETIC DATA IS NOT RESEARCH EVIDENCE. It only proves the pipeline runs.
Requires freqtrade to be importable (CI / local venv / container).

Usage:
    python scripts/make_synthetic_data.py --datadir /tmp/synth/binance \
        --start 2024-01-01 --days 120
"""

from __future__ import annotations

import argparse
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datadir", required=True)
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--days", type=int, default=120)
    parser.add_argument("--timeframes", nargs="+", default=["1h"])
    args = parser.parse_args()

    datadir = Path(args.datadir)
    datadir.mkdir(parents=True, exist_ok=True)
    handler = get_datahandler(datadir, "feather")
    freq_map = {"1h": ("1h", 24), "4h": ("4h", 6)}
    for seed, (pair, base) in enumerate(PAIRS.items()):
        for tf in args.timeframes:
            freq, per_day = freq_map[tf]
            df = make_ohlcv(args.start, args.days * per_day, freq, base, seed)
            handler.ohlcv_store(pair, tf, df, CandleType.SPOT)
            print(f"wrote synthetic {pair} {tf}: {len(df)} candles")


if __name__ == "__main__":
    main()
