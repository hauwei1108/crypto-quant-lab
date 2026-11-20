# 20261021-134722_CsReversalLsV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** CsReversalLsV1 v1.0.0 (`user_data/strategies/CsReversalLsV1.py`, sha256 `f30fdefbee25`)
- **Git:** c03d4b8f608ba296ffcc0f941712f90f3aaf311b on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H22 pre-registered, run once: perps 4h, daily long 4 worst and short 4 best 7-day returns, exit past rank 6, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 2881 | -54.44% | 0.912 | 60.62% | -0.612 | -1.414 | 197.64% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 1749 | 9.09% | 1.021 | 19.22% | 0.302 | 0.324 | 52.37% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 1735 | -17.47% | 0.955 | 30.19% | -0.279 | -0.720 | 52.37% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 1749 | >= 30 | PASS |
| oos_profit_total | 0.091 | > 0.0 | PASS |
| oos_profit_factor | 1.021 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.192 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | -0.175 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.003 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_profit_factor: 1.0210082492324226 not >= 1.1
- oos_stress_fee_profit_total: -0.17466580768 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0005605914155261317 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
