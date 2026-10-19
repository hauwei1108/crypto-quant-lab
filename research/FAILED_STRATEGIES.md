# Failed strategies

每個 FAIL 的 run 都會由 `scripts/research.py` 自動追加一筆（失敗 gate、資料期間、紀錄連結）。
人工 / AI 必須補上 **Analysis**：失敗的根本原因，以及結論是 `dead end` 還是 `retry as V<n+1> because ...`。
NOT VERIFIED（執行失敗、缺資料）不列在這裡，只出現在 `RUNS.md`。

## 20261019-094754_EmaTrendV1 — EmaTrendV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H1 baseline rerun: EMA fast/slow cross + EMA200 filter on BTC/ETH 1h, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-094754_EmaTrendV1/summary.md](runs/20261019-094754_EmaTrendV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0448951700516178 not >= 1.1
  - oos_max_drawdown_account: 0.2637192031781697 not <= 0.25
  - oos_stress_fee_profit_total: -0.17136285718 not > 0.0
  - oos_bootstrap_mean_trade_ci_lower: -0.0038400900162521624 not > 0.0
  - oos_to_is_sharpe_ratio: 0.2038738187954526 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: fee-sensitive + weak edge even in IS.** OOS 262 trades (0.36/day), win rate 28.6%, PF 1.045 at 0.10%/side. Raising fees to 0.20%/side costs ≈ 262 × 0.2% ≈ 24 pp and turns +7.3% into −17.1% (PF 0.89). Bootstrap 95% CI of mean trade is [−0.38%, +0.66%], so the OOS edge is indistinguishable from zero.
  - IS was not convincing either: +351% vs market +863%, PF 1.30, p-value 0.14, max DD 32%. OOS/IS Sharpe ratio 0.20 shows the IS result mostly came from the 2020–2021 bull run.
  - Exits are almost all `exit_signal` (258/262 OOS); the 8% stoploss rarely triggers, so drawdown (26.4%) comes from many small cross-down losses during chop, not from single crashes.
  - Per pair OOS: ETH +7.3%, BTC −0.05% at base fee; both negative under stress.
  - **Decision: dead end** for EmaTrendV1 on 1h. Do not run hyperopt on V1 to rescue it: the default-parameter IS edge is not significant (p = 0.14), so tuning would mostly fit noise. A trend idea is only worth retrying as a new version that cuts trade count by ~3× or more (e.g. 4h timeframe, or a regime/ADX filter) so that fees are a small share of the average trade; that is a new hypothesis, not a fix of V1.

## 20261019-122649_TurtleRegimeV1 — TurtleRegimeV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H4 baseline: 4h close above prior 20-day high with close above 50-day EMA, exit on 10-day low, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-122649_TurtleRegimeV1/summary.md](runs/20261019-122649_TurtleRegimeV1/summary.md)
- Failed gates:
  - oos_min_trades: 24 not >= 30
  - oos_bootstrap_mean_trade_ci_lower: -0.012362834776051 not > 0.0
- Analysis (why it failed, what to try or never retry): _pending_

## 20261019-122817_TrendPullbackV1 — TrendPullbackV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H5 baseline: 4h RSI14 pullback below 35 inside uptrend (close and 25d SMA above 50d SMA), exit RSI above 65, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-122817_TrendPullbackV1/summary.md](runs/20261019-122817_TrendPullbackV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0931146435648804 not >= 1.1
  - oos_max_drawdown_account: 0.26400975177030483 not <= 0.25
  - oos_bootstrap_mean_trade_ci_lower: -0.018728718800494745 not > 0.0
- Analysis (why it failed, what to try or never retry): _pending_

## 20261019-123036_TsMomentumV1 — TsMomentumV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H6 baseline: 4h hold while 30-day return positive and close above 50d SMA, exit when momentum negative, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-123036_TsMomentumV1/summary.md](runs/20261019-123036_TsMomentumV1/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.003666048778793466 not > 0.0
- Analysis (why it failed, what to try or never retry): _pending_
