# Freqtrade 社群調查摘要（2026-10-19）

網路資料是參考，不是研究證據。標 *unverified* 的項目沒能從原始頁面確認。
freqtrade.io 當時無法解析，官方文件改讀 GitHub 上的原始檔（`freqtrade/freqtrade` `develop/docs/*.md`）。

## 對本專案有用的教訓

| 教訓 | 對我們的意義 | 來源 |
|---|---|---|
| Lookahead 常見來源：`shift(-n)`、`populate_*` 內 `.iloc[]`、整欄 `.mean()/.min()/.max()`、高時間框架直接 `merge` | 已由 `tests/test_strategies.py` 截斷測試涵蓋；未來用 informative pair 時要改用 `merge_informative_pair` 並擴充測試 | docs/lookahead-analysis.md、docs/strategy-customization.md |
| 官方 strategies repo 的 `lookahead_bias/` 資料夾收錄了實際案例（整段資料 min/max 正規化、`MinMaxScaler.fit_transform`） | 不要拿社群策略的回測數字當基準 | https://github.com/freqtrade/freqtrade-strategies/tree/main/user_data/strategies/lookahead_bias |
| EMA 類指標需要足夠暖機，`startup_candle_count` 不足會讓結果漂移 | 4h 策略最長窗口控制在 300 根（資料起點限制） | docs/recursive-analysis.md |
| 回測假設：停損先於 ROI 判斷、K 線內「先低後高」；停損出場另扣 2 倍手續費；4h 內部路徑很粗 | 4h 策略停損設寬、ROI 關閉，以訊號出場為主；未來可考慮 `--timeframe-detail 1h` | docs/backtesting.md |
| Hyperopt 報酬通常在 500–1000 epochs 後趨平，不同 random state 結果不同；官方提醒過度精細參數會過擬合 | 維持 random_state 42、只優化少數訊號參數、先跑 no-hyperopt 基準 | docs/hyperopt.md |
| Hyperopt 在單一 CPU 核心可能當掉 | EC2 用 `-j 1`，第一次完整 hyperopt 時注意 | docs/hyperopt.md |
| 社群策略多半附帶小樣本 hyperopt 出來的 ROI/停損表（例：Supertrend.py 自稱「not validated」、MultiMa.py 只有 18 筆交易） | 不直接採用社群參數 | freqtrade-strategies repo 原始碼 |
| NostalgiaForInfinity 要求 5m、40–80 個交易對、6–12 筆同時持倉 | 與本專案（2 個交易對、低頻）設定相反，不適用 | https://github.com/iterativv/NostalgiaForInfinity |
| 部落格個案：150 epochs hyperopt 的樣本外表現比預設參數差約 4 倍 | 印證先跑預設參數基準 *(unverified, anecdote)* | https://stardance.hackclub.com/projects/17999 |

## 候選方向與採用情況

| 方向 | 參考 | 本專案 |
|---|---|---|
| Donchian / Turtle 突破 + 長期趨勢過濾 | 公開交易規則；TradingView 腳本（授權 *unverified*，未參考程式碼） | `TurtleRegimeV1`（H4） |
| 上升趨勢中的 RSI / 布林回檔買進 | freqtrade-strategies `BbandRsi.py`（GPL-3.0，僅參考想法） | `TrendPullbackV1`（H5） |
| 時間序列動能 / 價格在長均線之上才持有 | 學術文獻（Moskowitz, Ooi & Pedersen 2012）；部落格績效數字 *unverified* | `TsMomentumV1`（H6） |
| 4h EMA 交叉 + 日線 EMA200 過濾 | freqtrade-strategies `TrendRiderStrategy.py`（GPL-3.0） | 暫緩：需 informative pair 測試支援 |
| 多重 Supertrend 確認 | freqtrade-strategies `Supertrend.py`（GPL-3.0） | 暫緩：與 H4 同屬趨勢突破，先看 H4 結果 |

## 授權

- freqtrade/freqtrade-strategies 與 NostalgiaForInfinity 均為 **GPL-3.0**。複製或改寫其程式碼會使該檔案成為 GPL 衍生作品。
- 本專案策略一律自行實作通用想法，並在 docstring 註明靈感來源，不複製第三方程式碼。
- strat.ninja、Reddit、Discord 當時無法取得，未引用。

## 2026-10-20 補充調查（9 個策略都 FAIL 之後）

docs.freqtrade.io、strat.ninja、quantpedia.com 在沙箱 DNS 無法解析；Freqtrade 文件改讀 GitHub 原始檔。績效數字都是來源自稱，未重現。

| 資源 | 授權 | 重點 |
|---|---|---|
| [freqtrade-strategies](https://github.com/freqtrade/freqtrade-strategies) | GPL-3.0 | README 自稱只是起點，無驗證 |
| [NostalgiaForInfinity](https://github.com/iterativv/NostalgiaForInfinity) | GPL-3.0 | 5m 高頻，不適用本專案成本設定 |
| [FreqAI 文件](https://github.com/freqtrade/freqtrade/blob/develop/docs/freqai.md) | GPL-3.0 | ML 框架，範例策略只是功能示範 |
| [awesome-freqtrade](https://github.com/just-nilux/awesome-freqtrade) | 未標示 | Discord 程式片段合集，無策略 |
| [strategy-callbacks.md](https://github.com/freqtrade/freqtrade/blob/develop/docs/strategy-callbacks.md) | GPL-3.0 | `custom_stake_amount`（部位大小）、`adjust_trade_position`（加減碼） |

文獻（只讀摘要）：

- Grobys et al. 2025（FMPM）：加密動能崩跌嚴重，波動率管理能降低崩跌。https://link.springer.com/article/10.1007/s11408-025-00474-9
- Zarattini, Pagani & Barbon 2025（SFI RP 25-80）：多週期 Donchian 組合 + 25% 年化波動目標；自稱扣費 Sharpe > 1.5 *(unverified)*，且用到最高 2 倍槓桿（現貨做不到）。https://ideas.repec.org/p/chf/rpseri/rp2580.html
- Baur et al. 2019（FRL 31）：加密的日曆效應不穩定，會隨時間消失。
- Kozlowski et al. 2020：短期反轉主要在小型、低流動性幣；Zaremba et al. 2021 指大型幣日頻反而是動能。對我們 6 個大型幣，反轉的先驗弱。
- 沒找到「現貨 long-only 風險調整後穩定贏過持有」的可靠證據；看起來贏的多半靠波動率縮放或槓桿。
