# 20261020-074142_TsMomentumV3

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** TsMomentumV3 v1.0.0 (`user_data/strategies/TsMomentumV3.py`, sha256 `ea9efdaa7c48`)
- **Git:** 8e5f6f56fbdef48abfeb138508aa6d655522581b on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H14: TsMomentumV3 unchanged on the 24-pair spot pool (one slot per pair); more independent entry/exit events lift the daily-mean CI lower bound above 0
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 753 | 393.34% | 2.127 | 23.32% | 2.449 | 1.695 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 427 | 81.73% | 1.961 | 17.41% | 1.612 | 1.479 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 427 | 77.33% | 1.898 | 17.99% | 1.552 | 1.421 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 427 | >= 30 | PASS |
| oos_profit_total | 0.817 | > 0.0 | PASS |
| oos_profit_factor | 1.961 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.174 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.773 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.658 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): PASS

- oos_bootstrap_mean_trade_ci_lower: 0.013 > 0.0
- oos_to_is_sharpe_ratio: 0.872 >= 0.3

## Failure reasons

- oos_bootstrap_daily_mean_ci_lower: -0.00019364301556632762 not > 0.0
