# 20261020-070520_TsMomentumLsV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumLsV1 v1.0.0 (`user_data/strategies/TsMomentumLsV1.py`, sha256 `f7698f0a6d74`)
- **Git:** 73a7922fabf164ba929cd6d5006c8f6a4d1a236e on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H13: TsMomentumV3 long rule plus mirror short side on USDT-M perps 1x isolated; daily-mean block bootstrap CI lower bound above 0 at 0.15%/side plus funding
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 366 | 358.33% | 1.516 | 27.88% | 1.275 | 0.583 | 544.35% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 244 | 42.66% | 1.246 | 29.86% | 0.657 | 0.302 | 151.71% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 244 | 35.20% | 1.204 | 31.53% | 0.582 | 0.258 | 151.71% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 244 | >= 30 | PASS |
| oos_profit_total | 0.427 | > 0.0 | PASS |
| oos_profit_factor | 1.246 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.299 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | 0.352 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.516 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.016 > 0.0
- oos_to_is_sharpe_ratio: 0.518 >= 0.3

## Failure reasons

- oos_max_drawdown_account: 0.298647576158109 not <= 0.25
- oos_bootstrap_daily_mean_ci_lower: -0.00078319901611964 not > 0.0
