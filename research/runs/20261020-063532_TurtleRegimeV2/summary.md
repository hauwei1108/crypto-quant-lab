# 20261020-063532_TurtleRegimeV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurtleRegimeV2 v1.0.0 (`user_data/strategies/TurtleRegimeV2.py`, sha256 `ae6c9620154d`)
- **Git:** 3741bee67a2850ebce2a4faa4c1c014c1acc4e29 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H10: TurtleRegimeV1 + 50% vol-target sizing (4h) lifts OOS daily Sharpe so the daily-mean block bootstrap CI lower bound is above 0 at 0.2%/side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 117 | 501.99% | 2.761 | 16.90% | 1.719 | 0.499 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 71 | 110.55% | 2.586 | 20.32% | 1.102 | 0.319 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 71 | 106.53% | 2.508 | 20.94% | 1.079 | 0.312 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 71 | >= 30 | PASS |
| oos_profit_total | 1.106 | > 0.0 | PASS |
| oos_profit_factor | 2.586 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.203 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 1.065 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.641 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.005 > 0.0
- oos_to_is_sharpe_ratio: 0.640 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.0001332113397878292 not > 0.0
