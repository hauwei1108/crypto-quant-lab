# 20261019-125154_TsMomentumV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumV2 v1.0.0 (`user_data/strategies/TsMomentumV2.py`, sha256 `1e9697afb18c`)
- **Git:** 0df39b7f8dfb4f5d1945fca977d125d2ae780f30 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H7: 180-bar momentum with 3% hysteresis band cuts whipsaw trades and lifts mean trade so bootstrap CI lower bound is above 0 (OOS seen via V1; needs holdout)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 50 | 1055.17% | 2.453 | 33.25% | 0.221 | 847.76% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 29 | 115.38% | 2.431 | 18.53% | 0.222 | 141.03% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 29 | 109.61% | 2.337 | 18.79% | 0.214 | 141.03% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 29 | >= 30 | FAIL |
| oos_profit_total | 1.154 | > 0.0 | PASS |
| oos_profit_factor | 2.431 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.185 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 1.096 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | 0.001 | > 0.0 | PASS |
| oos_to_is_sharpe_ratio | 1.007 | >= 0.3 | PASS |

## Failure reasons

- oos_min_trades: 29 not >= 30
