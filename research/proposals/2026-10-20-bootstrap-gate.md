# 提案：`oos_bootstrap_mean_trade_ci_lower` gate 是否太嚴？

- 狀態：**人類於 2026-10-20 選 A（維持現狀）**。`validation_gates.json` 不變。
- 後續（2026-10-20）：人類改選「先修量尺」，實際做了選項 B（日報酬 block bootstrap、日 Sharpe），見 MEMORY.md 第 5 節。另外，第 2 節假設 Freqtrade Sharpe 以日報酬年化是錯的（它用每筆交易報酬的標準差），表中的推估 t 值不可引用。
- 起因：到目前為止 11 次 OOS run（9 個策略）全部 FAIL。其中 TsMomentum、TurtleRegime、CsMomentum、Donchian 等 4 個策略 7 次 run 只差這一關。
- 問題：這是 gate 量錯了東西（對低勝率、肥右尾的趨勢策略不公平），還是策略真的沒有可證明的優勢？

## 1. 現在的算法

`scripts/research.py` `bootstrap_mean_ci()`：

- 取 OOS 每筆交易的 `profit_ratio`。
- 有放回抽樣 10000 次（seed 42），每次抽 n 筆並算平均。
- 取 2.5% 分位數，必須 > 0。

這等於問：「平均每筆交易的報酬是否顯著大於 0（單尾約 97.5%）」。

## 2. 對照：用其他方式看同一批 run 的顯著性

數字來自 `research/runs/*/run.json` 的 OOS stage。t ≈ Sharpe × √年數 是**推估**：假設 Freqtrade 的 Sharpe 是以日報酬年化，OOS 為 731 天，約 2 年。

| run | OOS 筆數 | 勝率 | 每筆 CI 下界 | Freqtrade p_value | OOS Sharpe | 推估 t |
|---|---|---|---|---|---|---|
| 125154_TsMomentumV2（2 對） | 29 | 41% | **+0.12%** | 0.13 | 0.22 | 0.31 |
| 130205_TsMomentumV2 hyperopt | 35 | 37% | −0.16% | 0.21 | 0.20 | 0.29 |
| 132931_TsMomentumV2（6 對） | 111 | 32% | −0.19% | 0.23 | 0.33 | 0.47 |
| 134013_TurtleRegimeV1（6 對） | 71 | 34% | −0.52% | 0.20 | 0.29 | 0.41 |
| 135640_CsMomentumV1 | 193 | 29% | −0.24% | 0.21 | 0.46 | 0.65 |
| 141343_DonchianBreakoutV1 | 666 | 34% | −0.19% | 0.36 | 0.62 | 0.88 |

Freqtrade 的 `p_value` 沒有一次低於 0.13。我沒有查證它的確切定義，只把它當作旁證。

## 3. 結論：gate 沒有太嚴，反而偏寬

1. **三種指標的結論一致。** 用每筆交易、Freqtrade p_value 或日報酬 Sharpe 來看，都沒有一個 run 接近常用的顯著水準。若改用日報酬，t 要約 2，也就是 2 年 OOS 的 Sharpe 要約 1.4。目前最好的是 0.62。換成日報酬檢定只會更難過，不會更容易。
2. **每筆 bootstrap 其實高估了樣本數。** 6 個交易對高度相關，同一天常同時進出場，但 bootstrap 把每筆交易當成獨立樣本。如果考慮相關性，CI 會更寬。
3. **多重檢定。** 同一段 OOS 已經看了 11 次。即使某一次剛好過關，也要打折看待。這也是 CLAUDE.md 規定升級 Paper 前要用 holdout 的原因。
4. **低勝率不是問題本身。** Bootstrap 對肥右尾分佈的處理沒有偏差。真正的問題是：OOS 只有 2 年，大單出現次數太少，平均值的不確定性大於平均值本身。
5. **另一個 gate 沒有檢查到的事實：** 沒有一個 run 的 OOS 報酬贏過 6 對買入持有（+151.7%）。

## 4. 選項

| 選項 | 內容 | 影響 |
|---|---|---|
| **A. 維持現狀（建議）** | gate 不變。在 MEMORY.md 記錄「per-trade bootstrap 經檢查不是過嚴」 | 研究標準不降。下一步回到找更強的優勢，或結束這條研究線 |
| B. 改成更正確（更嚴）的日報酬檢定 | 以 Freqtrade 的 `daily_profit` 做 moving-block bootstrap（例如 10 天一塊），取代或並列現在的 per-trade 檢定 | 把相關性算進去。既有 run 全部仍是 FAIL（推估） |
| C. 加一個「勝過買入持有」的診斷 | 在 summary 中並列 OOS 報酬、Sharpe 與 6 對等權買入持有的對比，先不當 gate | 讓「能賺但不如持有」一眼可見 |
| D. 放寬 CI 門檻（例如 90%） | 不建議 | 等於為了 PASS 而放寬。在 11 次多重檢定下沒有統計意義 |

B 和 C 都只需改 `scripts/research.py` 並加測試，不會讓任何既有 run 變成 PASS。

## 5. 對研究方向的含意

以 2 年 OOS 的檢定力來說，策略要 OOS Sharpe 約 1.4 以上才可能過關。目前的 long-only 趨勢家族都在 0.2–0.6 之間，與 gate 的設計無關。值得試的方向是報酬來源和「持有加密貨幣」不同的想法，例如：

- 波動率目標的部位縮放：降低回撤以提高 Sharpe，而不是提高報酬。
- 時段或週期效應。

也可以接受「這 6 個交易對上 long-only 的簡單規則贏不了持有」這個結論，停止這條研究線。
