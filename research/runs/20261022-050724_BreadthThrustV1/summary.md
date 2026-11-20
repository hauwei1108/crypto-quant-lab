# 20261022-050724_BreadthThrustV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** BreadthThrustV1 v1.0.0 (`user_data/strategies/BreadthThrustV1.py`, sha256 `dcb5dfdfef6b`)
- **Git:** e19000b13b634be5131eb21cc01ca1e0da877c68 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H28 breadth thrust: share of 24 pairs above 20d SMA goes from 25% or less to 75% or more within 10 days, hold all pairs up to 20 days; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1107 | 260.21% | 1.555 | 22.55% | 0.935 | 2.031 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 768 | 52.69% | 1.396 | 22.68% | 0.591 | 1.418 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 768 | 43.30% | 1.322 | 23.61% | 0.536 | 1.211 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 768 | >= 30 | PASS |
| oos_profit_total | 0.527 | > 0.0 | PASS |
| oos_profit_factor | 1.396 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.227 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.433 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.632 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): PASS

- oos_bootstrap_mean_trade_ci_lower: 0.007 > 0.0
- oos_to_is_sharpe_ratio: 0.698 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.0008815631567547957 not > 0.0
