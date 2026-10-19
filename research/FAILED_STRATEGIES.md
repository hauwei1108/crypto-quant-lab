# Failed strategies

每個 FAIL 的 run 都會由 `scripts/research.py` 自動追加一筆（失敗 gate、資料期間、紀錄連結）。
人工 / AI 必須補上 **Analysis**：失敗的根本原因，以及結論是 `dead end` 還是 `retry as V<n+1> because ...`。
NOT VERIFIED（執行失敗、缺資料）不列在這裡，只出現在 `RUNS.md`。

_目前尚無真實資料的 FAIL 紀錄。_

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
- Analysis (why it failed, what to try or never retry): _pending_
