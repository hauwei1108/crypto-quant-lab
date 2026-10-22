# 20261021-234731_FreqaiReturnV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** FreqaiReturnV1 v1.0.0 (`user_data/strategies/FreqaiReturnV1.py`, sha256 `d83e2fbfac9f`)
- **Git:** 558ada40f16e73d08d1a49e1c967c583aefd8fc3 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H27 FreqAI walk-forward LightGBM 24h return forecast; buy if prediction above 0.6%; daily CI lower bound above 0 after 0.2% stress fees (pre-registered, run once)
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-02-11 12:00:00 → 2023-07-01 00:00:00 | 25273 | -84.29% | 0.937 | 92.43% | -0.525 | -7.141 | 126.21% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 13099 | -47.56% | 0.912 | 59.18% | -0.656 | -9.980 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 13099 | -82.14% | 0.769 | 82.64% | -2.062 | -27.115 | 49.94% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 13099 | >= 30 | PASS |
| oos_profit_total | -0.476 | > 0.0 | FAIL |
| oos_profit_factor | 0.912 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.592 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.821 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.002 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Failure reasons

- oos_profit_total: -0.47562070341999996 not > 0.0
- oos_profit_factor: 0.9121512396607203 not >= 1.1
- oos_max_drawdown_account: 0.5917944016702531 not <= 0.25
- oos_stress_fee_profit_total: -0.8214430871799999 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0019069719179163475 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
