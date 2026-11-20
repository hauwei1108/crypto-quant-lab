# 20261104-092205_TsMomentumEqV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumEqV1 v1.0.0 (`user_data/strategies/TsMomentumEqV1.py`, sha256 `d95bbbfdf90c`)
- **Git:** 206fb1592d97b1cc6bcdf5b694d5ac07914eb402 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H33 H14 plus equity-curve switch: no new entries while realized equity is below its 30-day average; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 540 | 227.81% | 2.090 | 21.69% | 1.982 | 1.179 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 251 | 7.40% | 1.149 | 19.27% | 0.371 | 0.230 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 250 | 4.41% | 1.089 | 19.76% | 0.252 | 0.145 | 50.72% |

## Returns by calendar year (report only, not a gate)

- is: 2020 40.90%, 2021 192.39%, 2022 -17.61%, 2023 -3.43%
- oos: 2023 0.31%, 2024 19.35%, 2025 -10.29%
- oos_stress: 2023 0.04%, 2024 16.69%, 2025 -10.55%

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 251 | >= 30 | PASS |
| oos_profit_total | 0.074 | > 0.0 | PASS |
| oos_profit_factor | 1.149 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.193 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.044 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.187 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.035 > 0.0
- oos_to_is_sharpe_ratio: 0.195 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00043310566869297044 not > 0.0
- oos_to_is_daily_sharpe_ratio: 0.1871108230796423 not >= 0.3
