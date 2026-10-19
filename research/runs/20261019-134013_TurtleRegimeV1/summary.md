# 20261019-134013_TurtleRegimeV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurtleRegimeV1 v1.0.0 (`user_data/strategies/TurtleRegimeV1.py`, sha256 `03336feeb636`)
- **Git:** 65e1ac4e3949ec4a04d9dd0950f315abbd5c273e on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H4 on 6 pairs: default-param TurtleRegimeV1 breakout gets 30+ OOS trades and keeps PF above 1.1 with bootstrap CI lower bound above 0
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 117 | 941.00% | 2.469 | 23.28% | 0.424 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 71 | 103.02% | 2.159 | 21.59% | 0.289 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 71 | 98.56% | 2.098 | 22.16% | 0.282 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 71 | >= 30 | PASS |
| oos_profit_total | 1.030 | > 0.0 | PASS |
| oos_profit_factor | 2.159 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.216 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.986 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.005 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.683 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.005165127047245759 not > 0.0
