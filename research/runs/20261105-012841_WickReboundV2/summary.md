# 20261105-012841_WickReboundV2

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** WickReboundV2 v1.0.0 (`user_data/strategies/WickReboundV2.py`, sha256 `c944efa71cc9`)
- **Git:** 24c2f65cf86375a3b6f4484f10faf269e6a6c754 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H34 (V2, exit bug fixed) 1h wick rebound: low 3% below open and lower wick at least 60% of range, buy next open, hold 12h; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 3006 | -36.36% | 0.891 | 52.87% | -0.362 | -1.712 | 279.69% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 912 | 18.19% | 1.275 | 15.89% | 0.906 | 1.852 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 912 | 9.60% | 1.144 | 16.03% | 0.519 | 1.027 | 49.94% |

## Returns by calendar year (report only, not a gate)

- is: 2020 -11.74%, 2021 -21.40%, 2022 -9.90%, 2023 1.81%
- oos: 2023 2.21%, 2024 11.97%, 2025 3.26%
- oos_stress: 2023 1.28%, 2024 6.36%, 2025 1.75%

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 912 | >= 30 | PASS |
| oos_profit_total | 0.182 | > 0.0 | PASS |
| oos_profit_factor | 1.275 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.159 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.096 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: 0.002 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -7.400819315806657e-05 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
