# Research Memory

Last updated: 2026-10-19

> 規則見 `.claude/skills/research-memory/SKILL.md`。事實必須引用 run_id；沒有 run_id 的都是假說。

## 1. 現況摘要

- EC2 已下載 Binance BTC/USDT、ETH/USDT 1h 與 4h 真實行情（2019-11-01 起）。research-on-ec2 workflow 已能完整跑通（status / sync / download / pipeline → 自動開 run 紀錄 PR）。
- 第一個真實資料結果：EmaTrendV1 預設參數 **FAIL**（`20261019-094754_EmaTrendV1`）。
- BollingerMeanReversionV1、DonchianBreakoutV1 仍只在合成資料上通過契約、lookahead 與 smoke backtest 測試。
- Paper Trading：尚未指定策略（`paper/PAPER_LOCK.json` 為空）。

## 2. 固定研究設定

| 項目 | 值 | 來源 |
|---|---|---|
| 交易所 / 市場 | Binance spot, USDT | `user_data/config.research.json` |
| 標的 | BTC/USDT, ETH/USDT | `research/splits.json` |
| 時間框架 | 1h（另下載 4h 備用） | strategies, `splits.json` |
| In-sample | 2020-01-01 → 2023-07-01 | `splits.json` |
| Out-of-sample | 2023-07-01 → 2025-07-01 | `splits.json` |
| Holdout（保留） | 2025-07-01 → 2026-10-01 | `splits.json` |
| 手續費 | 0.10%/邊（taker，無 BNB 折扣） | `splits.json` |
| 壓力手續費 | 0.20%/邊（近似滑價 + 價差） | `splits.json` |
| 資金配置 | 1000 USDT, max_open_trades 2, stake unlimited | config |
| 驗證門檻 | 見 `validation_gates.json` | |

## 3. 已確認事實（必須引用 run_id）

- EmaTrendV1 v1.0.0（EMA 12/48 交叉 + EMA200 過濾，1h）預設參數在 OOS 2023-07→2025-07 不成立：PF 1.045、0.2%/邊壓力手續費下 −17.1%、平均單筆 bootstrap CI 下界 < 0，OOS/IS Sharpe 比 0.20。交易頻率 0.36 筆/天下，手續費翻倍就吃掉全部優勢。`20261019-094754_EmaTrendV1`
- 同一策略在 IS 2020-01→2023-07 也只有 +351%（大盤 +863%）、p-value 0.14：1h EMA 交叉在 BTC/ETH 上的 IS 優勢本身就不顯著。`20261019-094754_EmaTrendV1`

## 4. 假說佇列

| ID | 假說 | 策略 | 狀態 |
|---|---|---|---|
| H1 | BTC/ETH 1h 的 EMA 快慢線交叉 + EMA200 趨勢過濾，在 0.2%/邊成本下 OOS PF ≥ 1.1 | EmaTrendV1 | **否定**（`20261019-094754_EmaTrendV1`，預設參數 FAIL；不對 V1 跑 hyperopt） |
| H2 | 1h 收盤跌破布林下軌且 RSI 超賣後回歸中軌，扣成本後期望值為正 | BollingerMeanReversionV1 | 待 EC2 執行 |
| H3 | 1h 收盤突破前 N 根高點且量能放大，後續趨勢足以覆蓋成本 | DonchianBreakoutV1 | 待 EC2 執行 |

建議順序：每個策略先跑 `--no-hyperopt`（預設參數基準），再跑完整 pipeline，比較兩者 OOS 差異以判斷過擬合。

## 5. 決策紀錄

- 2026-10-19：建立專案。固定上表的期間與成本。OOS 涵蓋 2023H2–2025H1（含 2024 牛市與盤整），holdout 保留至今未使用。
- 2026-10-19：Hyperopt 只優化 buy/sell 訊號參數，不優化 ROI/stoploss，降低自由度。loss = SharpeHyperOptLossDaily，random_state = 42。
- 2026-10-19：滑價不單獨建模，以 0.2%/邊壓力手續費代替；未來若改 limit 單需重新評估。
- 2026-10-19：EmaTrendV1 判定 dead end，不跑 hyperopt（IS 預設參數 p = 0.14，調參只會擬合雜訊）。趨勢類想法若要重試，須以新版本大幅降低交易頻率（例如 4h 或加 regime 過濾），另立假說。
- 2026-10-19：同一設定先跑過一次 `20261019-094123_EmaTrendV1`（結果相同、FAIL），因 EC2 缺 `etc/artifacts-bucket` 未上傳 S3，紀錄只留在 EC2 `/opt/crypto-quant-lab/results/runs/`，未匯入 repo。正式紀錄以 `20261019-094754_EmaTrendV1` 為準。

## 6. Holdout 使用紀錄

_尚未使用。_

## 7. 方法注意事項

- 每次 hyperopt 都是一次多重檢定；同一想法反覆換 seed/epochs 直到 PASS 屬於 p-hacking，必須全部記錄。
- 1h 兩個標的、OOS 兩年：低頻策略可能交易數 < 30，此時 FAIL 原因是「樣本不足」而非「無效」，需在分析中區分。
- 合成資料 smoke test 會出現極高報酬（資料有漂移），不代表任何事。
