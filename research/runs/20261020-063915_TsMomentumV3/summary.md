# 20261020-063915_TsMomentumV3

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumV3 v1.0.0 (`user_data/strategies/TsMomentumV3.py`, sha256 `ea9efdaa7c48`)
- **Git:** 3741bee67a2850ebce2a4faa4c1c014c1acc4e29 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H12: TsMomentumV2 + 50% vol-target sizing (4h); daily-mean block bootstrap CI lower bound above 0 at 0.2%/side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 174 | 651.19% | 2.343 | 22.52% | 1.642 | 0.515 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 111 | 106.74% | 2.036 | 16.22% | 1.215 | 0.421 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 111 | 100.87% | 1.967 | 16.67% | 1.172 | 0.405 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 111 | >= 30 | PASS |
| oos_profit_total | 1.067 | > 0.0 | PASS |
| oos_profit_factor | 2.036 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.162 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 1.009 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.740 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.002 > 0.0
- oos_to_is_sharpe_ratio: 0.818 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00024252944541244134 not > 0.0
