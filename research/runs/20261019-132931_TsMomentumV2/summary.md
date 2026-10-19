# 20261019-132931_TsMomentumV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumV2 v1.0.0 (`user_data/strategies/TsMomentumV2.py`, sha256 `1e9697afb18c`)
- **Git:** 65e1ac4e3949ec4a04d9dd0950f315abbd5c273e on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H7 on 6 pairs: default-param TsMomentumV2 keeps OOS edge with enough trades for bootstrap CI lower bound above 0 (OOS not clean; needs holdout)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 174 | 1271.91% | 1.990 | 27.21% | 0.436 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 111 | 81.56% | 1.619 | 24.93% | 0.333 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 111 | 75.09% | 1.567 | 25.52% | 0.315 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 111 | >= 30 | PASS |
| oos_profit_total | 0.816 | > 0.0 | PASS |
| oos_profit_factor | 1.619 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.249 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.751 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.765 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.0019069711927279728 not > 0.0
