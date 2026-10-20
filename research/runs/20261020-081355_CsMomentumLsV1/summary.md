# 20261020-081355_CsMomentumLsV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** CsMomentumLsV1 v1.0.0 (`user_data/strategies/CsMomentumLsV1.py`, sha256 `6404dcb052a2`)
- **Git:** 137f0272543b81831d6cc90e328583c7ce3916ac on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H16: market-neutral cross-sectional momentum on 20 USDT-M perps, long top 4 / short bottom 4 by 30-day return, daily rebalance, 1x; spread PnL lifts the daily-mean CI lower bound above 0
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1134 | 13.47% | 1.019 | 48.19% | 0.268 | 0.087 | 197.64% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 680 | -5.09% | 0.977 | 31.83% | 0.019 | -0.113 | 52.37% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 679 | -12.64% | 0.940 | 36.88% | -0.142 | -0.298 | 52.37% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 680 | >= 30 | PASS |
| oos_profit_total | -0.051 | > 0.0 | FAIL |
| oos_profit_factor | 0.977 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.318 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.126 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.073 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.012 > 0.0
- oos_to_is_sharpe_ratio: -1.304 >= 0.3

## Failure reasons

- oos_profit_total: -0.05093753831999999 not > 0.0
- oos_profit_factor: 0.9767704582711977 not >= 1.1
- oos_max_drawdown_account: 0.3182765850659281 not <= 0.25
- oos_stress_fee_profit_total: -0.12639023754 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0010388955270350297 not > 0.0
- oos_to_is_daily_sharpe_ratio: 0.07262075273992463 not >= 0.3
