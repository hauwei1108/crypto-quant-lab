# 20261020-063657_TurtleRegimeV3

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurtleRegimeV3 v1.0.0 (`user_data/strategies/TurtleRegimeV3.py`, sha256 `d8bdb0c07936`)
- **Git:** 3741bee67a2850ebce2a4faa4c1c014c1acc4e29 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H11: H10 plus new entries only while BTC closes above its 50-day SMA; daily-mean block bootstrap CI lower bound above 0 at 0.2%/side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 103 | 495.58% | 3.401 | 14.61% | 1.727 | 0.513 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 67 | 113.22% | 2.759 | 21.38% | 1.119 | 0.322 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 67 | 109.33% | 2.674 | 21.96% | 1.096 | 0.316 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 67 | >= 30 | PASS |
| oos_profit_total | 1.132 | > 0.0 | PASS |
| oos_profit_factor | 2.759 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.214 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 1.093 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.648 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): PASS

- oos_bootstrap_mean_trade_ci_lower: 0.001 > 0.0
- oos_to_is_sharpe_ratio: 0.628 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00010178060846290638 not > 0.0
