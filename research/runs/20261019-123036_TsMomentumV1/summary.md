# 20261019-123036_TsMomentumV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumV1 v1.0.0 (`user_data/strategies/TsMomentumV1.py`, sha256 `a36d109db187`)
- **Git:** 6df5944c753efa67fb241bcadf980caf639efa10 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H6 baseline: 4h hold while 30-day return positive and close above 50d SMA, exit when momentum negative, default params, OOS PF at least 1.1 at 0.2% per side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 139 | 1003.77% | 2.112 | 29.02% | 0.378 | 847.76% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 96 | 82.79% | 1.699 | 22.90% | 0.293 | 141.03% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 96 | 66.43% | 1.540 | 24.47% | 0.247 | 141.03% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 96 | >= 30 | PASS |
| oos_profit_total | 0.828 | > 0.0 | PASS |
| oos_profit_factor | 1.699 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.229 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.664 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.004 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.775 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.003666048778793466 not > 0.0
