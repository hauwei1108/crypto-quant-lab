# 20261021-124426_FundingSqueezeV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** FundingSqueezeV1 v1.0.0 (`user_data/strategies/FundingSqueezeV1.py`, sha256 `a07c0bd01c16`)
- **Git:** 4a406fc79ca146ecda77b4df98257182edc1de3f on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H20 pre-registered, run once: perps, long when own 3-day funding below 0, short above 0.27%, exit near 0.09%, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- **Market:** futures
- **Pairs / timeframe:** BTC/USDT:USDT, ETH/USDT:USDT, BNB/USDT:USDT, XRP/USDT:USDT, ADA/USDT:USDT, LTC/USDT:USDT, TRX/USDT:USDT, ETC/USDT:USDT, LINK/USDT:USDT, XLM/USDT:USDT, DASH/USDT:USDT, ZEC/USDT:USDT, XTZ/USDT:USDT, ATOM/USDT:USDT, ONT/USDT:USDT, BAT/USDT:USDT, VET/USDT:USDT, NEO/USDT:USDT, QTUM/USDT:USDT, IOST/USDT:USDT / 4h
- **Costs:** fee 0.0005 per side; stress fee 0.0015. Binance USDT-M perpetual taker 0.05% per side, no BNB discount, 1x isolated margin. stress_fee (0.15%/side) adds the same 0.10% slippage + spread allowance as spot. Funding is charged by freqtrade from downloaded funding-rate history.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 1054 | -81.36% | 0.830 | 92.86% | -0.925 | -0.975 | 197.64% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 321 | 26.25% | 1.137 | 39.64% | 0.565 | 0.435 | 52.37% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 321 | 19.83% | 1.105 | 40.20% | 0.468 | 0.338 | 52.37% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 321 | >= 30 | PASS |
| oos_profit_total | 0.263 | > 0.0 | PASS |
| oos_profit_factor | 1.137 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.396 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | 0.198 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.003 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_max_drawdown_account: 0.3963598027869934 not <= 0.25
- oos_bootstrap_daily_mean_ci_lower: -0.0009143769073188056 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
