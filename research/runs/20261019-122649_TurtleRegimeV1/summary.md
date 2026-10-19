# 20261019-122649_TurtleRegimeV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurtleRegimeV1 v1.0.0 (`user_data/strategies/TurtleRegimeV1.py`, sha256 `03336feeb636`)
- **Git:** 6df5944c753efa67fb241bcadf980caf639efa10 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H4 baseline: 4h close above prior 20-day high with close above 50-day EMA, exit on 10-day low, default params, OOS PF at least 1.1 at 0.2% per side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 39 | 842.36% | 2.674 | 21.60% | 0.185 | 847.76% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 24 | 71.36% | 1.963 | 23.57% | 0.162 | 141.03% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 24 | 67.46% | 1.900 | 24.26% | 0.155 | 141.03% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 24 | >= 30 | FAIL |
| oos_profit_total | 0.714 | > 0.0 | PASS |
| oos_profit_factor | 1.963 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.236 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.675 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.012 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.880 | >= 0.3 | PASS |

## Failure reasons

- oos_min_trades: 24 not >= 30
- oos_bootstrap_mean_trade_ci_lower: -0.012362834776051 not > 0.0
