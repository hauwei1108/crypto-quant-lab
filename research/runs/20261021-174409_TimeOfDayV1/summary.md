# 20261021-174409_TimeOfDayV1

- **Verdict:** FAIL
- **Run type:** pipeline
- **Strategy:** TimeOfDayV1 v1.0.0 (`user_data/strategies/TimeOfDayV1.py`, sha256 `cb58aaf6edc0`)
- **Git:** df09db7a663edce5e722333adbc19d22a581cc6a on HEAD (dirty working tree)
- **Freqtrade:** 2026.9 via docker
- **Hypothesis:** H24 pre-registered, run once: spot 1h, hold all 24 pairs in one UTC window picked by IS hyperopt only; OOS daily-mean CI lower above 0 at 0.2% per side
- **Market:** spot
- **Pairs / timeframe:** BTC/USDT, ETH/USDT, BNB/USDT, XRP/USDT, LTC/USDT, TRX/USDT, LINK/USDT, VET/USDT, ADA/USDT, ETC/USDT, ONT/USDT, NEO/USDT, XLM/USDT, ATOM/USDT, FET/USDT, IOST/USDT, QTUM/USDT, XTZ/USDT, KAVA/USDT, WIN/USDT, ALGO/USDT, BAT/USDT, ZEC/USDT, DASH/USDT / 1h
- **Costs:** fee 0.001 per side; stress fee 0.002. Binance spot taker 0.10% per side, no BNB discount. stress_fee (0.20%/side) approximates slippage + spread; no separate slippage model.

## Stages

| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) | Sharpe (Freqtrade) | Market |
|---|---|---|---|---|---|---|---|---|---|
| is_default | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 26082 | -89.71% | 0.812 | 90.23% | -1.305 | -23.810 | 279.69% |
| is_optimized | 20200101-20230701 | 2020-01-01 00:00:00 → 2023-07-01 00:00:00 | 30600 | -68.91% | 0.953 | 81.16% | -0.260 | -6.749 | 279.69% |
| oos | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 17544 | -57.79% | 0.898 | 67.68% | -0.749 | -14.985 | 49.94% |
| oos_stress | 20230701-20250701 | 2023-07-01 00:00:00 → 2025-07-01 00:00:00 | 16780 | -89.81% | 0.724 | 89.97% | -2.393 | -42.516 | 49.94% |

## Validation gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 17544 | >= 30 | PASS |
| oos_profit_total | -0.578 | > 0.0 | FAIL |
| oos_profit_factor | 0.898 | >= 1.1 | FAIL |
| oos_max_drawdown_account | 0.677 | <= 0.25 | FAIL |
| oos_stress_fee_profit_total | -0.898 | > 0.0 | FAIL |
| oos_bootstrap_daily_mean_ci_lower | -0.003 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | None | >= 0.3 | FAIL |

Legacy gates (comparison only, not in the verdict): FAIL

- oos_bootstrap_mean_trade_ci_lower: -0.001 > 0.0
- oos_to_is_sharpe_ratio: n/a >= 0.3

## Parameters

```json
{
  "strategy_name": "TimeOfDayV1",
  "params": {
    "roi": {
      "0": 100
    },
    "stoploss": {
      "stoploss": -0.1
    },
    "trailing": {
      "trailing_stop": false,
      "trailing_stop_positive": null,
      "trailing_stop_positive_offset": 0.0,
      "trailing_only_offset_is_reached": false
    },
    "max_open_trades": {
      "max_open_trades": 24
    },
    "buy": {
      "entry_hour": 19
    },
    "sell": {
      "hold_hours": 12
    }
  },
  "ft_stratparam_v": 1,
  "export_time": "2026-10-21 19:01:51.005829+00:00"
}
```

## Failure reasons

- oos_profit_total: -0.5779362370500001 not > 0.0
- oos_profit_factor: 0.8975286665096599 not >= 1.1
- oos_max_drawdown_account: 0.6768418654104982 not <= 0.25
- oos_stress_fee_profit_total: -0.8980504874 not > 0.0
- oos_bootstrap_daily_mean_ci_lower: -0.002842054579254927 not > 0.0
- oos_to_is_daily_sharpe_ratio: None not >= 0.3
