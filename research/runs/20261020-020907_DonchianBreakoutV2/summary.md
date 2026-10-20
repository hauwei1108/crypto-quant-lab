# 20261020-020907_DonchianBreakoutV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** DonchianBreakoutV2 v1.0.0 (`user_data/strategies/DonchianBreakoutV2.py`, sha256 `125dc1e56258`)
- **Git:** 659bc8f27ecc494d5b2e322fafca8cad2884fd4f on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H9: Donchian 1h with vol-target sizing (50% annual target, no entry above 100% vol) lifts OOS risk-adjusted return and per-trade CI lower bound above 0 (6 pairs)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 896 | 69.15% | 1.208 | 30.22% | 0.794 | 746.71% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 579 | 45.70% | 1.338 | 9.68% | 0.803 | 151.73% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 579 | 23.94% | 1.177 | 14.08% | 0.470 | 151.73% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 579 | >= 30 | PASS |
| oos_profit_total | 0.457 | > 0.0 | PASS |
| oos_profit_factor | 1.338 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.097 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.239 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 1.011 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.0018313359047128163 not > 0.0
