# 20261019-141343_DonchianBreakoutV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** DonchianBreakoutV1 v1.0.0 (`user_data/strategies/DonchianBreakoutV1.py`, sha256 `67bc50e777c2`)
- **Git:** 961c5964d721a56b3b72a63ebbf197b9d028d694 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H3: 1h close above prior N-candle high with volume expansion leads to follow-through that covers costs (6 pairs)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1199 | 146.57% | 1.108 | 64.14% | 0.402 | 746.71% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 666 | 37.51% | 1.176 | 21.39% | 0.624 | 151.73% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 666 | 10.71% | 1.053 | 23.44% | 0.204 | 151.73% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 666 | >= 30 | PASS |
| oos_profit_total | 0.375 | > 0.0 | PASS |
| oos_profit_factor | 1.176 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.214 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.107 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 1.552 | >= 0.3 | PASS |

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.0018802766290210973 not > 0.0
