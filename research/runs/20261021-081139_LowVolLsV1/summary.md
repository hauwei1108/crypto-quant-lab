# 20261021-081139_LowVolLsV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** LowVolLsV1 v1.0.0 (`user_data/strategies/LowVolLsV1.py`, sha256 `e69a5d24dd56`)
- **Git:** 1a76053e1a8513ded39e94f76bbbf24b19bffe14 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H19 pre-registered, run once: 20 perps, daily long 4 lowest 30d vol, short 4 highest, risk-balanced 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 426 | 62.38% | 1.153 | 26.26% | 0.618 | 0.313 | 197.64% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 234 | 47.81% | 1.333 | 18.68% | 0.780 | 0.460 | 52.37% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 234 | 44.01% | 1.308 | 19.11% | 0.731 | 0.427 | 52.37% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 234 | >= 30 | PASS |
| oos_profit_total | 0.478 | > 0.0 | PASS |
| oos_profit_factor | 1.333 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.187 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.440 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 1.262 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.011 > 0.0
- oos_to_is_sharpe_ratio: 1.470 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00026363645638778876 not > 0.0
