# 20261021-074918_VolumeCapitulationV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** VolumeCapitulationV1 v1.0.0 (`user_data/strategies/VolumeCapitulationV1.py`, sha256 `e7eb77483e81`)
- **Git:** bed9765db93455557015efd4305e054dc2b4054b on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H18 pre-registered, run once: 1h drop of 3 sigma on 3x median volume, buy, exit at 24h mean or 48h; OOS daily-mean CI lower above 0 at 0.2% per side
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 3663 | -24.33% | 0.931 | 54.39% | -0.129 | -1.424 | 279.69% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 2096 | -2.77% | 0.983 | 33.72% | 0.037 | -0.330 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 2096 | -18.19% | 0.884 | 38.76% | -0.376 | -2.373 | 49.94% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 2096 | >= 30 | PASS |
| oos_profit_total | -0.028 | > 0.0 | FAIL |
| oos_profit_factor | 0.983 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.337 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.182 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.002 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_profit_total: -0.027678719160000014 not > 0.0
- oos_profit_factor: 0.9832705902069648 not >= 1.1
- oos_max_drawdown_account: 0.33722313654828423 not <= 0.25
- oos_stress_fee_profit_total: -0.18187690076000002 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0006834831762685695 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
