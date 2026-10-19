# 20261019-140255_BollingerMeanReversionV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** BollingerMeanReversionV1 v1.0.0 (`user_data/strategies/BollingerMeanReversionV1.py`, sha256 `267c79d76071`)
- **Git:** 138e3ba268852b66ee83bdf31aa6adca9865c01c on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H2: 1h close below lower Bollinger band with oversold RSI reverts to the middle band with positive expectancy after costs (6 pairs)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, ADA/USDT, LTC/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1668 | -75.81% | 0.704 | 78.12% | -3.071 | 746.71% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 872 | -21.45% | 0.889 | 42.48% | -0.966 | 151.73% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 872 | -41.10% | 0.767 | 51.23% | -2.146 | 151.73% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 872 | >= 30 | PASS |
| oos_profit_total | -0.215 | > 0.0 | FAIL |
| oos_profit_factor | 0.889 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.425 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.411 | > 0.0 | FAIL |
| oos_bootstrap_mean_trade_ci_lower | -0.004 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | None | >= 0.3 | FAIL |

## Failure reasons

- oos_profit_total: -0.21453707114000004 not > 0.0
- oos_profit_factor: 0.8891427427009073 not >= 1.1
- oos_max_drawdown_account: 0.4247927350161359 not <= 0.25
- oos_stress_fee_profit_total: -0.41097058592 not > 0.0
- oos_bootstrap_mean_trade_ci_lower: -0.0037538636842108283 not > 0.0
- oos_to_is_sharpe_ratio: None not >= 0.3
