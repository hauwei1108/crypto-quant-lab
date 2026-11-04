# 20261104-092645_TsMomentumMlV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumMlV1 v1.0.0 (`user_data/strategies/TsMomentumMlV1.py`, sha256 `1bb8a14da042`)
- **Git:** 206fb1592d97b1cc6bcdf5b694d5ac07914eb402 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H35 H14 entries filtered by FreqAI LightGBM 9-day return forecast above 0.4%; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-06-18 00:00:00 → 2023-07-01 00:00:00 | 504 | 174.13% | 2.270 | 16.64% | 2.101 | 1.439 | 183.19% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 277 | 31.78% | 1.764 | 9.42% | 1.178 | 0.841 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 277 | 29.68% | 1.700 | 9.71% | 1.115 | 0.794 | 50.72% |

## Returns by calendar year (report only, not a gate)

- is: 2020 18.86%, 2021 173.42%, 2022 -10.82%, 2023 -5.41%
- oos: 2023 -0.13%, 2024 26.21%, 2025 4.55%
- oos_stress: 2023 -0.55%, 2024 25.15%, 2025 4.20%

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 277 | >= 30 | PASS |
| oos_profit_total | 0.318 | > 0.0 | PASS |
| oos_profit_factor | 1.764 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.094 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.297 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.561 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.002 > 0.0
- oos_to_is_sharpe_ratio: 0.585 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00019411380328934622 not > 0.0
