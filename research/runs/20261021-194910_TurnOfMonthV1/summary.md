# 20261021-194910_TurnOfMonthV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TurnOfMonthV1 v1.0.0 (`user_data/strategies/TurnOfMonthV1.py`, sha256 `b7e9e30f5aef`)
- **Git:** df09db7a663edce5e722333adbc19d22a581cc6a on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H25 pre-registered, run once: spot 4h, hold all 24 pairs from last day of month to day 3, no tuning; OOS daily-mean CI lower above 0 at 0.2% per side
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1008 | 164.18% | 1.881 | 17.33% | 1.195 | 3.080 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 576 | -33.16% | 0.620 | 45.17% | -0.500 | -2.458 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 576 | -36.30% | 0.586 | 46.92% | -0.577 | -2.760 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 576 | >= 30 | PASS |
| oos_profit_total | -0.332 | > 0.0 | FAIL |
| oos_profit_factor | 0.620 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.452 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.363 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | -0.418 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.022 > 0.0
- oos_to_is_sharpe_ratio: -0.798 >= 0.3

## Failure reasons

- oos_profit_total: -0.33161975929000004 not > 0.0
- oos_profit_factor: 0.620053925024113 not >= 1.1
- oos_max_drawdown_account: 0.4516923683599998 not <= 0.25
- oos_stress_fee_profit_total: -0.36295389999 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0015707591304239517 not > 0.0
- oos_to_is_daily_sharpe_ratio: -0.41848186425787137 not >= 0.3
