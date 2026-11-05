# H36 Coverage：Upbit KRW 跨所上架跟進

日期：2026-11-05（雲端沙箱，純資料盤點，**沒有看任何價格報酬**）

## 結論

**NOT VERIFIED，停止，不跑績效。** OOS 未使用（同一段 OOS 仍是 37 次）。

1. **OOS 事件不足**：2023-07-01 到 2025-07-01 只有約 28 個合格事件，低於 7 關的 30 筆門檻；IS 約 23 個。
2. **倖存者偏誤無法排除**：Upbit 公開 API 對已下架的 KRW 市場回 404（例：KRW-LUNA、KRW-LOOM、KRW-XEM），
   所以只能看到「現在還在 Upbit 交易」的幣。方向檔要求幣池含已下架幣，這點做不到。
   下架的幣多半表現差，漏掉會讓做多結果偏高。

| 項目 | 數量 |
|---|---|
| 目前 Upbit KRW 市場 | 300 |
| 排除（BTC、ETH、穩定幣） | 8 |
| Binance 沒有 USDT 交易對 | 88 |
| Binance 上市不滿 30 天（或比 Upbit 晚） | 107 |
| Binance 已先下架 | 3 |
| **合格事件** | **94** |
| 其中 IS（2020-01 到 2023-07） | 23 |
| 其中 OOS（2023-07 到 2025-07） | **28** |
| 其中 holdout（2025-07 到 2026-10） | 36 |
| 2026-10 以後 / 2020 以前 | 6 / 1 |

合格事件逐年：2018 1、2020 7、2021 9、2022 3、2023 7、2024 12、2025 30、2026 25。大部分在 2025 年後，正好落在 holdout。

數字以 `summary.json`、`events.csv` 為準（由 `scripts/upbit_listing_coverage.py` 產生）。

## 方法

- 假說（方向檔 A）：幣已在 Binance 上市滿 30 天，Upbit KRW 第一根 1h K 線完成後下一根 Binance USDT 現貨開盤買進，滿 24 小時賣出。
- Upbit：`/v1/market/all` 取目前 KRW 市場；每個市場用月 → 日 → 1h K 線找第一根。
- Binance：`data.binance.vision` 現貨月 K 線封存（含已下架交易對），取第一天與最後月份。
- 合格事件：Binance 第一天比 Upbit KRW 第一天早 ≥ 30 天，且 Upbit 上架當月 Binance 仍有資料。
- 排除：BTC、ETH（Upbit 開站）與穩定幣（USDC、USDE、USDS、USD1、RLUSD）。
- 期間切法照 `research/splits.json`。

## 其他限制（未處理）

- 只用代號比對 Upbit 與 Binance（例如同代號不同幣、改名換代號沒有人工核對）。
- Upbit 的「第一根 K 線」可能是重新上架或換合約後的新市場，不一定是第一次上 Upbit。
- 先在 BTC 市場、後開 KRW 市場的幣，也算成 KRW 上架事件。

## 要重啟的前提

找到含已下架幣的 Upbit KRW 上架紀錄（例如公告歷史），且 OOS 合格事件 ≥ 30。不改 `splits.json`。
