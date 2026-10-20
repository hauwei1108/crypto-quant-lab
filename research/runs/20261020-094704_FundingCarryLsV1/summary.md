# 20261020-094704_FundingCarryLsV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** FundingCarryLsV1 v1.0.0 (`user_data/strategies/FundingCarryLsV1.py`, sha256 `c33dd0f95b13`)
- **Git:** b6360629588adeaf8991724bca6401275528e659 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H17 pre-registered: market-neutral funding carry on 20 USDT-M perps, short top-4 7d funding, long bottom-4, 1x; single run
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1225 | 83.17% | 1.090 | 33.70% | 0.711 | 0.546 | 197.64% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 705 | 1.75% | 1.008 | 22.79% | 0.148 | 0.047 | 52.37% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 703 | -9.58% | 0.957 | 26.70% | -0.117 | -0.274 | 52.37% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 705 | >= 30 | PASS |
| oos_profit_total | 0.018 | > 0.0 | PASS |
| oos_profit_factor | 1.008 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.228 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | -0.096 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.208 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.009 > 0.0
- oos_to_is_sharpe_ratio: 0.087 >= 0.3

## Failure reasons

- oos_profit_factor: 1.0075575402795165 not >= 1.1
- oos_stress_fee_profit_total: -0.09582475996999999 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0006915375190497482 not > 0.0
- oos_to_is_daily_sharpe_ratio: 0.20842165421647552 not >= 0.3
