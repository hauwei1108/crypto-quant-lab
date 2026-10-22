# 20261022-070442_QuickRevertV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** QuickRevertV1 v1.0.0 (`user_data/strategies/QuickRevertV1.py`, sha256 `3f64882dc8f6`)
- **Git:** 9ca1fe0975b1e77772cd2e6d8292d86d0b47e516 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H31 high win rate: 24 pairs 4h, buy RSI(2) under 10 above SMA200, take profit 3%, stop loss 6%, 5 day time stop; net expectancy per trade and daily CI lower bound above 0 after 0.2% stress fees
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 3969 | 8.85% | 1.023 | 23.77% | 0.244 | 0.634 | 272.49% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 1774 | -16.15% | 0.900 | 30.52% | -0.638 | -2.286 | 50.72% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 1745 | -27.38% | 0.828 | 36.60% | -1.164 | -4.004 | 50.72% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 1774 | >= 30 | PASS |
| oos_profit_total | -0.162 | > 0.0 | FAIL |
| oos_profit_factor | 0.900 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.305 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.274 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.001 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | -2.611 | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.004 > 0.0
- oos_to_is_sharpe_ratio: -3.608 >= 0.3

## Failure reasons

- oos_profit_total: -0.161523364 not > 0.0
- oos_profit_factor: 0.9000035034676066 not >= 1.1
- oos_max_drawdown_account: 0.3052291882992435 not <= 0.25
- oos_stress_fee_profit_total: -0.2738038104200001 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.0007344558089104491 not > 0.0
- oos_to_is_daily_sharpe_ratio: -2.6109439851286194 not >= 0.3
