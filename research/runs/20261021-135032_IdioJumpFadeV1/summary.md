# 20261021-135032_IdioJumpFadeV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** IdioJumpFadeV1 v1.0.0 (`user_data/strategies/IdioJumpFadeV1.py`, sha256 `d211912f8c68`)
- **Git:** c03d4b8f608ba296ffcc0f941712f90f3aaf311b on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H23 pre-registered, run once: perps 1h, fade a coin 1h move of 4% or more while BTC moves 0.5% or less, exit at half retrace or 12h, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 1h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1557 | -7.80% | 0.971 | 22.10% | -0.182 | -0.292 | 202.00% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 489 | 13.23% | 1.150 | 6.46% | 0.946 | 0.752 | 51.63% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 489 | 4.46% | 1.051 | 7.01% | 0.354 | 0.265 | 51.63% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 489 | >= 30 | PASS |
| oos_profit_total | 0.132 | > 0.0 | PASS |
| oos_profit_factor | 1.150 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.065 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.045 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.001 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -9.373961737166149e-06 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
