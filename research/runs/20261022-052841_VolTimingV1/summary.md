# 20261022-052841_VolTimingV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** VolTimingV1 v1.0.0 (`user_data/strategies/VolTimingV1.py`, sha256 `fb76a191295e`)
- **Git:** e19000b13b634be5131eb21cc01ca1e0da877c68 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H29 vol timing: hold all 24 pairs only while equal-weight market 7d vol is below its 30d median, flat otherwise, checked daily at 20:00 UTC; daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 2029 | 27.40% | 1.028 | 74.23% | 0.376 | 0.217 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 919 | -36.93% | 0.788 | 52.23% | -0.450 | -2.020 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 919 | -41.56% | 0.758 | 55.03% | -0.555 | -2.335 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 919 | >= 30 | PASS |
| oos_profit_total | -0.369 | > 0.0 | FAIL |
| oos_profit_factor | 0.788 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.522 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.416 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | -1.194 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.015 > 0.0
- oos_to_is_sharpe_ratio: -9.299 >= 0.3

## Failure reasons

- oos_profit_total: -0.36932427210999996 not > 0.0
- oos_profit_factor: 0.7878346644533644 not >= 1.1
- oos_max_drawdown_account: 0.5222951288500146 not <= 0.25
- oos_stress_fee_profit_total: -0.41562021095 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0018487760255217903 not > 0.0
- oos_to_is_daily_sharpe_ratio: -1.1943979017646227 not >= 0.3
