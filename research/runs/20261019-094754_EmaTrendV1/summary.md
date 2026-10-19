# 20261019-094754_EmaTrendV1

- **Verdict:** FAIL
- **Run type:** pipeline-no-hyperopt
- **Strategy:** EmaTrendV1 v1.0.0 (`user_data/strategies/EmaTrendV1.py`, sha256 `738ee2643c23`)
- **Git:** 95fb8432ae63e4301bdefa1a09d5c08717f512ee on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H1 baseline rerun: EMA fast/slow cross + EMA200 filter on BTC/ETH 1h, default params, OOS PF at least 1.1 at 0.2% per side
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 421 | 350.78% | 1.299 | 32.17% | 0.455 | 862.68% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 262 | 7.26% | 1.045 | 26.37% | 0.093 | 140.66% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 262 | -17.14% | 0.891 | 30.83% | -0.253 | 140.66% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 262 | >= 30 | PASS |
| oos_profit_total | 0.073 | > 0.0 | PASS |
| oos_profit_factor | 1.045 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.264 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.171 | > 0.0 | FAIL |
| oos_bootstrap_mean_trade_ci_lower | -0.004 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.204 | >= 0.3 | FAIL |

## Failure reasons

- oos_profit_factor: 1.0448951700516178 not >= 1.1
- oos_max_drawdown_account: 0.2637192031781697 not <= 0.25
- oos_stress_fee_profit_total: -0.17136285718 not > 0.0
- oos_bootstrap_mean_trade_ci_lower: -0.0038400900162521624 not > 0.0
- oos_to_is_sharpe_ratio: 0.2038738187954526 not >= 0.3
