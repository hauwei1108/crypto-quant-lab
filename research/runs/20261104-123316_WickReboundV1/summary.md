# 20261104-123316_WickReboundV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** WickReboundV1 v1.0.0 (`user_data/strategies/WickReboundV1.py`, sha256 `05f88aa7c4e0`)
- **Git:** b7c9b6cbf0b38174dc3a97c1fe7a4353d879efe6 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H34 1h wick rebound: low 3% below open and lower wick at least 60% of range, buy next open, hold 12h; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 152 | 637.19% | 3.093 | 30.74% | 0.606 | 0.282 | 279.69% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 63 | 25.95% | 1.850 | 30.03% | 0.392 | 0.269 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 63 | 25.51% | 1.829 | 30.23% | 0.390 | 0.265 | 49.94% |

## Returns by calendar year (report only, not a gate)

- is: 2020 -46.37%, 2021 1192.34%, 2022 -21.64%, 2023 35.74%
- oos: 2023 -8.26%, 2024 -16.09%, 2025 63.62%
- oos_stress: 2023 -8.33%, 2024 -16.23%, 2025 63.45%

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 63 | >= 30 | PASS |
| oos_profit_total | 0.260 | > 0.0 | PASS |
| oos_profit_factor | 1.850 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.300 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | 0.255 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.648 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.043 > 0.0
- oos_to_is_sharpe_ratio: 0.953 >= 0.3

## Failure reasons

- oos_max_drawdown_account: 0.30025654711999994 not <= 0.25
- oos_bootstrap_daily_mean_ci_lower: -0.0007273383476090728 not > 0.0
