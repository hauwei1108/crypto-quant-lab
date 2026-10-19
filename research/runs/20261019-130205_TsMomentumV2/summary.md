# 20261019-130205_TsMomentumV2

- **Verdict:** FAIL
- **Run type:** pipeline
- **Strategy:** TsMomentumV2 v1.0.0 (`user_data/strategies/TsMomentumV2.py`, sha256 `1e9697afb18c`)
- **Git:** d44e0d1e6a8c173853fa35f779cfb8378f996ff4 on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H7 hyperopt: IS-tuned mom_window and hysteresis bands keep OOS edge with 30+ trades and bootstrap CI lower bound above 0 (OOS not clean; needs holdout)
- **Pairs / timeframe:** BTC/USDT, ETH/USDT / 4h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |
|---|---|---|---|---|---|---|---|---|
| is_default | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 50 | 1055.17% | 2.453 | 33.25% | 0.221 | 847.76% |
| is_optimized | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 73 | 1126.41% | 1.867 | 37.66% | 0.249 | 847.76% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 35 | 110.46% | 1.943 | 18.02% | 0.202 | 141.03% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 35 | 103.49% | 1.875 | 18.43% | 0.193 | 141.03% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 35 | >= 30 | PASS |
| oos_profit_total | 1.105 | > 0.0 | PASS |
| oos_profit_factor | 1.943 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.180 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 1.035 | > 0.0 | PASS |
| oos_bootstrap_mean_trade_ci_lower | -0.002 | > 0.0 | FAIL |
| oos_to_is_sharpe_ratio | 0.811 | >= 0.3 | PASS |

## Parameters

```json
{
  "strategy_name": "TsMomentumV2",
  "params": {
    "roi": {
      "0": 100
    },
    "stoploss": {
      "stoploss": -0.2
    },
    "trailing": {
      "trailing_stop": false,
      "trailing_stop_positive": null,
      "trailing_stop_positive_offset": 0.0,
      "trailing_only_offset_is_reached": false
    },
    "max_open_trades": {
      "max_open_trades": 2
    },
    "buy": {
      "regime_period": 300,
      "entry_band": 0.04,
      "mom_window": 65
    },
    "sell": {
      "exit_band": 0.04
    }
  },
  "ft_stratparam_v": 1,
  "export_time": "2026-10-19 13:06:52.426965+00:00"
}
```

## Failure reasons

- oos_bootstrap_mean_trade_ci_lower: -0.001596843861326263 not > 0.0
