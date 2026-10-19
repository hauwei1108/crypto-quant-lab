# 20261019-135640_CsMomentumV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** CsMomentumV1 v1.0.0 (`user_data/strategies/CsMomentumV1.py`, sha256 `df4da16e7037`)
- **Git:** 138e3ba268852b66ee83bdf31aa6adca9865c01c on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H8: holding the top 2 of 6 pairs by 30-day return while BTC is above its 50-day SMA gives OOS mean-trade bootstrap CI lower bound above 0 (needs holdout)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 213 | 561.96% | 2.540 | 16.54% | 0.600 | 734.70% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 193 | 60.92% | 1.675 | 18.25% | 0.461 | 151.74% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 193 | 51.16% | 1.550 | 19.15% | 0.402 | 151.74% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 193 | >= 30 | PASS |
| oos_profit_total | 0.609 | > 0.0 | PASS |
| oos_profit_factor | 1.675 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.182 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.512 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.768 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.002422403302181424 not > 0.0
