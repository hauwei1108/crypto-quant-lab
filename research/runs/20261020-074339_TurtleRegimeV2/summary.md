# 20261020-074339_TurtleRegimeV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurtleRegimeV2 v1.0.0 (`user_data/strategies/TurtleRegimeV2.py`, sha256 `ae6c9620154d`)
- **Git:** 8e5f6f56fbdef48abfeb138508aa6d655522581b on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H15: TurtleRegimeV2 unchanged on the 24-pair spot pool; control for H14 to separate the pool effect from the signal family
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 489 | 215.15% | 2.004 | 20.10% | 1.917 | 1.352 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 274 | 71.96% | 2.019 | 15.23% | 1.323 | 0.982 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 274 | 69.05% | 1.967 | 15.71% | 1.287 | 0.953 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 274 | >= 30 | PASS |
| oos_profit_total | 0.720 | > 0.0 | PASS |
| oos_profit_factor | 2.019 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.152 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.691 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.690 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): PASS

- oos_bootstrap_mean_trade_ci_lower: 0.014 > 0.0
- oos_to_is_sharpe_ratio: 0.726 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.0001334767474307494 not > 0.0
