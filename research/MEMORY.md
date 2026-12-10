# Research Memory

Last updated: 2026-12-10

> 規則見 `.claude/skills/research-memory/SKILL.md`。事實必須引用 run_id；沒有 run_id 的都是假說。

## 1. 現況摘要

- EC2 已下載 Binance BTC/USDT、ETH/USDT 1h 與 4h 真實行情（2019-11-01 起）。research-on-ec2 workflow 已能完整跑通（status / sync / download / pipeline → 自動開 run 紀錄 PR）。
- 第一個真實資料結果：EmaTrendV1 預設參數 **FAIL**（`20261019-094754_EmaTrendV1`）。
- 4h 第一輪（H4–H6）全部 FAIL，但 TsMomentumV1 只差 bootstrap gate，TurtleRegimeV1 只是樣本不足（見第 3 節）。
- 擴大到 6 個交易對後，TsMomentumV2、TurtleRegimeV1、CsMomentumV1（強弱輪動）交易數都夠，但都只差 bootstrap gate，OOS 報酬都低於買入持有。下一步跑尚未測過的 1h 均值回歸（H2）與突破（H3）。
- BollingerMeanReversionV1（1h 均值回歸）在真實資料 IS、OOS 都虧損，否定。DonchianBreakoutV1（1h 突破）OOS +37.5%，同樣只差 bootstrap gate。
- 至今 9 個策略全部 FAIL，沒有一個 OOS 跑贏 6 對買入持有（+151.7%）。所有「只差 bootstrap」的策略都是同一形狀：勝率約 1/3、靠少數大單。人類已決定維持 gate 不變（見第 5 節 2026-10-20）。
- 2026-10-20 以每日權益曲線量尺重新打分 12 個 OOS run（`research/RESCORE.md`）：仍全部 FAIL，舊判定全部重現。排名大幅變動：4h 低頻策略升到前段（TsMomentumV2、TurtleRegimeV1），1h Donchian 掉到中段。最接近過關的是 `20261019-134013_TurtleRegimeV1`：只差日均報酬 CI 下界（−2.25 bp/天），日 Sharpe 1.05。
- 2026-10-20 第 2 輪（H10–H12，4h 加波動率縮放、BTC 過濾）三個全部 FAIL，只差日均報酬 CI 下界。最接近的是 `20261020-063657_TurtleRegimeV3`（−1.02 bp/天）；日 Sharpe 最高的是 `20261020-063915_TsMomentumV3`（1.22）。瓶頸是有效樣本數：OOS 只有約 50–90 天有損益入帳，前 5 筆交易佔總獲利 100% 以上。
- 2026-10-20 人類選擇改做期貨多空（1 倍、隔離保證金、仍是 dry-run）。第一個假說 H13 TsMomentumLsV1 FAIL：空頭一側 OOS 虧損，日 Sharpe 0.66，比現貨多頭版還差。
- 2026-10-20 人類選擇擴大幣池（24 個現貨幣）。H14 TsMomentumV3、H15 TurtleRegimeV2 仍只差日均 CI 下界（−1.94、−1.33 bp/天）。日 Sharpe 升到 1.61、1.32，H14 首次贏過買入持有，但獲利集中在 2024 年的幾波 alt 行情，CI 推不過 0。
- 2026-10-20 人類選擇多空中性輪動。H16 CsMomentumLsV1（20 個永續）否定：IS 也沒有優勢，做空最弱的幣兩段都虧。研究線暫停（見第 5 節）。
- 2026-10-20：事先登記的 H17 資金費率利差（FundingCarryLsV1，20 個永續）只跑一次，FAIL：資金費收入是真的（OOS +1.6 bp/天），但被空頭一側的價格虧損抵銷，OOS 日 Sharpe 0.15。
- Paper Trading：尚未指定策略（`paper/PAPER_LOCK.json` 為空）。
- 2026-10-20 起 H14 TsMomentumV3 凍結在 `forward/` 做 dry-run 前向測試（EC2 compose project `cql-forward`，與 `/opt/freqtrade` 分開），目的是累積新的樣本外資料，**不是升級**（見第 5 節）。

- 2026-12-07 前向測試第 46–48 天（前向觀察，不是研究事實；數字與判讀見第 5 節同日）：5 個在跑的 bot 已實現損益都是負的，沒有一個通過 `paper_to_l1` 或 `experiment_l1`。H14、H15 共 28 筆已平倉全部虧損，同期 BTC −41.4%。樣本還不足以判定，小額實盤實驗沒有開始。最終讀數訂在 2027-02-22 的週報。
- 2026-12-10：H38（換成不挑倖存者的 Binance 前 100 大幣池，每週多頭橫截面傾斜）在 IS 否定，OOS 未使用（仍是 37 次）；橫截面家族結案。同日做了逐日盯市重新打分（資訊，不改判定），見第 3 節與 `research/RESCORE_MTM.md`。

## 2. 固定研究設定

| 項目 | 值 | 來源 |
|---|---|---|
| 交易所 / 市場 | Binance spot, USDT | `user_data/config.research.json` |
| 標的 | 現貨 24 個 USDT 交易對（選法見 `splits.json` 的 `pair_selection`）；2026-10-20 H14 前的 run 是 BTC、ETH、BNB、XRP、ADA、LTC，2026-10-19 前只有 BTC、ETH | `research/splits.json` |
| 時間框架 | 1h、4h（依策略 `timeframe`） | strategies, `splits.json` |
| In-sample | 2020-01-01 → 2023-07-01 | `splits.json` |
| Out-of-sample | 2023-07-01 → 2025-07-01 | `splits.json` |
| Holdout（保留） | 2025-07-01 → 2026-10-01 | `splits.json` |
| 手續費 | 0.10%/邊（taker，無 BNB 折扣） | `splits.json` |
| 壓力手續費 | 0.20%/邊（近似滑價 + 價差） | `splits.json` |
| 資金配置 | 1000 USDT, max_open_trades 24（每個交易對一槽，約 1/24），stake unlimited；H14 前為 6，2026-10-19 前為 2；期貨 config 仍為 6 | config |
| 驗證門檻 | 見 `validation_gates.json` | |
| 期貨（`can_short = True` 的策略） | Binance USDT-M 永續，20 個幣（選法見 `splits.json` 的 `futures.pair_selection`；H16 前為 6 個），max_open_trades 12（H16 前為 6），1 倍、隔離保證金；手續費 0.05%/邊（taker），壓力 0.15%/邊；資金費率由 freqtrade 依下載的歷史收取；期間與 gate 和現貨相同 | `splits.json` 的 `futures`、`config.research.futures.json` |

## 3. 已確認事實（必須引用 run_id）

- EmaTrendV1 v1.0.0（EMA 12/48 交叉 + EMA200 過濾，1h）預設參數在 OOS 2023-07→2025-07 不成立：PF 1.045、0.2%/邊壓力手續費下 −17.1%、平均單筆 bootstrap CI 下界 < 0，OOS/IS Sharpe 比 0.20。交易頻率 0.36 筆/天下，手續費翻倍就吃掉全部優勢。`20261019-094754_EmaTrendV1`
- 同一策略在 IS 2020-01→2023-07 也只有 +351%（大盤 +863%）、p-value 0.14：1h EMA 交叉在 BTC/ETH 上的 IS 優勢本身就不顯著。`20261019-094754_EmaTrendV1`

- TurtleRegimeV1 v1.0.0（4h，20 天高點突破 + 50 天 EMA 過濾，10 天低點出場）預設參數 FAIL，但只因樣本太少：OOS 只有 24 筆，PF 1.96，獲利 +71.4%，壓力手續費下 +67.5%，bootstrap CI [−1.2%, +13.6%]。同期買入持有 +141%。`20261019-122649_TurtleRegimeV1`
- TrendPullbackV1 v1.0.0（4h，上升趨勢中 RSI<35 買、>65 賣）IS 就沒有優勢：PF 1.04、+7.3%，同期買入持有 +848%。OOS PF 1.09。`20261019-122817_TrendPullbackV1`
- TsMomentumV1 v1.0.0（4h，30 天報酬>0 且收盤>50 天 SMA 時持有）只差 bootstrap gate：OOS 96 筆，PF 1.70，獲利 +82.8%，壓力手續費下 +66.4%，max DD 22.9%，CI 下界 −0.37%。勝率 24%，靠少數大賺。同期買入持有 +141%。`20261019-123036_TsMomentumV1`
- TsMomentumV2 v1.0.0（V1 加 ±3% 遲滯）只差交易數 gate：OOS 29 筆（門檻 30），PF 2.43，+115.4%，壓力手續費下 +109.6%，max DD 18.5%，bootstrap CI 下界 +0.1%，OOS/IS Sharpe 1.01。遲滯把 OOS 交易從 96 降到 29、勝率從 24% 升到 41%。IS max DD 33.3%。同期買入持有 +141%。`20261019-125154_TsMomentumV2`
- TsMomentumV2 IS hyperopt（200 epochs）選出 mom_window 65、entry_band 0.04、exit_band 0.04：OOS 35 筆，PF 1.94，+110.5%，壓力手續費下 +103.5%，max DD 18.0%，只差 bootstrap（CI 下界 −0.16%）。IS PF 從 2.45 降到 1.87、IS max DD 37.7%。`20261019-130205_TsMomentumV2`
- 6 個交易對（BTC、ETH、BNB、XRP、ADA、LTC，max_open_trades 6）的 OOS 等權買入持有為 +151.7%。TsMomentumV2 預設參數：111 筆，PF 1.62，+81.6%，壓力手續費下 +75.1%，max DD 24.9%，bootstrap 下界 −0.19%，FAIL。`20261019-132931_TsMomentumV2`
- TurtleRegimeV1 預設參數（6 對）：71 筆，PF 2.16，+103.0%，壓力手續費下 +98.6%，max DD 21.6%，bootstrap 下界 −0.52%，FAIL。`20261019-134013_TurtleRegimeV1`
- 4h 多頭趨勢策略的共同模式：PF 高、勝率約 1/3、靠少數大單，每筆報酬分佈太偏，交易數變 3 倍後 bootstrap 下界仍 < 0；OOS 報酬都低於買入持有，回撤較小。alt 與 BTC 高度相關，交易並不獨立。`20261019-132931_TsMomentumV2`、`20261019-134013_TurtleRegimeV1`
- CsMomentumV1 預設參數（6 對輪動）：OOS 193 筆，PF 1.68，+60.9%，壓力手續費下 +51.2%，max DD 18.2%，OOS Sharpe 0.46（目前最高），bootstrap CI [−0.24%, +4.85%]，勝率 29%，FAIL。同期買入持有 +151.7%。`20261019-135640_CsMomentumV1`
- BollingerMeanReversionV1 預設參數（1h，6 對）IS 和 OOS 都虧損：IS −75.8%（PF 0.70，max DD 78%），OOS −21.5%（PF 0.89），壓力手續費下 −41.1%。勝率 55–58%，但虧損單比獲利單大。`20261019-140255_BollingerMeanReversionV1`
- DonchianBreakoutV1 預設參數（1h，6 對）OOS +37.5%（666 筆，PF 1.18，max DD 21.4%，勝率 34%，Sharpe 0.62），壓力手續費下 +10.7%；只差 bootstrap（CI 下界 −0.19%）。IS +146.6%，PF 1.11，max DD 64%。`20261019-141343_DonchianBreakoutV1`
- DonchianBreakoutV2（V1 加波動率縮放，1h，6 對）OOS +45.7%（579 筆，PF 1.34，max DD 9.7%，Sharpe 0.80），壓力手續費下 +23.9%；bootstrap 下界 −0.18%，FAIL。和 V1 比：回撤 21.4% → 9.7%，Sharpe 0.62 → 0.80，per-trade CI 幾乎不變（如預期，部位大小不影響每筆報酬率）。IS max DD 64% → 30%。`20261020-020907_DonchianBreakoutV2`
- 每日權益曲線量尺重新打分（`rescore-20261020-055846`，EC2，commit 728d0a7，12 個 run 都由 result zip 驗 sha256 後重算）：12 個全部 FAIL，`reproduces_original_verdict` 全為 yes。新的顯著性 gate（日均報酬 block bootstrap CI 下界）12 個全部 < 0，區塊 1 / 5 / 20 天敏感度也全部 < 0。最接近的：TsMomentumV2 預設 2 對 −1.89 bp/天（但交易數 29 < 30）、TurtleRegimeV1 6 對 −2.25 bp/天（只差這一項，CI [−2.25, +29.0] bp/天）、DonchianBreakoutV2 −3.12 bp/天、TsMomentumV2 hyperopt −3.35 bp/天。新日 Sharpe 前段：TsMomentumV2 1.19 / 1.12、TurtleRegimeV1 1.05、TsMomentumV2 6 對 1.04、CsMomentumV1 0.99、DonchianBreakoutV2 0.92。新 OOS/IS 日 Sharpe 比除 EmaTrendV1（0.20）與 Bollinger（n/a）外都 ≥ 0.6。`research/RESCORE.md`
- 換量尺後排名變動主要是時間框架效應：Freqtrade Sharpe 低估低頻策略，日 Sharpe 下 4h 策略整體上升（TsMomentumV2 7 → 1、TurtleRegimeV1 6 → 3），1h Donchian 下降（V2 1 → 7、V1 2 → 9）。但平倉日記帳、沒有逐日盯市會讓持倉數週的 4h 策略日 Sharpe 偏高，所以 4h 與 1h 的新排名差距有一部分是量尺偏差（推論，未量化）。`research/RESCORE.md`
- TurtleRegimeV2（V1 + 50% 波動目標縮放）OOS 71 筆，+110.6%，PF 2.59，max DD 20.3%，日 Sharpe 1.10，日均 CI 下界 −1.33 bp/天，FAIL。V1 為 −2.25 bp、1.05。部位中位數 BTC 189、alt 155–190 USDT，縮放在 2023–25 很少生效（推論）。`20261020-063532_TurtleRegimeV2`
- TurtleRegimeV3（V2 + BTC 收盤 > 50 天 SMA 才進場）OOS 67 筆，+113.2%，PF 2.76，max DD 21.4%，日 Sharpe 1.12，CI 下界 −1.02 bp/天，FAIL（舊每筆 gate 會 PASS，+0.1%）。和 V2 差距在雜訊內；BTC 過濾沒有降回撤。`20261020-063657_TurtleRegimeV3`
- TsMomentumV3（TsMomentumV2 + 同樣縮放）OOS 111 筆，+106.7%，PF 2.04，max DD 16.2%，日 Sharpe 1.22（至今最高），CI 下界 −2.43 bp/天，FAIL。和 6 對 V2 比：Sharpe 1.04 → 1.22、DD 24.9% → 16.2%、獲利 +81.6% → +106.7%。`20261020-063915_TsMomentumV3`
- 三個 run 的共同點：731 個 OOS 日只有 46–88 天有已實現損益，前 5 筆交易佔總獲利 107–112%。區塊 1 / 5 / 10 / 20 天的 CI 下界：TurtleV2 −0.44 / −0.78 / −1.33 / −2.03 bp，TurtleV3 −0.21 / −0.68 / −1.02 / −1.98，TsMomV3 −0.00 / −1.74 / −2.43 / −3.68。顯著性受限於約 50–90 個獨立事件，不是規則細節。`20261020-063532_TurtleRegimeV2`、`20261020-063657_TurtleRegimeV3`、`20261020-063915_TsMomentumV3`
- TsMomentumLsV1（USDT-M 永續 1 倍，多空對稱）OOS 244 筆，+42.7%，PF 1.25，max DD 29.9%，日 Sharpe 0.66，日均 CI 下界 −7.57 bp/天，FAIL（DD 和顯著性兩項）。多頭 110 筆 +786 USDT（資金費 −150），空頭 134 筆 −360 USDT（資金費 +33）。IS 空頭也只有 +514 USDT，多頭 +3,070；多頭在 IS 付了 −1,182 USDT 資金費，約佔多頭毛利 28%。`20261020-070520_TsMomentumLsV1`
- 期貨資料（EC2，2026-10-20 下載）：永續合約起點 BTC 2019-11-01、ETH 2019-11-27、XRP 2020-01-06、LTC 2020-01-09、ADA 2020-01-31、BNB 2020-02-10；mark 價多數從 2019-12-23 起。ADA、BNB 在 IS 開頭約 1 到 2 個月沒有資料。
- FundingCarryLsV1（20 個永續，做空 7 天資金費最高 4 個、做多最低 4 個，1 倍）事先登記、只跑一次：OOS 705 筆，+1.75%，PF 1.01，max DD 22.8%，日 Sharpe 0.15（IS 0.71），日均 CI [−6.92, +8.93] bp/天，壓力成本下 −9.6%，FAIL（PF、壓力、CI、OOS/IS 四項）。資金費淨收入 IS +368、OOS +119 USDT（約 +2.9、+1.6 bp/天），空頭一側收 OOS +87；但空頭一側扣掉資金費後的價格損益 IS −515、OOS −165 USDT，付費高的擁擠幣之後仍續漲。有損益的 OOS 天數 454。`20261020-094704_FundingCarryLsV1`
- LowVolLsV1（H19，20 個永續 4h，做多 30 天波動最低 4 個、做空最高 4 個、部位按波動平衡、1 倍）事先登記、只跑一次：OOS 234 筆 +47.8%，PF 1.33，max DD 18.7%，壓力成本下 +44.0%，日 Sharpe 0.78（IS 0.62），只差日均 CI 下界 −2.6 bp/天，FAIL。多空拆開：OOS 多頭 +483（資金費 −53）、空頭 −4.5 USDT；IS 多頭 +1,171、空頭 −548 USDT。前 10 筆佔 OOS 獲利 158%，有損益天數 180。低波動異象的空頭一側在這 20 個幣上不存在，賺的是低波動大型幣的多頭 beta（TRX 一個幣 +343）。`20261021-081139_LowVolLsV1`
- FundingSqueezeV1（H20，20 個永續 4h，自身 3 天資金費 < 0 做多、> 0.27% 做空、回到 0.09% 出場、1 倍）事先登記、只跑一次：IS 1054 筆 −81.4%（max DD 93%，日 Sharpe −0.93）；OOS 321 筆 +26.3%，PF 1.14，max DD 39.6%，壓力成本下 +19.8%，FAIL（DD、CI 下界、OOS/IS）。多空拆開：IS 多頭 +437、空頭 −1,250 USDT（空頭已收 +516 資金費仍虧）；OOS 多頭 +250、空頭 +12。前 10 筆佔 OOS 獲利 169%。資金費極高時做空會被繼續上漲輾過（同 H17 空頭）。`20261021-124426_FundingSqueezeV1`
- BtcLeadLagV1（H21，24 個現貨 1h，BTC 一小時 ≥ +1.5% 而 alt 漲不到一半時買、追上或 6 小時賣、停損 −5%）事先登記、只跑一次：IS 3392 筆 +11.5%（日 Sharpe 0.36）；OOS 762 筆 +2.1%，PF 1.10，max DD 4.2%，日 Sharpe 0.30；壓力成本（0.2%/邊）−4.2%，FAIL（壓力獲利、CI 下界）。每筆毛報酬 IS 0.29%、OOS 0.27%（事先要求 > 0.4%），勝率 51–53%：追趕效應存在且穩定，但比吃單成本薄約 0.1%/筆。`20261021-124752_BtcLeadLagV1`
- CsReversalLsV1（H22，20 個永續 4h，做多 7 天跌最多 4 個、做空漲最多 4 個）事先登記、只跑一次：IS 2,881 筆 −54.4%（日 Sharpe −0.61）；OOS 1,749 筆 +9.1%，PF 1.02，壓力成本 −17.5%，FAIL。多頭（買跌最多）兩段小賺但撐不過壓力成本，空頭 IS −670 USDT。這 20 個永續的多空中性結構第三次敗在空頭（H16、H17、H22）。`20261021-134722_CsReversalLsV1`
- IdioJumpFadeV1（H23，20 個永續 1h，單幣一小時漲跌 ≥ 4% 而 BTC ≤ 0.5% 時反向，回吐一半或 12 小時出場）事先登記、只跑一次：OOS 489 筆 +13.2%，PF 1.15，max DD 6.5%，日 Sharpe 0.95，壓力成本 +4.5%，7 關過 5 關，日均 CI 下界 −0.09 bp/天（幾乎是 0）；但 IS 1,557 筆 −7.8%（日 Sharpe −0.18），OOS/IS 關自動 FAIL。OOS 多空都賺、每筆毛報酬 0.42%；IS 多空都虧、毛報酬 0.05%。前 10 筆佔 OOS 獲利 79%。效果只在 2023–25 較平靜的市場出現。`20261021-135032_IdioJumpFadeV1`
- H30 等權重組合（H14 + H15 + H23，每天再平衡，`scripts/combo.py`，同一段 OOS 第 32 次）7 關全過：OOS 1,190 筆 +55.3%、PF 1.68、max DD 11.6%、日 Sharpe 2.22、壓力成本 +49.1%、日均 CI [+0.42, +13.6] bp/天、OOS/IS 日 Sharpe 比 0.81；CI 下界對區塊長度敏感（1 天 +2.7、5 天 +0.9、20 天 −0.5 bp/天）。H30-spot（H14 + H15）只敗 CI（−0.29 bp/天）。**OOS 日報酬相關 H14~H15 0.001，但月報酬相關 0.78**：平倉日記帳讓每個策略只有 16–45% 的日子有損益，日相關被壓低，分散效果被高估；H23 和兩者的月相關 −0.20、−0.02，是真的低。`research/combos/H30`、`research/combos/H30-spot`
- TimeOfDayV1（H24，24 幣現貨 1h，每天只在 IS hyperopt 選出的 UTC 時段持有全部幣）事先登記、只跑一次（研究機第一次跑完整 pipeline）：hyperopt 選 19:00 UTC 進場、持有 12 小時；即使是 IS 最好的時段 IS 也 −68.9%（日 Sharpe −0.26）；OOS 17,544 筆 −57.8%，PF 0.90，max DD 68%，壓力成本 −89.8%，7 關過 1 關。每筆毛報酬 IS 0.157%、OOS 0.107%，略高於同長度的買入持有漂移（估計約 0.05%、0.03%），但遠低於 0.2% 來回手續費：時段效果小於每天一次來回的成本（同 H21）。`20261021-174409_TimeOfDayV1`
- TurnOfMonthV1（H25，24 幣現貨 4h，每月最後一天到 3 日持有全部幣，不調參）事先登記、只跑一次：IS 1,008 筆 +164%（PF 1.88，日 Sharpe 1.20）；OOS 576 筆 −33.2%，PF 0.62，max DD 45%，24 個月只有 6 個月賺（IS 42 個月 24 個賺），7 關過 1 關。IS 前 3 個月份（2021-10、2021-06、2022-03）佔 IS 獲利 60%：IS 結果是 2021–22 大行情剛好落在月底月初，不是可重複的月初資金流。`20261021-194910_TurnOfMonthV1`
- FreqaiReturnV1（H27，24 幣現貨 1h，FreqAI 走動式 LightGBM：每 30 天用前 90 天重訓、每幣一個模型，預測 24 小時報酬 > 0.6% 買，不調參）事先登記、只跑一次（研究機 image `2026.9_freqai`）：IS（實際 2020-02-11 起）25,273 筆 −84.3%，PF 0.94，日 Sharpe −0.53（買入持有 +126%）；OOS 13,099 筆 −47.6%，PF 0.91，max DD 59%，日 Sharpe −0.66，壓力成本 −82%（買入持有 +50%），7 關過 1 關（交易數）。勝率 53–55% 但虧損單較大；每天約 18–20 筆，預測值高不代表實際 24 小時報酬高過 0.2% 來回成本。每幣 90 天的重疊 24 小時標籤只有約 90 個獨立樣本，模型學到的是雜訊。`20261021-234731_FreqaiReturnV1`
- BreadthThrustV1（H28，24 幣現貨 4h，站上 20 天均線的幣比例 10 天內從 ≤ 25% 衝到 ≥ 75% 時買全部幣，最多 20 天，不調參）事先登記、只跑一次：IS +260%（買入持有 +272%），OOS 768 筆 +52.7%（買入持有 +50.7%），PF 1.40，max DD 22.7%，壓力成本 +43.3%，7 關過 6 關，只敗日均 CI 下界（−8.8 bp/天）。但 OOS 只有 27 次觸發、6 次賺，2024-11-06（美國大選行情）一次佔 OOS 獲利 139%，拿掉就虧；中位數觸發虧 2–4%。等於全市場多頭 beta 加一條肥尾，機制檢查 M2 不過。`20261022-050724_BreadthThrustV1`
- VolTimingV1（H29，24 幣現貨 4h，等權市場 7 天波動低於 30 天中位數時持有全部幣，否則空手，不調參）事先登記、只跑一次：IS +27%（max DD 74%，買入持有 +272%），OOS 919 筆 −36.9%，PF 0.79，max DD 52%（買入持有 +50.7%），7 關過 1 關。低波動時在場剛好碰上崩跌開始（IS 215 筆、OOS 91 筆打到 −20% 停損），大漲段都伴隨高波動、規則反而空手：加密貨幣的高波動是雙向的，股市的波動擇時不適用。`20261022-052841_VolTimingV1`
- QuickRevertV1（H31，24 幣現貨 4h，收盤 > SMA200 且 RSI(2) < 10 買，+3% 停利、−6% 停損、5 天，不調參）事先登記、只跑一次：打平勝率 67.3%；IS 3,969 筆勝率 68.0%、每筆 +0.07%（+8.9%，買入持有 +272%）；OOS 1,774 筆勝率 64.9%、每筆 −0.22%（壓力 −0.42%），−16.2%，PF 0.90，max DD 30.5%，7 關過 1 關。使用者判準：勝率、期望值、回撤、連敗（21 連敗）、月度（10/24）都不過，只有最差單日 −4.9% 過（同一天最多 22 筆停損）。勝率高但不夠高：IS 到 OOS 掉 3 個百分點就由正轉負。`20261022-070442_QuickRevertV1`
- VolumeCapitulationV1（H18，24 幣現貨 1h，爆量急跌後買、回到 24h 均價或 48h 出場）事先登記、只跑一次：IS 3,663 筆 −24.3%（日 Sharpe −0.13，max DD 54%）；OOS 2,096 筆 −2.8%，PF 0.98，max DD 33.7%，日 Sharpe 0.04，壓力成本下 −18.2%，7 個 gate 中 6 個 FAIL。勝率 65%，平均獲利 +1.19、平均虧損 −2.26 USDT；跌破 −8% 的單 IS 781 筆 −3,065、OOS 303 筆 −1,304 USDT。進場集中在全市場崩跌日（OOS 2025-02-03 47 筆、2024-08-05 42 筆）。和 H2 同形狀：加量能條件與時間停損沒有改變結果。`20261021-074918_VolumeCapitulationV1`
- 改用 4h 後，三個策略的手續費都不再是主因：壓力費用只讓 OOS 報酬少 4 到 16 個百分點，EmaTrendV1 是 24 個百分點。`20261019-122649_TurtleRegimeV1`、`20261019-123036_TsMomentumV1`
- H38（事先登記、第 0 與第 1 段各只跑一次，只用 IS）：Binance 官方封存站列得到 794 個 USDT 現貨交易對，排除穩定幣、包裝幣、槓桿代幣後 712 個，其中 166 個是 2023-06 以前就上市、之後結束的（含 LUNA、FTT、SRM、EOS）。每週一依前 30 天成交額取前 100 名（181 週，幣池 74 到 100 個），只做多、等權重持有 1/5。對幣池等權重的平均週超額（0.2%/邊 × 換手）與 99% 下界：28 天動能 +0.205% / −0.762%、7 天動能 +0.199% / −0.831%、7 天跌最多 −0.828% / −1.583%、30 天低波動 −0.034% / −0.970%。兩個動能格前半（2020-01 到 2021-09）+0.810%、+0.973%，後半 −0.407%、−0.584%。沒有一格過。`research/studies/h38-coverage/`、`research/studies/h38-stage1/`
- 逐日盯市重新打分（2026-12-10，事先登記 `research/proposals/2026-12-10-mtm-rescore.md`；**資訊，不改任何判定**）：持倉每天 00:00 UTC 用 Binance 封存站 1h K 線估值。36 個 run 自我檢查全過；IS 加 OOS 137,959 筆交易裡，跨午夜卻沒盯到的 40 筆。`research/RESCORE_MTM.md`
  - H14 `20261020-074142_TsMomentumV3`：OOS 日 Sharpe 1.61 → 0.99，日均 CI 下界 −1.94 → −6.69 bp/天，最大回撤 17.4% → 38.2%，有損益天數 208 → 706。H15 `20261020-074339_TurtleRegimeV2`：1.32 → 1.00，−1.33 → −5.97，15.2% → 29.9%，117 → 700。兩個的盯市讀數都多敗最大回撤一關（門檻 25%）。
  - 盯市讀數 36 個裡 35 個 FAIL。唯一讀數 PASS 的是 H19 `20261021-081139_LowVolLsV1`（日均 CI 下界 −2.64 → +0.72 bp/天，區塊 1 天時 −0.20；回撤 18.7% → 8.8%）；它登記時的機制檢查已否定（獲利是多頭 beta），依登記只記錄。
  - H30 的 PASS 在盯市下不成立：日均 CI 下界 +0.42 → −3.69 bp/天，日 Sharpe 2.22 → 1.12，回撤 11.6% → 21.3%。H14 與 H15 日相關 0.001 → 0.940；H14 與 H23 月相關 −0.231 → +0.817（主要來自 2024-11 一個月）。`research/mtm/combos.json`
  - 6 對以下的 4h run 盯市後日 Sharpe 持平或上升（`20261019-134013_TurtleRegimeV1` 1.05 → 1.19），但回撤一樣變大（21.6% → 35.0%）；「盯市會讓 4h 策略 Sharpe 下降」只對 24 幣的 run 成立。

## 4. 假說佇列

| ID | 假說 | 策略 | 狀態 |
|---|---|---|---|
| H1 | BTC/ETH 1h 的 EMA 快慢線交叉 + EMA200 趨勢過濾，在 0.2%/邊成本下 OOS PF ≥ 1.1 | EmaTrendV1 | **否定**（`20261019-094754_EmaTrendV1`，預設參數 FAIL；不對 V1 跑 hyperopt） |
| H2 | 1h 收盤跌破布林下軌且 RSI 超賣後回歸中軌，扣成本後期望值為正 | BollingerMeanReversionV1 | **否定**（`20261019-140255_BollingerMeanReversionV1`，IS −75.8%、OOS −21.5%） |
| H3 | 1h 收盤突破前 N 根高點且量能放大，後續趨勢足以覆蓋成本 | DonchianBreakoutV1 | **FAIL**：666 筆，只差 bootstrap（`20261019-141343_DonchianBreakoutV1`，下界 −0.19%）；不依 OOS 調參 |
| H4 | 4h 收盤突破前 20 天高點且價格在約 50 天 EMA 之上，以 10 天低點出場；交易少、單筆大，0.2%/邊成本下 OOS PF ≥ 1.1 | TurtleRegimeV1 | **FAIL**：6 對 71 筆仍差 bootstrap（`20261019-134013_TurtleRegimeV1`，下界 −0.52%）；不調參 |
| H5 | 4h 上升趨勢中（收盤 > 50 天 SMA 且 25 天 SMA > 50 天 SMA）RSI(14) < 35 的回檔，回升到 RSI 65 的機率足以覆蓋成本 | TrendPullbackV1 | **否定**（`20261019-122817_TrendPullbackV1`，IS 無優勢） |
| H6 | 4h 時間序列動能：30 天報酬 > 0 且價格 > 50 天 SMA 時持有、動能轉負出場，在 0.2%/邊成本下 OOS PF ≥ 1.1 且回撤小於買入持有 | TsMomentumV1 | **FAIL：只差 bootstrap**（`20261019-123036_TsMomentumV1`，CI 下界 −0.37%）；值得做 V2（加遲滯） |
| H7 | TsMomentum 加進出場遲滯（30 天報酬 > +3% 才進場、< −3% 才出場），減少 0 附近反覆進出，使 OOS 平均單筆 bootstrap CI 下界 > 0（0.2%/邊成本） | TsMomentumV2 | **否定**：2 對預設差 1 筆、hyperopt 差 bootstrap；6 對 111 筆仍差 bootstrap（`20261019-132931_TsMomentumV2`）。系列停止 |
| H8 | 6 個交易對之間的相對強弱輪動（4h）：BTC 在約 50 天 SMA 之上時，只持有 30 天報酬排名前 2 的幣，排名掉出前 4 或動能轉負就出場；報酬來源是幣之間的強弱差而非大盤方向，OOS 平均單筆 bootstrap CI 下界 > 0（0.2%/邊成本） | CsMomentumV1 | **FAIL**：193 筆，只差 bootstrap（`20261019-135640_CsMomentumV1`，下界 −0.24%）；不調參 |
| H9 | DonchianBreakoutV1 的進出場不變，部位依 14 天實現波動縮放到 50% 年化波動目標（上限一個等權槽位），實現波動 > 100% 時不進場；提高 OOS 風險調整後報酬，且平均單筆 bootstrap CI 下界 > 0（0.2%/邊成本） | DonchianBreakoutV2 | **FAIL**：只差 bootstrap（`20261020-020907_DonchianBreakoutV2`，下界 −0.18%，與 V1 幾乎相同）；回撤減半、Sharpe 0.62 → 0.80 |
| H10 | TurtleRegimeV1 的進出場不變，部位依 14 天實現波動（4h log 報酬）縮放到 50% 年化波動目標（上限一個等權槽位）；在每日權益曲線量尺下提高 OOS 日 Sharpe，使日均報酬 block bootstrap CI 下界 > 0（0.2%/邊成本） | TurtleRegimeV2 | **FAIL**：只差日均 CI（`20261020-063532_TurtleRegimeV2`，−1.33 bp/天）；不調參 |
| H11 | H10 再加 BTC 市場狀態過濾：BTC/USDT 收盤在約 50 天 SMA（4h 300 根）之上才新進場，出場不變；去掉逆大盤的 alt 突破，使日均報酬 CI 下界 > 0 | TurtleRegimeV3 | **FAIL**：只差日均 CI（`20261020-063657_TurtleRegimeV3`，−1.02 bp/天）；TurtleRegime 系列停止 |
| H12 | TsMomentumV2 的進出場不變，加上與 H10 相同的波動率縮放；使日均報酬 CI 下界 > 0 | TsMomentumV3 | **FAIL**：只差日均 CI（`20261020-063915_TsMomentumV3`，−2.43 bp/天，日 Sharpe 1.22）；TsMomentum 系列停止 |
| H13 | TsMomentumV3 的多頭規則加上鏡像空頭（30 天報酬 < −3% 且收盤 < 約 50 天 SMA 做空，回到 > +3% 回補），USDT-M 永續 1 倍、同樣波動率縮放；空頭期增加獨立的損益事件，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率） | TsMomentumLsV1 | **否定**：空頭一側 OOS 虧損，DD 29.9% 也超過門檻（`20261020-070520_TsMomentumLsV1`，CI 下界 −7.57 bp/天） |
| H14 | TsMomentumV3 規則與參數不變（預設、不跑 hyperopt），幣池從 6 個擴大到 24 個（每對一槽）；獨立的進出場事件變多，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本） | TsMomentumV3 | **FAIL**：只差日均 CI（`20261020-074142_TsMomentumV3`，−1.94 bp/天，日 Sharpe 1.61，OOS +81.7% 首次贏過幣池買入持有 +50.7%） |
| H15 | TurtleRegimeV2 規則與參數不變（預設、不跑 hyperopt），同 H14 的 24 個幣池；對照 H14，區分「幣池」與「訊號家族」的效果 | TurtleRegimeV2 | **FAIL**：只差日均 CI（`20261020-074339_TurtleRegimeV2`，−1.33 bp/天，和 6 對時相同；日 Sharpe 1.32） |
| H16 | 20 個永續合約上的多空中性橫截面動能：每天 00:00 UTC 依 30 天報酬排名，做多前 4、做空後 4（排名掉出前 6 才出場），等額部位、1 倍；報酬來自幣之間的強弱差，不集中在少數大盤行情，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率） | CsMomentumLsV1 | **否定**：IS、OOS 都沒有優勢，空頭一側兩段都虧（`20261020-081355_CsMomentumLsV1`，OOS −5.1%，7 個 gate 中 6 個 FAIL） |
| H17 | 20 個永續合約上的資金費率利差：每天 00:00 UTC 依過去 7 天已結算資金費率總和排名，做空付費最高 4 個、做多最低 4 個（掉出第 6 或跑到中位數另一邊出場），其餘結構同 H16；報酬來自槓桿多頭付的資金費，不是價格方向，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率）。事先登記：`research/proposals/2026-10-20-h17-funding-carry.md` | FundingCarryLsV1 | **FAIL**（事先登記、只跑一次）：資金費淨收入為正、量級如預期（OOS +1.6 bp/天），但空頭一側價格虧損吃掉它；OOS +1.75%，PF 1.01，日均 CI 下界 −6.92 bp/天（`20261020-094704_FundingCarryLsV1`）。這條線停止 |
| H18 | 24 個現貨幣 1h：一小時報酬 ≤ −3 × 前 30 天每小時標準差且成交量 ≥ 3 × 前 30 天中位數時買進，回到 24 小時均價或滿 48 小時賣出、停損 −10%；強迫賣壓後提供流動性的報酬，持倉以小時計，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記：`research/proposals/2026-10-21-h18-h19.md` | VolumeCapitulationV1 | **否定**（事先登記、只跑一次）：IS、OOS 都沒有優勢；勝率 65%，但平均虧損約是平均獲利 2 倍，停損單吃掉反彈的錢（`20261021-074918_VolumeCapitulationV1`，OOS −2.8%，日 Sharpe 0.04，IS −24.3%） |
| H19 | 20 個永續 4h：每天 00:00 UTC 依 30 天實現波動排名，做多最低 4 個、做空最高 4 個（掉出第 6 出場），部位按 `min(1, 中位數波動 ÷ 自身波動)` 平衡、1 倍；低風險異象，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率）。事先登記同上 | LowVolLsV1 | **FAIL**（事先登記、只跑一次）：7 個 gate 過 6 個，只差日均 CI 下界（−2.6 bp/天）；但機制不成立：獲利全來自多頭低波動幣（OOS +483 USDT），做空高波動幣 OOS −4.5、IS −548 USDT，等於淨多頭 beta（`20261021-081139_LowVolLsV1`） |
| H20 | 20 個永續 4h：單一幣過去 3 天資金費率總和 < 0 做多、> 0.27% 做空，回到 0.09% 出場，1 倍；擁擠一方平倉的報酬，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率）。事先登記：`research/proposals/2026-10-21-h20-h21.md` | FundingSqueezeV1 | **FAIL**（事先登記、只跑一次）：IS −81%、OOS +26% 但 DD 40%；做空資金費極高的幣 IS −1,250 USDT，機制不成立（`20261021-124426_FundingSqueezeV1`） |
| H21 | 24 個現貨幣 1h：BTC 一小時漲 ≥ 1.5% 而 alt 漲不到一半時買 alt，6 小時報酬追上 BTC 或滿 6 小時賣出、停損 −5%；資訊擴散延遲，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記同上 | BtcLeadLagV1 | **FAIL**（事先登記、只跑一次）：IS、OOS 都小賺（+11.5%、+2.1%），但每筆毛報酬 0.27% 不到 0.4%，0.2%/邊壓力成本下 −4.2%；效應真但太薄（`20261021-124752_BtcLeadLagV1`） |
| H22 | 20 個永續 4h：每天 00:00 UTC 依 7 天報酬排名，做多跌最多 4 個、做空漲最多 4 個（掉出第 6 出場），等額、1 倍；短期反轉（流動性提供）的報酬，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率）。事先登記：`research/proposals/2026-10-21-h22-h23.md` | CsReversalLsV1 | **FAIL**（事先登記、只跑一次）：IS −54%、OOS +9% 但壓力成本 −17%；空頭（空 7 天漲最多）IS −670 USDT（`20261021-134722_CsReversalLsV1`） |
| H23 | 20 個永續 1h：單幣一小時漲跌 ≥ 4% 而 BTC 同一小時 ≤ 0.5% 時反向進場（暴漲空、暴跌多），回到跳動 K 線中點或滿 12 小時出場、停損 −8%、1 倍；單幣事件的部分回吐，使日均報酬 CI 下界 > 0（0.15%/邊壓力成本，含資金費率）。事先登記同上 | IdioJumpFadeV1 | **FAIL**（事先登記、只跑一次）：OOS 7 關過 5 關（+13%、DD 6.5%、日 Sharpe 0.95，CI 下界 −0.09 bp/天），但 IS −7.8%、OOS/IS 關 FAIL，效果不成立（`20261021-135032_IdioJumpFadeV1`） |
| H24 | 24 個現貨幣 1h：每天只在 IS hyperopt 選出的固定 UTC 時段（進場小時 0–23、持有 1–12 小時）持有全部幣，停損 −10%；日內時段漂移，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記：`research/proposals/2026-10-21-h24-h25.md` | TimeOfDayV1 | **FAIL**：IS hyperopt 最好的時段（19:00 UTC、12 小時）IS 也 −69%；OOS −58%，時段效果約 0.05–0.1%/天，付不起 0.2% 來回（`20261021-174409_TimeOfDayV1`） |
| H25 | 24 個現貨幣 4h：每月最後一天 00:00 UTC 買進全部幣、4 日 00:00 UTC 賣出，停損 −15%，不調參；月底月初資金流的漂移，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記同上 | TurnOfMonthV1 | **FAIL**：IS +164% 但 OOS −33%，24 個月 6 個月賺；IS 獲利 60% 集中在 3 個月（`20261021-194910_TurnOfMonthV1`） |
| H27 | 24 個現貨幣 1h，FreqAI：每 30 天用前 90 天資料重訓一個小 LightGBM（每幣一個），用報酬、波動、RSI、離均線、相對量（6/24/72 根，1h 與 4h，加 BTC、ETH）預測 24 小時報酬；預測 > 0.6% 買、< 0 或滿 24 小時賣、停損 −10%，不調參；把單獨失敗的訊號交給每月重訓的模型組合，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。研究機 image `2026.9_freqai`，`pipeline --no-hyperopt` 只跑一次。事先登記：`research/proposals/2026-10-21-h27-freqai.md` | FreqaiReturnV1 | **FAIL**（事先登記、只跑一次）：IS −84%、OOS −48%（PF 0.91、DD 59%），7 關過 1 關；勝率 53–55% 但每天約 18 筆，付不起成本，預測 > 0.6% 實際兌現不到（`20261021-234731_FreqaiReturnV1`） |
| H28 | 24 個現貨幣 4h：站上自己 20 天均線的幣比例在 10 天內從 ≤ 25% 衝到 ≥ 75% 時買進全部幣，廣度 < 50% 或滿 20 天賣出、停損 −20%，不調參；廣度爆發標記全市場上漲起點，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記：`research/proposals/2026-10-22-h28-h29.md` | BreadthThrustV1 | **FAIL**（7 關過 6，只敗日均 CI；但 OOS 獲利全靠 2024-11 一次觸發，佔 139%，機制 M2 不過，不提議模擬）（`20261022-050724_BreadthThrustV1`） |
| H29 | 24 個現貨幣 4h：等權市場 7 天波動低於自己 30 天中位數時持有全部幣，高於時空手（每天 20:00 UTC 檢查）、停損 −20%，不調參；高波動期報酬差、回撤大，避開它使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記同上 | VolTimingV1 | **FAIL**：OOS −37%（買入持有 +51%），低波動時在場碰上崩跌、高波動大漲時空手（`20261022-052841_VolTimingV1`） |
| H30 | 固定三個 run 的等權重日報酬組合（每天再平衡）：H14 `20261020-074142_TsMomentumV3`、H15 `20261020-074339_TurtleRegimeV2`、H23 `20261021-135032_IdioJumpFadeV1`；三者邏輯不同、日報酬相關性低，組合使 OOS 日均報酬 CI 下界 > 0（7 關照舊，改用組合曲線算）。成員是看過 OOS 才挑的（選擇偏誤）。附帶 H30-spot（只用 H14 + H15）。事先登記：`research/proposals/2026-10-22-h30-combo.md`，`scripts/combo.py` 只跑一次 | （組合，無新策略） | **PASS（登記規則下，邊緣）**：OOS +55%、PF 1.68、DD 11.6%、日 Sharpe 2.22，日均 CI 下界 +0.42 bp/天（區塊 20 天 −0.52 bp）；但成員是看過 OOS 才挑的，且日相關近 0 有一部分是平倉日記帳的假象（H14~H15 月相關 0.78）。H30-spot（H14 + H15）**FAIL**，只敗 CI（−0.29 bp/天）。不提議 holdout（`research/combos/H30`、`research/combos/H30-spot`） |
| H31 | 24 個現貨幣 4h：收盤 > 200 根 SMA 且 RSI(2) < 10 時買，+3% 停利、−6% 停損、滿 5 天出場，不調參；高勝率（打平約 69%）的小賺多次，使每筆淨期望值 > 0 且日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。另列勝率、每筆期望值、單日最大虧損、連敗、月度判準。事先登記：`research/proposals/2026-10-22-h31-quick-revert.md` | QuickRevertV1 | **FAIL**：OOS 勝率 64.9% 低於打平 67.3%，每筆 −0.22%，−16%，DD 31%，21 連敗（`20261022-070442_QuickRevertV1`） |
| H32 | 跨交易所價差：Coinbase BTC-USD 對 Binance BTC/USDT（以 USDT-USD 換算）的每日價差，對前 90 天中位數與 MAD 標準化，|z| ≥ 2 為極端值；第一段只在 IS 量測 {溢價, 折價} × {1, 3, 7 天} 的 24 幣籃子超額報酬（0.2%/邊壓力成本，99% 單邊 CI），沒有格子過就停、不碰 OOS；有才做 `CoinbasePremiumV1` 跑一次 OOS 7 關。事先登記：`research/proposals/2026-11-04-h32-coinbase-premium.md` | CoinbasePremiumV1 | **IS 否定**（第一段，`research/studies/h32-stage1/`）：6 格都沒過 99% 下界，OOS 未使用；不做 V2 |
| H33 | H14（TsMomentumV3 預設、24 幣）加權益曲線開關：已實現權益低於自己 30 天平均時不開新倉，其餘不變；避開連虧期，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記：`research/proposals/2026-11-04-h33-h35.md` | TsMomentumEqV1 | **FAIL**（`20261104-092205_TsMomentumEqV1`）：只差日均 CI 與 Sharpe 比；OOS +7.4%（H14 +81.7%），開關擋掉的多是新趨勢初段，不做 V2 |
| H34 | 24 個現貨幣 1h：最低價比開盤低 ≥ 3% 且下影線 ≥ 高低差 60% 的 K 線，下一根買、持有 12 小時、停損 −20%；盤中被吸收的強迫賣壓之後的反彈，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。事先登記：`research/proposals/2026-11-04-h33-h35.md` | WickReboundV1 | **FAIL，但無效測試**：`use_exit_signal = False` 使 12 小時出場從未觸發，實際跑成「插針後買入持有、−20% 停損」（IS +637%、OOS +26%、DD 30%、CI 下界 −0.07%/日）；H34 本身 NOT VERIFIED（`20261104-123316_WickReboundV1`） |；修正版 WickReboundV2（同一段 OOS 第 37 次）**FAIL**：12 小時出場確實觸發，IS −36%（2020–2022 每年虧）、OOS +18%（壓力 +9.6%）、DD 16%，7 關過 5 關，敗在日均 CI 下界 −0.74 bp/日與 IS Sharpe 為負（`20261105-012841_WickReboundV2`）
| H35 | H14 進出場不變，FreqAI LightGBM（每 30 天用前 180 天重訓）預測 9 天報酬 > 0.4% 才放行進場；模型只否決不加單，使日均報酬 CI 下界 > 0（0.2%/邊壓力成本）。FreqAI 方向最後一次。事先登記：`research/proposals/2026-11-04-h33-h35.md` | TsMomentumMlV1 | **FAIL**（`20261104-092645_TsMomentumMlV1`）：只差日均 CI（−1.94 bp/天，和 H14 相同）；OOS +31.8%、回撤 9.4%，效果等於縮小部位；FreqAI 方向結案 |
| H36 | Upbit KRW 跨所上架跟進：幣已在 Binance 上市滿 30 天，Upbit KRW 第一根 1h K 線完成後下一根 Binance USDT 現貨開盤買、滿 24 小時賣，不停損、不調參；Upbit 新買盤帶來短期漂移。來源：2026-11-05 Threads 方向檔 A（作者自己延伸，不是 Threads 上的回測） | （未寫策略） | **Coverage 停止，NOT VERIFIED**（`research/studies/h36-upbit-coverage/`）：合格事件 OOS 只有約 28 個（< 30 筆門檻）、IS 約 23 個；Upbit 已下架的 KRW 市場 API 回 404，幣池無法含下架幣（倖存者偏誤）。沒看任何報酬，OOS 未使用 |
| H37 | 代幣解鎖事件：DefiLlama 解鎖資料集裡團隊或投資人的一次性解鎖（≥ 1% 最大供給量），在 Binance 永續做空該代幣、同時做多等額 BTC（1 倍）；第一段只在 IS 量測 4 格（解鎖前 30、14、7 天到解鎖日，以及解鎖後 7 天）的淨報酬（0.15%/邊 × 4 邊，含資金費，99% 單邊 CI，且要贏過同代幣的無條件平均），沒有格子過就停、不碰 OOS；有才另外登記 `UnlockShortV1`。事先登記：`research/proposals/2026-11-11-h37-token-unlock.md` | UnlockShortV1（未建） | **IS 否定**（`research/studies/h37-stage1/`）：4 格平均淨報酬全為負（前 30 天 −12.4%、下界 −63.5%），勝率 54–68% 但少數幾筆被軋空虧掉全部；停止，OOS 未使用 |
| H38 | 換幣池的選法：Binance 現貨 USDT、官方封存站含已下架交易對，每週一依前 30 天成交額取前 100 名（上市滿 60 天）；只做多、等權重持有 1/5（28 天動能最高、7 天動能最高、7 天跌最多、30 天波動最低 4 格），對幣池等權重的每週超額扣 0.2%/邊 × 換手後 99% 下界 > 0、成本加倍仍為正、前後兩半都為正。第 0 段只盤點檔名，第 1 段只用 IS，沒有格子過就停、不碰 OOS。事先登記：`research/proposals/2026-12-10-h38-broad-universe.md` | （未寫策略） | **IS 否定**（`research/studies/h38-stage1/`）：4 格都沒過，動能的超額只在 2020–21，後半為負；OOS 未使用；橫截面家族（H8、H16、H19、H22、H38）結案 |

建議順序：每個策略先跑 `--no-hyperopt`（預設參數基準），再跑完整 pipeline，比較兩者 OOS 差異以判斷過擬合。

## 5. 決策紀錄

- 2026-10-19：建立專案。固定上表的期間與成本。OOS 涵蓋 2023H2–2025H1（含 2024 牛市與盤整），holdout 保留至今未使用。
- 2026-10-19：Hyperopt 只優化 buy/sell 訊號參數，不優化 ROI/stoploss，降低自由度。loss = SharpeHyperOptLossDaily，random_state = 42。
- 2026-10-19：滑價不單獨建模，以 0.2%/邊壓力手續費代替；未來若改 limit 單需重新評估。
- 2026-10-19：EmaTrendV1 判定 dead end，不跑 hyperopt（IS 預設參數 p = 0.14，調參只會擬合雜訊）。趨勢類想法若要重試，須以新版本大幅降低交易頻率（例如 4h 或加 regime 過濾），另立假說。
- 2026-10-19：同一設定先跑過一次 `20261019-094123_EmaTrendV1`（結果相同、FAIL），因 EC2 缺 `etc/artifacts-bucket` 未上傳 S3，紀錄只留在 EC2 `/opt/crypto-quant-lab/results/runs/`，未匯入 repo。正式紀錄以 `20261019-094754_EmaTrendV1` 為準。

- 2026-10-19：開放 4h 時間框架（資料已下載）。H4–H6 都是 4h、交易頻率目標比 EmaTrendV1 低 3 倍以上，回應 EmaTrendV1 被手續費吃掉的失敗原因。市場狀態過濾用同一時間框架的長均線（4h 300 根 ≈ 50 天），不用 informative pair（測試尚未涵蓋）。社群調查摘要見 `research/COMMUNITY_NOTES.md`。三個策略都是自行實作，未複製第三方程式碼。

- 2026-10-19：H4–H6 第一輪結果出來後（見第 3 節），下一步以 TsMomentum V2（出場加遲滯，減少動能在 0 附近的反覆進出）為優先。這個改動是看過 OOS 結果後才設計的，所以 V2 的 OOS 已經不算乾淨的檢驗：若 V2 PASS，要提議升級 Paper 前必須用 holdout 確認。TurtleRegime 不調參，等更多樣本（加交易對或延長資料需人類決定）。TrendPullback 放棄。
- 2026-10-19：這三個 run 的 run.json 都標 `dirty working tree`。EC2 checkout 在 self-update 時已把舊的本機修改 stash，追蹤中的檔案應該是乾淨的，推測是有未追蹤檔案；策略檔 sha256 都有記錄，結果可重現。原因待查。

- 2026-10-19：TsMomentumV2 預設參數只差 1 筆交易（29/30）。不縮小遲滯帶去湊交易數（那是依 OOS 調參），也不放寬 `oos_min_trades`。下一步：只在 IS 跑 hyperopt（mom_window、entry_band、exit_band，SharpeHyperOptLossDaily，random_state 42），再看同一段 OOS。這是 TsMomentum 系列第 1 次 hyperopt，計入多重檢定；即使 PASS，提議升級 Paper 前仍須 holdout 確認。
- 2026-10-19：TsMomentumV2 hyperopt 後仍 FAIL（只差 bootstrap）。停止對 V2 調參（再換 seed/epochs/loss 屬 p-hacking）。TsMomentum 系列至今共 3 次 OOS 檢驗（V1、V2 預設、V2 hyperopt）。要得到可信答案需要更多獨立交易，例如增加交易對；這會改動 `splits.json` 的 pairs，需人類同意。
- 2026-10-19：**人類在 thread 決策卡同意**把交易對從 BTC、ETH 擴大為 BTC、ETH、BNB、XRP、ADA、LTC（皆在 2019-11 前於 Binance 有 USDT 交易對，資料涵蓋整個 IS）。理由：TsMomentumV2 兩次都卡在樣本數，兩個交易對的 OOS 交易約 30 筆，無法判定優勢。SOL 2020-08 才上市，不納入。max_open_trades 同步從 2 改為 6，讓每個交易對都能同時持倉（等權），否則多數訊號會因倉位已滿被跳過。期間、手續費、gate 都沒變。**此後的 run 不能和之前的 run 直接比較**。下一步：用預設參數重跑 TsMomentumV2 與 TurtleRegimeV1。注意：新交易對大多是 alt，和 BTC 高度相關，交易不完全獨立。
- 2026-10-19：6 對結果出來後，停止 TsMomentum 系列與 TurtleRegime 調參。理由：失敗原因是每筆報酬分佈的形狀（勝率 1/3、靠少數大單），不是參數；而且沒有一個 OOS 跑贏買入持有。下一個方向需要和趨勢不同的報酬來源（例如 6 個交易對之間的相對強弱輪動），另立假說。
- 2026-10-19：開放策略透過 DataProvider 讀同一 whitelist、同一時間框架的其他交易對（依 `date` 對齊），用於橫截面排名；條件是 `tests/test_cross_sectional.py` 用假 DataProvider 驗證排名正確，且同時截斷所有交易對時沒有 lookahead。第一個使用者是 CsMomentumV1（H8）。
- 2026-10-19：Bollinger（H2）否定、Donchian（H3）只差 bootstrap 之後，9 個策略全部 FAIL。long-only 趨勢/突破/輪動在這 6 對上都能賺錢但贏不了買入持有，單筆報酬分佈過寬，bootstrap 下界過不了 0。不放寬 gate；繼續在同一個 OOS 上試新想法會累積多重檢定。下一步方向（新想法類別、或由人類討論 gate 設計）交給人類決定。
- 2026-10-20：**人類在 thread 決策卡選擇維持 bootstrap gate 不變**（提案見 `research/proposals/2026-10-20-bootstrap-gate.md`）。理由：每筆 bootstrap、Freqtrade p_value、日 Sharpe 推估 t 值三者一致，11 個 run 都不顯著；per-trade bootstrap 把 6 個相關交易對的交易當獨立樣本，反而偏寬。2 年 OOS 要過關約需 Sharpe 1.4，目前最好 0.62。下一步要找能大幅提高風險調整後報酬的想法（例如波動率目標部位縮放），不要再試同類 long-only 趨勢規則。
- 2026-10-20：**人類在 thread 決策卡選擇「波動率縮放」**。以 DonchianBreakoutV1 為基礎（OOS 交易數最多、統計檢定力最高）做 DonchianBreakoutV2（H9），預設參數、不跑 hyperopt。注意：每筆 `profit_ratio` 與部位大小無關，所以單純縮放部位**不會改變** per-trade bootstrap gate；只有「高波動不進場」這個過濾會改變交易集合。縮放影響的是報酬、回撤、Sharpe。H9 是看過 Donchian OOS 後才設計的，PASS 也須 holdout 確認。第一次使用 `custom_stake_amount`（以總權益 ÷ max_open_trades 為一槽，避免空出的現金放大後續部位），測試見 `tests/test_vol_target.py`。
- 2026-10-20：H9 結果：波動率縮放把回撤減半、Sharpe 提高約 30%，但 per-trade bootstrap 不變，仍 FAIL。保留波動率縮放作為之後策略的部位管理元件；不依 OOS 調整波動目標或過濾門檻。要過 gate 必須改變「進哪些單、何時出場」，部位管理幫不上。
- 2026-10-20：**人類在專案聊天選擇「先修量尺再做策略」**，量尺改為以每日權益曲線為準（`scripts/research.py`、`validation_gates.json` 新增 `bootstrap_mean_block_days: 10`；門檻數值都沒變）。
  - 顯著性 gate 改為 `oos_bootstrap_daily_mean_ci_lower`：OOS 每日報酬（已實現權益曲線，P&L 記在平倉日，空手日算 0%）做 stationary block bootstrap（平均區塊 10 天，10000 次，seed 42），平均日報酬 95% CI 下界 > 0。理由：6 對同時持倉、同日進出，舊版把每筆交易當獨立樣本，CI 偏窄；按日彙總後同日相關的交易合成一個樣本，區塊保留跨日的相關。
  - 退化 gate 改為 `oos_to_is_daily_sharpe_ratio`：年化日 Sharpe（日報酬平均 ÷ 標準差 × √365）。理由：已讀 freqtrade 2026.9 `calculate_sharpe` 原始碼，它用「總報酬 ÷ 天數」除以「**每筆交易**報酬的標準差」，單位不一致，低頻策略的 Sharpe 被低估。所以 `research/proposals/2026-10-20-bootstrap-gate.md` 第 2 節「假設 Freqtrade Sharpe 以日報酬年化」的推估 t 值不成立。
  - 舊的每筆 bootstrap 與 Freqtrade Sharpe 比保留在 `validation.legacy`，只做對照，不影響 verdict。`run.json` 不改寫；既有 run 用 `research.py rescore` 重新打分，結果寫在各 run 的 `rescore.json` 與 `research/RESCORE.md`。
  - 新 run 會在 run 目錄存 `trades.csv`（逐筆交易），以後換量尺不必回 EC2。既有 12 個 OOS run 的逐筆交易只在 EC2 的 `user_data/backtest_results/<run_id>/`，所以重新打分要在 EC2 跑 workflow `action=rescore`。
  - 已知限制：沒有逐日盯市（持倉中的浮動盈虧沒算進去），持有數週的策略日波動會被低估、Sharpe 偏高；平均區塊 10 天是選定值，`rescore.json` 另列 1 / 5 / 20 天的下界做敏感度。
- 2026-10-20：重新打分結果（見第 3 節）：新量尺沒有讓任何 run 過關，維持 gate 不變。2 年 OOS 日均報酬 CI 下界要 > 0，粗估需要 OOS 日 Sharpe 約 1.4 以上（推論，block bootstrap 下要更高）；目前只差這一項的最好 run 是 1.05。下一步的策略想法仍須明顯提高風險調整後報酬；比較 4h 與 1h 時要記得未盯市的偏差，若要用日 Sharpe 做跨時間框架比較，應先補逐日盯市。
- 2026-10-20：下一輪（「先修量尺再做策略」第 2 步）選在 4h 策略上做，一次測 H10–H12，全部預設參數、`--no-hyperopt`。
  - 為什麼是 TurtleRegime 而不是 DonchianBreakoutV2：重新打分後只差顯著性一項、日 Sharpe 最高的是 4h 策略（`20261019-134013_TurtleRegimeV1` 1.05、`20261019-132931_TsMomentumV2` 6 對 1.04）；DonchianV2 雖已有波動率縮放，日 Sharpe 只有 0.92。TsMomentumV2 預設 2 對的 1.19 交易數不足，不拿來當基礎。
  - 為什麼波動率縮放這次可能有用：H9 的結論「部位管理幫不上 gate」是在每筆交易 bootstrap 下成立（`profit_ratio` 與部位無關）。新 gate 用每日權益曲線，日報酬 = 損益 ÷ 權益，把 BTC 和波動較大的 alt 的風險拉平會改變日報酬序列本身。DonchianV1 → V2 的日 Sharpe 0.69 → 0.92 是同一機制的旁證（`research/RESCORE.md`）。
  - H11 的 BTC 過濾用 50 天而不是 200 天：資料從 2019-11-01 開始、4h `startup_candle_count` 上限 300，1200 根的 SMA 會在每段回測開頭約 5 個月沒有值。社群經驗是這類過濾主要降回撤，所以 H11 和 H10 對照：若 H11 只降回撤、日 Sharpe 不升，就照社群結論記錄。
  - H12 測同一個縮放元件換到另一個訊號家族，區分「縮放有用」和「TurtleRegime 剛好有用」。
  - 多重檢定：TurtleRegime 系列 OOS 第 3、4 次，TsMomentum 系列第 5 次，同一段 OOS 全專案第 13 到 15 次。三個都是看過 OOS 後設計的，PASS 也須 holdout 確認。
  - 日 Sharpe 沒有逐日盯市，持倉越久越偏高；H10–H12 都是 4h 且和各自 V1/V2 的持倉時間相同，所以與自己的前一版比較不受影響，與 1h 策略比較仍有偏差。

- 2026-10-20：H10–H12 全部 FAIL（見第 3 節）。停止 TurtleRegime 與 TsMomentum 系列，不依 OOS 調波動目標、視窗或過濾。同一段 OOS 已用 15 次，即使下一個變體剛好過關也不可信。
  - 結論：在這 6 個高度相關的幣、2 年 OOS、平倉日記帳下，long-only 4h 趨勢的 OOS 只有約 50–90 個有損益的日子，前 5 筆交易就是全部獲利。改規則、加過濾、調部位都只能把 CI 下界從 −2 到 −4 bp 推到 −1 bp 附近，推不過 0。
  - 建議下一步（交給人類決定）：先擴大幣池（例如 Binance 現貨流動性前 20–30 名、2020 年前上市），增加獨立的進出場事件，仍是現貨 long-only、不違反絕對規則；需改 `splits.json` 並注意倖存者偏差。期貨做空要改 CLAUDE.md 規則 1（`trading_mode: spot`），且要加資金費率模型，優先序較低。另一個選項是補逐日盯市後重新打分，讓持倉期間的波動進入日報酬，量尺更誠實，但不會增加獨立事件。

- 2026-10-20：**人類在 thread 決策卡選擇「期貨做空」**（另外三個選項：擴大幣池、補逐日盯市、停止）。CLAUDE.md 規則 1 改為「永遠 dry-run、不加槓桿；`trading_mode` 為 `spot` 或 `futures` + `isolated`；`leverage()` 只能回傳 1」，`check_safety.py` 同步檢查。
  - 機制：`can_short = True` 的策略由 `research.py` 自動改用 `config.research.futures.json` 與 `splits.json` 的 `futures` 區塊（交易對加 `:USDT`、成本 0.05% / 0.15%），run.json 記 `data.market`；`trades.csv` 新增 `is_short`、`funding_fees` 欄。`research.py download` 預設同時下載現貨與期貨（期貨含 1h mark 價與資金費率）。
  - 第一個假說 H13（TsMomentumLsV1）沿用至今日 Sharpe 最高的 TsMomentumV3 規則，只加空頭一側。和 TsMomentumV3 比，成本也不同（期貨手續費較低、另有資金費率），所以差距不全是空頭的貢獻；分析時要在同一個 run 裡分開看多、空兩邊（`is_short`）。
  - 多重檢定：同一段 OOS 第 16 次檢驗，看過現貨結果後設計，PASS 也須 holdout 確認。
  - 待確認：部分永續合約 2020 年初才上市，IS 開頭可能缺資料，下載後用 `list-data` 確認並記錄。
  - 旁注：freqtrade 2026.9 回測輸出已有「Sharpe (daily wallet balance)」，可作為之後補逐日盯市的參考（未驗證其算法）。

- 2026-10-20：H13 否定。趨勢鏡像做空在這 6 個幣上 IS 幾乎沒有優勢，OOS（2023–25 多頭）虧損；永續的多頭還要付資金費，結構上比現貨差。不在同一段 OOS 上調整空頭規則。期貨基礎建設保留（1 倍、隔離、dry-run）。
  - 下一步交給人類：（a）期貨上的多空中性橫截面輪動（做多最強、做空最弱，報酬來自幣之間的強弱差，不靠大盤方向）；（b）擴大現貨幣池增加獨立事件；（c）停止這條研究線。同一段 OOS 已用 16 次。

- 2026-10-20：**人類在 thread 決策卡選擇「擴大幣池」**（另外兩個選項：多空中性輪動、停止）。`splits.json` 現貨 `pairs` 從 6 個改為 24 個，`config.research.json` 的 whitelist 同步、`max_open_trades` 6 → 24。期間、成本、gate 都沒變；期貨區塊不變。
  - 選法（寫在 `splits.json` 的 `pair_selection`）：Binance 現貨 USDT 交易對，依 2019-10-01 到 2019-12-31 的 USDT 成交額排名取前 24，需在 2019-11-01 前上市（資料涵蓋 IS 開頭的暖機期，因此排除 2019-11-28 才上市的 BCH）、且 2026-10-20 仍在交易；排除穩定幣、包裝幣與槓桿代幣。成交額取自 Binance 公開行情 API（data-api.binance.vision 日 K，非研究結果）。
  - 倖存者偏差：「今天仍在交易」用了未來資訊，2019 年成交額前段但之後下架或改名的幣（例如 EOS、XMR、MATIC、FTM）不在池內，結果會偏樂觀。freqtrade 無法下載已下架的交易對，所以無法消除；PASS 時要把這點算進去。
  - 每對一槽（max_open_trades = 交易對數）：維持「每個交易對各自依規則進出、不因倉位已滿跳過訊號」的語意，和 2026-10-19 從 2 對擴到 6 對時的做法一致。1000 USDT 下一槽約 41 USDT，波動率縮放後最低約 13 USDT，仍高於 Binance 最小下單 5 USDT。
  - H14、H15 用既有版本、預設參數（策略檔不變），只換幣池。兩者都是看過 6 對 OOS 後設計的，同一段 OOS 第 17、18 次，PASS 也須 holdout 確認。新加的 18 個幣大多是 2019 年的 alt，和 BTC 高度相關，交易不完全獨立。
  - **此後的現貨 run 不能和之前的 run 直接比較**（`run.json` 的 `data.pairs` 有記錄各自的幣池）。

- 2026-10-20：H14、H15 都 FAIL（見 FAILED_STRATEGIES.md）。
  - 擴大幣池讓日 Sharpe 明顯上升（TsMomentumV3 1.22 → 1.61、TurtleRegimeV2 1.10 → 1.32），有損益的日子從 88 / 49 天增加到 208 / 117 天，但日均 CI 下界幾乎沒動（−2.43 → −1.94、−1.33 → −1.33 bp/天）。
  - 原因：獲利集中在時間上。H14 的 OOS 獲利幾乎全在 2024 年（2024H1 +450、2024H2 +320 USDT；2023H2 +47、2025H1 +4），前 10 筆交易佔 91%。新加的 18 個幣和原本 6 個幣在同一波 alt 行情裡一起賺，10 天區塊的 bootstrap 看到的是少數幾段行情，不是幾百筆交易。只有把每天當獨立樣本（區塊 1 天）時下界才 > 0（+1.77 bp/天）。
  - 結論：long-only 趨勢在固定 2 年 OOS 裡的獨立樣本是「行情段數」，加幣、改規則、調部位都加不出來。不再在現貨 long-only 趨勢上做新變體。同一段 OOS 已用 18 次。
  - 下一步交給人類：（a）期貨多空中性橫截面輪動，報酬來自幣之間的強弱差，理論上不跟大盤行情同步，是唯一直接處理「時間集中」的方向；需要把期貨幣池也擴大（24 幣中有永續合約、且 2020 年初前上市的），PASS 也要用 holdout 確認；（b）停止這條研究線。

- 2026-10-20：**人類在 thread 決策卡選擇「多空中性輪動」**（另一個選項：停止）。
  - 期貨幣池從 6 個擴大到 20 個：現貨 24 幣中，USDT-M 永續在 2020-02-29 前開始交易的（依 data.binance.vision 封存的第一根日 K）。排除 ALGO（2020-06）、KAVA（2020-07）、FET（2023-01）、WIN（沒有永續）。多數永續 2020-01 到 02 才上市，加上 50 天暖機，IS 前幾個月可排名的幣較少；策略在可排名的幣少於 10 個時不交易。
  - `config.research.futures.json` 的 max_open_trades 6 → 12（每邊最多 6）。H13 的紀錄是在 6 幣、6 槽下產生的，之後的期貨 run 不能和它直接比較。
  - H16（CsMomentumLsV1）設計選擇，全部在看 OOS 前固定、不跑 hyperopt：30 天動能（沿用 CsMomentumV1）、每邊 4 個（20 幣的前後 20%）、出場排名 6（遲滯，減少換手）、每天只在 00:00 UTC 的 K 線調倉、等額部位不做波動率縮放（讓多空金額相等）、不加 BTC 過濾（目的就是不靠大盤方向）。
  - 已知限制：遲滯讓每邊持有 4 到 6 個，多空金額不一定相等；高波動的 alt 和 BTC 的 beta 不同，等額不等於 beta 中性。分析時要看多、空兩邊各自的損益與按月分佈。
  - 多重檢定：同一段 OOS 第 19 次。PASS 也須 holdout 確認。

- 2026-10-20：H16 否定（見 FAILED_STRATEGIES.md）。多空中性確實把損益分散到更多日子（OOS 447 天有損益入帳，H14 是 208 天），但 30 天橫截面動能在這 20 個幣上沒有強弱差可賺：做空最弱的幣在 IS、OOS 都虧，多頭一側的獲利只是大盤 beta。
  - **這條研究線暫停**（看 H16 結果前在決策卡寫的「試一次就停」）。同一段 OOS 已用 19 次，再試新變體即使過關也不可信。
  - 至今最好的結果是 `20261020-074142_TsMomentumV3`（24 幣現貨 long-only，日 Sharpe 1.61，只差日均 CI 下界 −1.94 bp/天），但它是看過 OOS 多次後的第 18 次檢驗，不能當作優勢的證據；若要繼續，需要新的、沒看過的資料（例如 holdout 之後再累積的期間），且只測一個事先寫好的假說。
  - 重新開始前要由人類決定方向；可能的方向：（a）等新資料累積後用一個預先登記的假說做一次乾淨的樣本外檢驗；（b）換資料來源或市場（更多幣、更短週期）並重新切 IS / OOS；（c）補逐日盯市等量尺改善。

- 2026-10-20：**人類在決策卡選擇「兩件並行」**，其中一件是換一種優勢方向、用事先登記的假說只在 EC2 測一次。選資金費率利差（H17，FundingCarryLsV1），理由與判準寫在 `research/proposals/2026-10-20-h17-funding-carry.md`，在看任何 H17 數字前合併。
  - 資金費率由策略透過 DataProvider 讀（`candle_type="funding_rate"`，freqtrade 2026.9 的 1h 資金費率檔），只用 K 線開盤時刻（含）以前結算的費率；測試見 `tests/test_funding_carry.py`。合成資料的資金費率改為每對、每次結算不同（原本全部 0.01%，排名會全部打平）。
  - 只跑一次 `--no-hyperopt`；同一段 OOS 第 20 次。事前估計單靠資金費約 +1 到 +5 bp/天，不足以過 gate（推論）；PASS 也須 holdout 確認。
- 2026-10-20：H17 結果（見第 3 節）落在事先登記表的「FAIL 且 M1–M3 支持」：資金費利差在這 20 個永續上存在，量級和事前估計一致（+1 到 +5 bp/天），但遠小於價格雜訊，過不了 gate。依登記內容停止這條線，不改 7 天長度、每邊數量、出場排名或中位數規則。同一段 OOS 已用 20 次。
  - 學到的：要讓資金費成為主要報酬，必須把價格風險對沖掉（同一個幣現貨多、永續空的基差交易）。freqtrade 一個 bot 只有一種 trading_mode，做不到同幣對沖；這需要兩個 bot 或核心以外的工具，違反規則 3 的精神，這裡不做。
- 2026-10-20：**人類在決策卡選「兩件並行」**，其中一件是把 H14 放上模擬。做法：
  - 不放進 `paper/`：CLAUDE.md 規則 5 規定 `paper/` 與 `/opt/freqtrade` 只有人類能動，`paper/README.md` 的升級流程也要求 PASS run + holdout，H14 是 FAIL。改為新增 `forward/`（`FORWARD_LOCK.json`，`promotion_eligible: false`）與 compose project `cql-forward`，只在 `/opt/crypto-quant-lab` 內，用 SSM 固定動作 `forward-start/stop/status/report` 操作。
  - 預先登記（看到任何前向資料前寫下）：策略檔、預設參數、24 幣、1000 USDT / 24 槽全部不變；前向資料**不用來調參**。滿 60 天且 ≥ 30 筆已平倉後，評估 H14 的同一個問題：日均報酬是否 > 0（與研究 gate 同量尺），並用 `scripts/live_readiness.py` 檢查回撤與報酬是否落在回測區間。這次前向檢驗是 H14 唯一一次乾淨的樣本外檢驗；若結果不好就否定，不再換變體重試。
  - 升級門檻寫進 `live/live_gates.json`（來自 `plans/live-trading-roadmap.md` 第 1 節）。「每筆平均報酬差 < 50%」改為回測視窗分布 p5–p95，理由見 `forward/README.md`；人類在 PR #51 的決策卡選「同意 merge」時同意（2026-10-20）。
  - dry-run 成交是模擬的：前向測試能檢驗訊號是否延續，不能檢驗滑價。
- 2026-10-21：人類問「是不是該同時多跑幾個策略」，選擇加跑 H15 TurtleRegimeV2（24 幣現貨，`20261020-074339_TurtleRegimeV2`）與 H16 CsMomentumLsV1（20 個永續多空中性、1 倍隔離，`20261020-081355_CsMomentumLsV1`），放在 `forward/h15`、`forward/h16`，登記在 `forward/BOTS.json`。
  - 預先登記（看到任何 H15/H16 前向資料前寫下）：策略檔、預設參數、幣池、資金與槽數和來源 run 相同；不調參；與 H14 同樣的 gate、同一份報告並列，**不能事後挑最好的**。三個 bot 一起看是多重比較：若只有一個看起來好，視為需要再一段新資料確認，不直接當證據。
  - 同日使用者打字同意「開三個 forward bot 的網頁介面」：config 加 `api_server`（只綁 127.0.0.1:8082–8084，密碼在 EC2 產生），交易設定不變，lock 只更新 `config_sha256`，前向天數不重設。
  - H15 與 H14 同幣池、同屬趨勢家族，交易高度相關，不是兩次獨立檢驗。H16 研究上沒有 edge（OOS −5.1%），是對照組：預期前向也 ≤ 0；若前向明顯 > 0，先懷疑是行情（beta），不是策略。

- 2026-10-20：**人類在決策卡選「兩件都做」**，其中一件是把 H14 在 holdout 上只跑一次。這是規則 9「holdout 只在提議升級 Paper 時使用」的例外，由人類明確要求；程序照規則 9（`--confirm-holdout`、第 6 節紀錄）。
  - 檢查（看任何 holdout 數字前）：holdout `20250701-20261001`（457 天），20 個 run 都只用過 IS / OOS，第 6 節「尚未使用」，前向測試的回測區間比對也只用 OOS。
  - 事先登記：`research/proposals/2026-10-20-h14-holdout.md`（測 `20261020-074142_TsMomentumV3` 的凍結策略，sha256 `ea9efdaa7c48…`，預設參數，只跑一次）。判準是同樣 7 個 gate；另有 C1–C4 一致性檢查決定解讀。
  - 事前試算：holdout 只有 457 天，就算表現和 OOS 一樣（+8.7 bp/天），10 天區塊 CI 下界也約 −4 到 −6 bp/天，主要判準幾乎一定 FAIL；這次真正能回答的是「方向和量級是否和 OOS 一致」。
  - 新增 `research.py holdout <run_id> --confirm-holdout`（比對 sha256、交易對、成本；任何 holdout 結果存在後拒絕再跑）與 SSM 動作 `holdout`（參數 `sourceRun`）。
  - 代價：用完之後，所有策略都沒有乾淨的 holdout；之後要升級 Paper 的策略需要人類另定新的檢驗資料。
  - **後續（同日）：人類在決策卡選「保留不跑」**，理由是原卡片沒說明跑完 holdout 就用掉，而且規則 9 規定 holdout 只用於 Paper 升級候選，H14 不是候選。H14 **沒有**跑 holdout，holdout 仍未使用（第 6 節）。登記文件標為「已登記、未執行」；`research.py holdout` 與 SSM 動作保留給之後的候選（CloudFormation stack 尚未更新到含 `holdout` 動作的版本，用之前要先更新）。

- 2026-10-21：**使用者在 thread 決定不等前向測試結果，繼續找能過研究門檻的策略**（在被提醒「同一段 OOS 已用約 20 次」之後再次確認）。事先登記 H18、H19（`research/proposals/2026-10-21-h18-h19.md`，看任何數字前合併），各只跑一次 `--no-hyperopt`，同一段 OOS 第 21、22 次，PASS 也須 holdout 確認、由人類決定。
  - 選法：列了 5 個報酬來源和趨勢不同的候選（爆量急跌反彈、低波動異象、資金費率擠壓、BTC 領先追趕、時段季節性），先做前兩個；其餘理由見登記文件第 1 節。
  - 測試資料：`make_synthetic_data.py` 新增 `add_shocks`，在 1h 合成行情每 250 根插入一根 −6%、8 倍量的 K 線，否則高斯合成資料永遠不會觸發 H18 的進場條件。只影響合成資料。
  - EC2 觸發：這個 session 的網路擋住 SSM，改用 GitHub workflow `research-on-ec2`，由使用者逐次核准。
- 2026-10-21：**人類在 thread 打字同意開「小額實盤實驗」這條路**（「網上對合格策略的定義」的建議），交易所用 Bitget。規則改在 `live/live_gates.json` 新增 `experiment_l1`，CLAUDE.md 規則 1 要加例外條款；這兩項是放寬門檻與改絕對規則，**要人類在 PR 明確同意才 merge**。
  - 理由：個人交易者不等統計顯著才上真錢（Sharpe 1 要證明到 t = 2 約需 4 年資料），而是用「小錢、時間、事先寫好的停損規則」。H14、H15 只敗日均 CI 下界，其餘六關過。這筆錢是**買資料**（實際成交、滑價、手續費、對帳），不是投資已證明的策略。
  - 不變的：研究判定仍是 FAIL、`validation_gates.json` 不動、`paper_to_l1`（PASS 路線）不動、holdout 不用、這條路不加碼。
  - 事先寫死（看任何實盤資料前）：每 bot 一個 Bitget 現貨子帳戶、≤ 100 USDT、合計 ≤ 200；累計虧損 25% 全平停機、實驗判 FAIL、同版本不再上真錢；24 小時虧損 5% 停新倉 24 小時；任一下單錯誤或對帳不一致停新倉；30 筆後平均滑價 > 0.20%/邊就停；90 天或 30 筆後檢討。
  - 模擬檢查長度：A = 60 天且 30 筆（原規則），B = 14 天且 10 筆的 Bitget dry-run 工程檢查。**人類在 thread 決策卡選 B**（2026-10-21）。
  - 已知差異：回測用 Binance 資料與 0.10%/邊手續費；Bitget 沒有 DASH/USDT（只剩 23 對）、多個小幣深度很淺、公開 API 列的費率是 0.10–0.20%（帳戶實際費率 NOT VERIFIED）。實驗結果只代表 Bitget 上的這個版本。
- 2026-10-21：H18、H19 結果（見第 3 節）。H18 否定（IS、OOS 都虧，接刀形狀同 H2）；H19 FAIL，只差日均 CI，但事先登記的 M4 否定機制（空頭一側無貢獻、獲利是多頭 beta），依登記不算假說成立、不提議 holdout。兩條線都停，不做 V2。同一段 OOS 已用 22 次。
  - 2026-10-21 07:45 UTC 起暫停 H16 以騰出記憶體；跑完後以 workflow `forward-start` 重啟。
- 2026-10-21：**使用者在決策卡選「繼續：登記並跑 H20、H21」**（另兩個選項：先停等前向資料、自己指定方向）。事先登記 `research/proposals/2026-10-21-h20-h21.md`，同一段 OOS 第 23、24 次；兩者事前 PASS 機率都只有約 5%。合成資料的資金費率加上慢速循環（`FUNDING_SWING`），否則 H20 的做空條件永遠不會觸發；只影響合成資料。
- 2026-10-21：H20、H21 結果（見第 3 節）。兩個都 FAIL、依登記都不做 V2。H20 的空頭一側否定（同 H17）；H21 是 24 次裡第一個 IS 和 OOS 每筆毛報酬都穩定為正的訊號，但 0.27%/筆撐不過吃單成本，只有掛單或更低手續費才可能有用，不能在這段 OOS 上調。同一段 OOS 已用 24 次。
  - EC2 記憶體：只停 H16 時可用 1548–1580 MB（門檻 1600），研究被擋兩次。**使用者在決策卡同意每次研究時短暫暫停 H15**；12:41–12:50 UTC 停 H16、H15，跑完 H20、H21 後重啟兩者。
- 2026-10-21：H21 後使用者回「繼續」。事先登記 H22（一週反轉多空中性）、H23（BTC 不動時單幣跳動反向），`research/proposals/2026-10-21-h22-h23.md`，同一段 OOS 第 25、26 次；事前 PASS 機率約 3–5%。依 H21 的登記不做 H21 的長週期版本。合成 1h 期貨行情的急跌改成各幣錯開、兩根後回補 60%，只影響合成資料。
- 2026-10-21：H22、H23 結果（見第 3 節）。兩個都 FAIL、不做 V2。H22 空頭一側再次失敗（20 個永續上的多空中性結構第三次）；H23 是至今 OOS 最接近的（7 關過 5 關、CI 下界幾乎 0），但 IS 虧損，依登記不算成立、不提議 holdout。同一段 OOS 已用 26 次。H15、H16 研究期間暫停約 15 分鐘後重啟。
- 2026-10-21：研究機（i-00a653885562dc4aa，16 GB）上線後使用者問「可以開始新的研究了？」。事先登記 H24（日內時段，IS hyperopt）、H25（月初月底），只看時鐘、不看價格；同一段 OOS 第 27、28 次，事前 PASS 機率各約 2–3%。H23 不重跑。若只敗日均 CI、其餘六關過且機制支持，可提議走 Bitget 模擬（人類決定）。
- 2026-10-21：H24 第一次在研究機跑（run `20261021-170239_TimeOfDayV1`），IS hyperopt 開始約 5 分鐘後容器被記憶體上限砍掉（exit 137，研究容器仍是共用主機時代的 1.5 GiB），沒有產生任何回測數字，判定 NOT VERIFIED，依登記第 4 節不算那唯一一次。修正：研究機（etc/role = research）上的研究容器放寬到 8 GiB / 2 CPU，其他主機維持 1.5 GiB / 1 CPU；hyperopt 設定（100 epochs、random state、`-j 1`）不變，修好後重跑。
- 2026-10-21：H24、H25 都 FAIL（同一段 OOS 第 27、28 次），依登記不做 V2。H24：日內時段效果存在但每天約 0.05–0.1%，小於 0.2% 來回成本；以後不再試「每天一次來回」的時段策略。H25：IS 漂亮、OOS 反轉，月份事件太少（OOS 24 個）無法驗證；不再試月初月底的變形。研究機已實際跑完一次含 hyperopt 的完整 pipeline（約 80 分鐘），可作為之後研究的預設主機。
- 2026-10-22：使用者說「繼續」。原想登記「上升趨勢中買日線回檔」，查紀錄是 H5（TrendPullbackV1）的同一家族，不跑。手上資料的訊號家族大多已試過，改提議把 H23 送前向測試（事先登記 `research/proposals/2026-10-22-h23-forward.md`、凍結在 `forward/h23/`、判準 90 天寫死），取代 H16 那個對照組 bot；2026-10-21 23:34 UTC 使用者在決策卡選「H23 上前向測試（換掉 H16）」：H16 停止（不重設、不刪資料，報告會顯示停止），H23 從啟動那天起算；FreqAI 另在「FreqAI 研究」thread。
- 2026-10-22：使用者問「不繼續研究了嗎」。事先登記 H28（市場廣度爆發）、H29（市場波動擇時），兩個都是 24 幣一起算的全市場量，不是單幣訊號；不調參、各只跑一次（研究機，不停 bot）。同一段 OOS 第 30、31 次，事前 PASS 機率各約 2–4%。若只敗日均 CI、其餘六關過且機制支持，可提議走 Bitget 模擬（人類決定）。
- 2026-10-22：H28、H29 都 FAIL（同一段 OOS 第 30、31 次），依登記不做 V2。H28 七關過六、只敗 CI，是目前數字最好看的一個，但獲利幾乎全來自一次觸發（2024-11），與買入持有差不多，登記的「只敗 CI 可提議 Bitget 模擬」需要機制成立，M2 不過，所以不提議。H29 的低波動擇時在加密貨幣反效果。結論：全市場擇時（廣度、波動）這兩條都試過，不再試變形。

- 2026-10-21：小額實盤實驗的 **Bitget dry-run 工程檢查**事先登記（看任何 Bitget 資料前寫下）：H14、H15 各一個 bot（`forward/bitget-h14`、`forward/bitget-h15`），策略檔與 Binance forward bot 相同（sha256 一致）、預設參數、24 槽；只改交易所（Bitget，沒有 DASH/USDT，23 對）和 `dry_run_wallet` 100 USDT。判準照 `experiment_l1` sim check B：14 天且 ≥ 10 筆平倉、0 錯誤、心跳正常、無卡單，兩個 bot 用同一套規則並列，不事後挑。Bitget 的 dry-run 結果**不是**新的研究證據（成交仍是模擬的），用途是確認在 Bitget 上訊號、下單量、手續費與資料都正常。使用者同日自己停掉 `/opt/freqtrade` 的 `freqtrade-paper` 和 AI Quant Lab 的 `aiql-dashboard-paper`（restart policy 都是 no），主機可用記憶體從約 1.2 GB 升到約 1.8 GB，H16 保留。
- 2026-10-22：**人類把小額實驗金額改為每 bot 1000 USDT、合計 2000**（專案聊天「那為什麼不用1000u呢」→「我接受」；上真錢前、未看任何實盤成交）。原因是工程問題，不是看結果調整：100 USDT 分 24 槽時，H14 依波動縮小部位，IOST、BAT 等高波動幣的部位（0.68、0.90 USDT）低於 Bitget 最小下單額（約 1.31 USDT，含停損預留），2026-10-21 起的 dry-run log 已看到 BAT 被略過。1000 USDT 時最小部位約 6.8 USDT（2026-10-22 Bitget 14 天波動估算），23 對都高於最小額。砍掉規則仍是起始資金的比例（25% = 每 bot 250 USDT、24 小時 5% = 50 USDT）。Bitget dry-run 的 `dry_run_wallet` 同步改 1000，14 天＋10 筆的時鐘從重啟時重算。策略、槽數、其他門檻不變。
- 2026-10-21：使用者同意研究機換官方 FreqAI image（`freqtradeorg/freqtrade:2026.9_freqai`，CLAUDE.md 規則 3 例外；實盤機與 forward／實盤 bot 不換）。事先登記 H27 FreqaiReturnV1（同一段 OOS 第 29 次，事前 PASS 機率約 2–4%）。FreqAI 要 90 天訓練資料加暖機，IS 回測起點會自動移到約 2020-02-11（資料 2019-11-01 起），`splits.json` 不改。FreqAI 方向最多再試一次，且要是明顯不同的假說（例如模型過濾 H14 進場），另外登記。
- 2026-10-21：H27 FreqaiReturnV1 FAIL（同一段 OOS 第 29 次），IS、OOS 都大虧，依登記不做 V2。結論：用價量特徵逐幣預測報酬的通用 FreqAI 做法，在這 24 幣和這個成本下沒有優勢。FreqAI 最多再試一次，只做「模型過濾既有簡單訊號（例如 H14）的進場」這類明顯不同的假說，另外事先登記；實盤機是否換 x86 不因 FreqAI 而提前（`2026.9_freqai` 也有 ARM 版，NOT VERIFIED）。
- 2026-10-22：使用者問 AI 帶來的新交易模式與獲利突破口，回「跑」。事先登記 H30（H14 + H15 + H23 等權重組合），同一段 OOS 第 32 次，只用 repo 既有 `trades.csv` 在沙箱計算、不重跑回測。另查證 Bitget 現貨 maker、taker 都是 0.1%（二手來源，NOT VERIFIED），所以「改掛單省手續費」在現貨不成立，H31 掛單成本不登記。
- 2026-10-22：H30 結果（見第 3 節）。依登記：PASS 但有選擇偏誤，不提議 holdout，看前向測試；H30-spot FAIL，不改 Bitget 兩個 bot 的判讀方式。新發現的方法問題：組合（以及任何跨策略比較）不能用平倉日記帳的日相關，要用逐日盯市權益或至少月報酬；之後若要再評組合，先在研究機做逐日盯市版本（另行登記）。
- 2026-10-22：使用者問「勝率又高又穩定的呢？小賺很多次、偶爾大虧一次就很好了，因為我們會設停損」，回「登記」。事先登記 H31 QuickRevertV1（同一段 OOS 第 33 次，事前 PASS 機率約 2–3%）：和 H2、H5 同屬買回檔家族，差別是報酬結構事先寫死（+3% / −6% / 5 天）。研究判定仍只看 7 關；使用者要的勝率、每筆期望值、單日最大虧損、連敗、月度另列判準，只決定是否回報或提議模擬。
- 2026-10-22：H31 FAIL（同一段 OOS 第 33 次），依登記結果屬「勝率高但每筆期望值 ≤ 0」，不做 V2。和 H2、H5 一起看，買回檔家族（布林、RSI(14)、RSI(2)，指標出場或固定停利停損）在這個幣池扣 0.1% 手續費後都在打平或以下，不再試其他停利停損比例。給使用者的結論：高勝率策略的勝負在「勝率比打平線高多少」，不是勝率本身。
- 2026-11-04：使用者上傳 Threads 研究方向整理，比對後在決策卡選「Coinbase Premium 極端值」。事先登記 H32：專案第一次用跨交易所資訊（H1–H31 都只用單一交易所價量）。分兩段：第一段只用 IS，6 格選一格（方向與持有天數），用 IS 選等於在 IS 上調參，沒有格子過就停、不消耗 OOS；第二段才是同一段 OOS 第 34 次，只跑一次。事前估計第一段找到效果約 25%、7 關全過約 3–5%。登記時只確認 Coinbase 公開 API 抓得到 1h K 線，沒有算任何價差。
- 2026-11-04：H32 第一段結果：**FAIL（IS 否定）**，6 格沒有一格 99% 單邊下界 > 0（最好的是折價後 1 天，平均超額 +0.37%、下界 −0.97%，57 次）。依登記停止，**OOS 未使用，仍是 33 次**。使用者在決策卡選「在雲端沙箱跑」：第一段只算統計、不跑 Freqtrade，資料來自 Coinbase 公開 API 與 Binance 官方封存站 data.binance.vision（沙箱連得到，2026-11-04 確認），程式 `scripts/h32_premium_study.py`（PR #105）。溢價後籃子落後（7 天 −2.79%）只能做空才用得上，是看過結果才看到的，不另外登記。
- 2026-11-04：使用者對剩下三個候選回「都繼續」。事先登記 H33（H14 權益曲線開關）、H34（1h 插針反彈）、H35（模型過濾 H14，FreqAI 最後一次），同一段 OOS 第 34–36 次，每個只跑一次 `--no-hyperopt`。`research.py` 改成 FreqAI 策略可有自己的設定檔（`config.research.freqai.<策略>.json`），H27 不變。
- 2026-11-04：H33、H35 結果（同一段 OOS 第 34、35 次），兩個都 FAIL、依登記不做 V2。H33 權益開關讓 H14 的 OOS 從 +81.7% 掉到 +7.4%（擋到新趨勢初段），2022 只從約 −20% 改善到 −17.6%：**權益曲線、回撤停機類的 H14 疊加不再試**。H35 模型過濾把 OOS 報酬與回撤一起砍半，日均 CI 下界和 H14 一樣：模型等於縮小部位，**FreqAI 方向結案**。H34 因 GitHub Git Operations 故障（研究機 git fetch 失敗三次）尚未跑。
- 2026-11-04：H34 跑了（同一段 OOS 第 36 次），判定 FAIL，但**是無效測試**：Freqtrade 2026.9 只在 `use_exit_signal = True` 時呼叫 `custom_exit`，WickReboundV1 設成 False，12 小時出場從未發生，交易一路抱到停損或回測結束。同樣的錯也在 H31 QuickRevertV1（5 天出場沒觸發，OOS 148 筆超過 5 天；有 +3%/−6% 出場且勝率不夠，結論大概不變）。新增測試擋住這種寫法。是否用修正版再跑一次 H34 由使用者決定。
- 2026-11-05：使用者選「修正後再跑一次」。WickReboundV2（規則同 V1，只修出場開關）同一段 OOS 第 37 次：FAIL。IS 三年半虧 36%、OOS 兩年賺 18%，像是 2023–2025 行情較適合接刀，不是插針反彈本身的優勢。**急跌接刀家族（H18、H23 做多那邊、H31、H34）收掉**，不做 V3。
- 2026-11-11：使用者看完前向測試覆盤後問「要不要再上網找策略」。搜尋結果（`/mnt/project-files/research/2026-11-11-網路搜尋第二輪.md`）沒有現成可用的策略；唯一新的可測方向是代幣解鎖事件，DefiLlama 公開資料集有免費的解鎖歷史（先前以為沒有）。使用者在決策卡選「解鎖事件，先做樣本內第一段」。事先登記 H37（H36 編號已用在 Upbit 上架）：專案第一次用供給面日程；做空並用 BTC 對沖，分兩段，第一段只用 IS、不消耗 OOS（仍是 37 次）。登記前只數過事件筆數（IS 內 151 筆、40 個代幣），沒有對任何價格。已知偏誤：時間表是現行版本，會偷看專案事後改期。鏈上指標、CME 缺口、配對交易、隔夜效應、期現套利、網格在這輪搜尋中都有反面證據，不登記。
- 2026-11-11：H37 第一段結果：**FAIL（IS 否定）**，4 格沒有一格過。IS 內 213 筆事件只有 50–54 筆對得到 Binance 永續（16–17 個代幣，AVAX、IMX、HBAR 就佔一半）。對沖空單平均淨報酬 −1.4% 到 −12.4%，99% 下界 −6% 到 −64%，也沒贏過同代幣的無條件平均。中位數其實是正的（前 30 天 +9.5%、勝率 68%），但 1 倍空單虧損沒有上限：2021-01 的 ALPHA（−726%）和 AVAX（−297%）兩筆就吃掉全部。依登記停止，不加停損、不換門檻重試，**OOS 未使用，仍是 37 次**。規模 ≥ 5% 的子集看起來是正的，但只有 8 筆，而且是看過結果才注意到，不算證據。流程偏離：因 CI 基礎設施問題，登記 PR 還沒 merge 就跑，登記內容以 commit 57b7db5 為準。同日使用者表示不要再靠 CI、PR 不用給他過、有紀錄就好：之後 PR 由 Claude 在 session 內驗證並把紀錄寫在 PR 後自行 merge；動真錢、放寬 gate、改 CLAUDE.md 絕對規則三類仍需使用者明確同意。

- 2026-11-05：使用者上傳第二份 Threads 方向檔（`crypto_event_lowfreq_directions_2026-11-05.md`，不進 repo）。A「Upbit 上架跟進」記為 H36，依檔案要求先做 Coverage：事件數不足 30 就不跑績效。結果 OOS 只有約 28 個合格事件、Upbit 下架市場查不到，**停止，NOT VERIFIED，OOS 未使用，仍是 37 次**。若要重啟，前提是找到含已下架幣的 Upbit 上架紀錄（例如公告歷史），且 OOS 事件 ≥ 30；不改 splits。B「BTC 20 日線」不當新假說（趨勢家族、和 H14 高度相關），**待辦**：H14／H15 報告加 BTC 20 日線與 200 日線兩條基準（隔日開盤進出、0.1%/邊）。allencheng7575 的 Threads 系列降級為線索、不當支持證據（插針 #17 已在 H34 失敗、Coinbase 溢價 #18 只測約兩年）；新上架買進持有已有負面證據（同系列 #11 中位數約 −20%、引用 Messari 2025 年 Binance 上市幣平均 −71%，二手、NOT VERIFIED），不測。

- 2026-12-07：**使用者決定之後不開 PR**（聊天原話：「之後都不用開甚麼PR這麼麻煩 只要有commit 留下紀錄可以追蹤就好」，被告知與規則 6 衝突後回「該改的都改」）。CLAUDE.md 規則 6 改為直接 commit 到 `main`、commit 訊息寫明驗證狀態；動真錢、放寬 gate、改絕對規則三類仍須使用者明確同意（沿用 2026-11-11）。代價（已告知一次）：CI 的 `paper-guard`、`live-guard` 只在 PR 時執行，直接 commit 不經過它們。`deploy/README.md` 寫的 `main` 分支保護（要求透過 PR）若還開著，直接 push 會被拒：NOT VERIFIED，要 Owner 在 GitHub 設定確認。`research-on-ec2` workflow 自己開的 run 紀錄 PR 不變。`live/README.md`、`paper/README.md`、`deploy/README.md`、`.github/` 裡關於 PR 的文字沒改。
- 2026-12-07：家用主機（不是研究結果）。兩個 Binance 現貨 forward bot（H14、H15）每根 4h K 線與每次啟動、每個幣各記一行 `RequestTimeout: Connection timeout`（H14 目前的 log 檔共 152 行）。原因：筆電的網路不放行 TCP 9443，Binance 現貨即時行情在 `stream.binance.com:9443`；443 可以，所以 H23（永續）與兩個 Bitget bot 同期 0 行。`deploy/home/compose.home.yml` 加 `FREQTRADE__EXCHANGE__ENABLE_WS: "false"`（commit db71181），這台的所有 bot 改用 REST 拿 K 線；凍結的 config、策略、lock 不變，前向天數不重設。代價：兩個 Bitget bot 的工程檢查在筆電上不再涵蓋 websocket 通道。主機上的效果 NOT VERIFIED（寫這行時還沒 push、bot 還沒重啟）。
- 2026-12-07：**前向測試第 46–48 天的讀數**（不是研究結果；dry-run 模擬成交）。來源：各 bot 的交易資料庫（台北時間 15:40 讀）與 `forward/reports/2026-12-07.md`。已平倉筆數 / 獲利筆數 / 已實現：H14 Binance 14 / 0 / −27.90 USDT（−2.79%）、H14 Bitget 10 / 0 / −24.21（−2.42%）、H15 Binance 3 / 0 / −8.69（−0.87%）、H15 Bitget 1 / 0 / −3.28（−0.33%）、H23 9 / 5 / −2.14（−0.21%）。H16 自 2026-10-21 23:37 UTC 起沒有心跳（只跑了 16.8 小時），資料庫留著 7 筆沒平倉的紀錄，不計。四個趨勢 bot 各有 1 筆 12-03 到 12-05 買進、還沒平倉的 ALGO（浮盈 +14.8% 到 +18.6%，未扣手續費）。同期 BTC/USDT 日線 81,938 → 48,056（−41.4%，最低 40,833；Binance 公開 K 線）。判讀：
  1. 28 筆全虧不能單獨當成「策略無效」的證據，也不是「有效」的證據。總報酬都還在回測區間內（H14 Binance −2.79%，回測 48 天視窗 p5..p95 是 −6.29% 到 +47.28%）。每筆平均報酬：H14 Binance −9.79%，貼著回測 14 筆視窗的下緣 −9.85%；H14 Bitget −12.52%，低於回測 10 筆視窗的下緣 −10.76%。這兩關要滿 30 筆才判定，目前都是 NOT VERIFIED。
  2. Binance 與 Bitget 的同名 bot 是同一個策略、進出場幾乎相同，不是兩份獨立證據。
  3. 沒有任何 bot 通過 `paper_to_l1` 或 `experiment_l1`。
- 2026-12-07：使用者問「你有甚麼建議嗎?」，看完建議後回「交給你 做你認為是好的方向」。以下由 Claude 在這個授權下訂定，使用者可以推翻：
  1. 不改策略、gate、splits，不停任何 bot。小額實盤實驗不開始（開關與金鑰本來就只在使用者手上；這裡記的是建議：`experiment_l1` 目前每個 bot 都是 FAIL）。
  2. 這一輪前向測試**不可能通過 `bot_errors` 關卡**：規則是開跑以來 ERROR/CRITICAL 行數 ≤ 0，12-07 是 H14 Binance 1,072、H15 Binance 1,755、H23 608、兩個 Bitget 各 1，只會增加不會歸零。加上研究判定都是 FAIL，這一輪的用途是觀察訊號與回撤，不是升級。gate 不改；錯誤要不要分類（例如筆電擋 TCP 9443 造成的 websocket 逾時）若要改，另由使用者明確同意。
  3. 事先訂下讀數日，避免 bot 無限期跑下去。滿 60 天（2026-12-19 至 12-21）只會讓 `min_days` 過關，報酬區間兩關要 30 筆才判定，那幾天不會有新結論。**最終讀數訂在 2027-02-22 的週報**（那時每個 bot 都滿 120 天；H15 的 lock 註記預期約 80 天有 30 筆，120 天是它的 1.5 倍）：滿 30 筆的照 `return_in_backtest_band`、`mean_trade_in_backtest_band` 原樣判定，不換視窗、不挑期間；不滿 30 筆的記為「樣本不足（NOT VERIFIED）」結案，不當成支持或否定的證據。照 12-07 的成交頻率直線推估，到那天 H14 Binance 約 37 筆、H14 Bitget 約 27 筆、H23 約 24 筆、H15 Binance 約 8 筆、H15 Bitget 約 3 筆（推估，不是保證）。之後 bot 要不要停由使用者決定。
  4. 研究線維持暫停（同一段 OOS 已用 37 次）：最終讀數前 Claude 不主動提新假說；使用者提出時照常事先登記。
- 2026-12-07：報表加「實際運作時間」（資訊，不是 gate，判定不變）。原因：報表的 days 是從 `started_at` 算的日曆天，筆電睡眠、關機、排程工作停掉時 bot 不在線，日曆天看不出來。`scripts/live_readiness.py` 把相隔 16 分鐘以內的心跳接成運作區段，其餘算空窗，並數每根 K 線收盤時 bot 在不在線；`scripts/bot_dashboard.py` 多一欄最近 24 小時沒有心跳的時數。12-07 用新程式對主機上的 log 算（只讀）：5 個在跑的 bot 有心跳的時間都是 99.6%（H14 Binance 1,144.3 / 1,148.3 小時），空窗 3 到 4 段、合計 4.1 到 4.7 小時：12-04 搬到筆電（1.3 到 1.7 小時）、12-07 排程工作結束（2.4 小時）、12-07 筆電當機重開（0.3 小時）。4h K 線收盤時 bot 不在線的，四個趨勢 bot 各 2 次（278 到 287 根裡），都在下一根收盤前回來；H23（1h）1,113 根裡 5 次，其中 3 次到下一根收盤時還沒回來。限制：筆電上只跑了 3 天多（其餘在 AWS）；16 分鐘以內的中斷不算空窗（12-07 15:01 到 15:05 那次重開不在內）；bot 在線不代表當時連得到交易所。
- 2026-12-07：使用者表示 AWS 的服務準備要停，問有沒有要趁現在搬到筆電的資料，看完清單後決定「能重抓就重抓 搬那種必須得由AWS般的東西」。盤點結果：**沒有任何東西必須從 AWS 搬**。這台筆電沒有 AWS 憑證，AWS 上的實際內容沒有連上去核對，以下「只在 AWS」是從部署設定與紀錄推得。
  - 已在別處（本機核對）：6 個 forward bot 的資料庫與 log 在筆電（log 都從開跑日開始）；36 個 run 的 `run.json`、`summary.md`、`trades.csv` 在 git。紀錄引用了 38 個 run 編號，缺的 2 個不是證據：`20261019-094123_EmaTrendV1`（與 `094754` 相同的重複執行）、`20261021-170239_TimeOfDayV1`（記憶體不足被砍、沒有數字）。
  - 可重抓（12-07 從筆電對 Binance 公開 API 逐一查過）：24 個現貨幣都是 TRADING、1h K 線都從 2019-11-01 起拿得到；20 個永續都是 TRADING，K 線與資金費率都從各自上市日起拿得到。
  - 只在 AWS、不搬：原始 Freqtrade 回測結果檔（`run.json` 登記了 110 個、含 sha256）、hyperopt 中間檔、FreqAI 模型、舊的 forward 資料、S3 bucket（本來就 30 天自動刪除）。代價：AWS 關掉後 `rescore` 只能用 git 裡的 `trades.csv`，不能再對原始結果檔核對 sha256；要原始檔只能重跑回測。重抓的行情檔因為結束日期不同，sha256 不會和 `run.json` 登記的相同。
  - 只有使用者能確認：SSM Parameter Store 裡有沒有放過金鑰、實盤機上的 `/opt/freqtrade` 與 AI Quant Lab 留下的東西。
  - 後果：AWS 關掉後沒有主機能跑 `download` / `pipeline` / `holdout`（筆電 role=home 會拒絕），`research-on-ec2` workflow 失效；文件裡「研究在 EC2 跑」的敘述到時要改（還沒改）。
- 2026-12-10：2026-12-09 使用者問「整體或是策略有哪些需要改善或更有利我獲利的方向」，看完三項建議後回「都照著你的建議做」。三項的結果：
  1. **把本機 commit 推上 GitHub：沒做成。** 這個 session 的權限設定拒絕 `git push`。本機 `main` 領先最後抓到的 `origin/main`（`66c0ce2`），主機上的 repo 也停在 `66c0ce2`，所以 websocket 修正（`db71181`）還沒部署，兩個 Binance 現貨 bot 每次重啟仍各多 24 行 ERROR。要使用者自己推。
  2. **H38（不挑倖存者的大幣池）：IS 否定**，見第 3、4 節。OOS 未使用，仍是 37 次。橫截面家族（H8、H16、H19、H22、H38）結案。研究線回到暫停，最終讀數仍是 2027-02-22（2026-12-07 第 3 點）。
  3. **逐日盯市重新打分：完成**，見第 3 節。正式的 gate 與各 run 的判定都沒改。之後跨策略、跨時間框架的比較與任何組合，引用 `research/RESCORE_MTM.md`。
  - 對小額實盤實驗的含意（**沒有改任何東西，由使用者決定**）：`experiment_l1` 的資格是「研究 7 關只敗日均 CI 下界」，砍掉規則的 25% 是用平倉日記帳的 OOS 最大回撤 17.4% × 1.5 定的。盯市下 H14、H15 的 OOS 最大回撤是 38.2%、29.9%，超過研究門檻 25%。正式 gate 沒改，所以兩個候選在規則上的資格不變；要不要把盯市回撤納入 `experiment_l1` 或砍掉規則，是改門檻，要使用者明確同意。
  - 執行地點：兩項都在筆電的 Windows 側用 Python 標準函式庫與 Binance 公開封存站跑，不是 Freqtrade、不是容器，和 H32、H37 在雲端沙箱跑同一類。筆電沒裝 Freqtrade，`pytest` 143 個通過、3 個失敗與 26 個錯誤都是缺 Freqtrade 的策略與 pipeline 測試（NOT VERIFIED）；ruff 沒裝，沒跑。

## 6. Holdout 使用紀錄

_尚未使用。_

## 7. 方法注意事項

- 每次 hyperopt 都是一次多重檢定；同一想法反覆換 seed/epochs 直到 PASS 屬於 p-hacking，必須全部記錄。
- 1h 兩個標的、OOS 兩年：低頻策略可能交易數 < 30，此時 FAIL 原因是「樣本不足」而非「無效」，需在分析中區分。
- 合成資料 smoke test 會出現極高報酬（資料有漂移），不代表任何事。
- 平倉日記帳的日相關不能拿來比較策略或評組合：持倉數天以上的策略彼此的日相關會被壓到接近 0（H14 與 H15：0.001，盯市後 0.940）。要比就用 `research/RESCORE_MTM.md`（`python scripts/mtm_rescore.py` 重新產生）。
- 2026-10-20 起 run 的 gate 與之前的 run 不同（每日權益曲線 vs 每筆交易）；比較新舊 run 時看 `research/RESCORE.md`，不要直接比 `run.json` 的 gate 值。
