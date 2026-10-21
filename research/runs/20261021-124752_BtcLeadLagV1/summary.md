# 20261021-124752_BtcLeadLagV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** BtcLeadLagV1 v1.0.0 (`user_data/strategies/BtcLeadLagV1.py`, sha256 `89ad39510b13`)
- **Git:** 4a406fc79ca146ecda77b4df98257182edc1de3f on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H21 pre-registered, run once: spot 1h, buy alts lagging a BTC hour of +1.5% or more, exit on catch-up or 6h; OOS daily-mean CI lower above 0 at 0.2% per side
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 3392 | 11.50% | 1.081 | 13.49% | 0.361 | 1.349 | 279.69% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 762 | 2.05% | 1.100 | 4.15% | 0.300 | 0.640 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 762 | -4.16% | 0.818 | 7.97% | -0.567 | -1.344 | 49.94% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 762 | >= 30 | PASS |
| oos_profit_total | 0.020 | > 0.0 | PASS |
| oos_profit_factor | 1.100 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.042 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | -0.042 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.000 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.831 | >= 0.3 | PASS |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.001 > 0.0
- oos_to_is_sharpe_ratio: 0.475 >= 0.3

## Failure reasons

- oos_stress_fee_profit_total: -0.04155697300999999 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.00010420540276164334 not > 0.0
