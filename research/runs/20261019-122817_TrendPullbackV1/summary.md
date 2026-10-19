# 20261019-122817_TrendPullbackV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TrendPullbackV1 v1.0.0 (`user_data/strategies/TrendPullbackV1.py`, sha256 `d5b25fb3921b`)
- **Git:** 6df5944c753efa67fb241bcadf980caf639efa10 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H5 baseline: 4h RSI14 pullback below 35 inside uptrend (close and 25d SMA above 50d SMA), exit RSI above 65, default params, OOS PF at least 1.1 at 0.2% per side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 58 | 7.29% | 1.041 | 37.26% | 0.015 | 847.76% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 39 | 6.29% | 1.093 | 26.40% | 0.040 | 141.03% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 39 | 2.28% | 1.034 | 27.20% | 0.015 | 141.03% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 39 | >= 30 | PASS |
| oos_profit_total | 0.063 | > 0.0 | PASS |
| oos_profit_factor | 1.093 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.264 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | 0.023 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.019 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 2.691 | >= 0.3 | PASS |

## Failure reasons

- oos_profit_factor: 1.0931146435648804 not >= 1.1
- oos_max_drawdown_account: 0.26400975177030483 not <= 0.25
- oos_bootstrap_mean_trade_ci_lower: -0.018728718800494745 not > 0.0
