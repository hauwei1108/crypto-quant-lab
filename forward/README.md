# forward/ — dry-run forward test (研究資料收集，不是升級)

這個目錄凍結策略版本，在 EC2 上用 dry-run 從啟動那天開始累積**真正的樣本外**資料。
每個 bot 登記在 `BOTS.json`（lock、compose 檔、compose project、runtime 目錄），一個 bot 一個 compose project。

| Bot | 策略 | 來源 run | 研究判定 | 市場 | 目錄 |
|---|---|---|---|---|---|
| H14 | TsMomentumV3 v1.0.0 | `20261020-074142_TsMomentumV3` | FAIL（只差日均 CI 下界 −1.94 bp/天） | 24 幣現貨 | `forward/`（`cql-forward`） |
| H15 | TurtleRegimeV2 v1.0.0 | `20261020-074339_TurtleRegimeV2` | FAIL（只差日均 CI 下界 −1.33 bp/天） | 24 幣現貨 | `forward/h15/`（`cql-forward-h15`） |
| H16 | CsMomentumLsV1 v1.0.0 | `20261020-081355_CsMomentumLsV1` | FAIL（7 項 gate 錯 6 項） | 20 個 USDT-M 永續，多空中性，1 倍隔離 | `forward/h16/`（`cql-forward-h16`） |
| H14-Bitget | TsMomentumV3 v1.0.0（同一個檔） | `20261020-074142_TsMomentumV3` | FAIL | **Bitget** 23 幣現貨、1000 USDT | `forward/bitget-h14/`（`cql-forward-bitget-h14`，8085） |
| H15-Bitget | TurtleRegimeV2 v1.0.0（同一個檔） | `20261020-074339_TurtleRegimeV2` | FAIL | **Bitget** 23 幣現貨、1000 USDT | `forward/bitget-h15/`（`cql-forward-bitget-h15`，8086） |
| H23 | IdioJumpFadeV1 v1.0.0 | `20261021-135032_IdioJumpFadeV1` | FAIL（OOS 7 關過 5，IS −7.8%） | 20 個 USDT-M 永續，多空 1 倍隔離 | `forward/h23/`（`cql-forward-h23`，8087）；判準見 `research/proposals/2026-10-22-h23-forward.md`，未啟動 |

兩個 Bitget bot（2026-10-21）是小額實盤實驗（`live/live_gates.json` 的 `experiment_l1`）的**工程檢查**：同一個凍結策略檔，在要上真錢的交易所先 dry-run，
滿 14 天且 ≥ 10 筆平倉、0 錯誤（使用者選的 sim check B）才可能轉真錢。和 Binance forward bot 的差異只有交易所（Bitget 沒有 DASH/USDT，剩 23 對）與
`dry_run_wallet` 1000 USDT（每個 bot 的實盤上限；2026-10-22 從 100 調高，模擬檢查從重啟時重算）。仍是 dry-run、沒有金鑰；`BOTS.json` 用 `TsMomentumV3Bitget` 這類名稱當 key，`strategy` 欄位指向實際策略。
`live_readiness.py` 的「Small-money experiment track」區塊就是這兩個 bot 的判定。

三個 bot 2026-10-21 一起事先登記：同樣的 gate、報告並列，**不能事後挑看起來最好的那個**（三個一起看就是多重比較，
任何一個「看起來不錯」都要打折）。H16 研究上沒有 edge，放上來是當對照組，看前向資料是否和回測一樣差。

以下以 H14 為例說明，H15、H16 規則相同：
- **研究判定是 FAIL**（只差日均報酬 CI 下界，−1.94 bp/天），同一段 OOS 已經用了 19 次。
  所以這**不是** Paper 或實盤候選：`FORWARD_LOCK.json` 的 `promotion_eligible` 是 `false`，
  `scripts/check_safety.py` 擋住把 FAIL run 標成可升級，`live_readiness.py` 的 `research_verdict` gate 也會一直 FAIL。
- 跟 `paper/`（人類專用、`/opt/freqtrade` 的 FreqUI bot）完全分開：自己的 compose project `cql-forward`、
  只在 `/opt/crypto-quant-lab/repo` 內、`dry_run: true`、無 key、記憶體上限 768 MiB。FreqUI/API 只綁 `127.0.0.1`（H14 8082、H15 8083、H16 8084），對外只走 Cloudflare Tunnel + Access。

## 檔案

| 檔案 | 用途 |
|---|---|
| `FORWARD_LOCK.json` | 策略名、版本、`.py` 與 config 的 sha256、來源 run、研究判定 |
| `strategies/TsMomentumV3.py` | 凍結的策略檔（與研究 run 的 sha256 相同） |
| `config.forward.json` | 與 `user_data/config.research.json` 相同的幣池與資金（1000 USDT、24 槽），只改 bot 名稱、`initial_state: running`、資料庫路徑，加上 `api_server`（只供監看；密碼欄位留空） |
| `runtime/`（gitignored，只在 EC2） | sqlite 交易資料庫、log、K 線、`started_at` |

改策略或 config 一律是新版本：新的策略檔與新的 lock，重新開始計天數。

## 網頁介面（FreqUI，2026-10-21 使用者打字同意開啟）

- 每個 bot 的 API 在容器內 8080，compose 只發布到 `127.0.0.1:<ui_port>`（`BOTS.json`），`check_safety.py` 檢查。
- 密碼、JWT secret、ws token 由第一次 `forward-start` 在 EC2 隨機產生，存在 `forward/runtime/api.env`（權限 600、gitignored），
  經 compose `env_file` 以 `FREQTRADE__API_SERVER__*` 注入；三個 bot 共用一組帳密（帳號 `cql-forward`）。
  登入資訊另存一份到私有 S3 `runs/forward-ui-login.txt` 給擁有者下載，不印在 SSM 輸出、不貼聊天。
- 對外：擁有者在 Cloudflare Zero Trust 的 tunnel 加 Public Hostname 指到 `localhost:8082/8083/8084`，套用和現有 FreqUI 相同的 Access 規則。
- 開 API 只改 config 的 `api_server`（交易設定不變），所以 lock 只更新 `config_sha256`，**不重設前向天數**。

## 操作（CQL-Research SSM 固定動作）

| 動作 | 做什麼 |
|---|---|
| `forward-start`（`strategy` = bot 名稱） | 安全檢查 → 第一次啟動時寫該 bot 的 `runtime/started_at` → `docker compose -p <project> up -d` → 90 秒後確認 RUNNING、0 次重啟 |
| `forward-status` | 唯讀：每個 bot 的容器狀態、最後 heartbeat、最近錯誤、log 尾端，加上各容器記憶體/CPU 與 `free -m`（研究工作執行中也能跑） |
| `forward-report` | 在 EC2 跑 `scripts/live_readiness.py`（所有 bot 並列），報告上傳 S3 `runs/forward-report-<時間>.tar.gz` |
| `forward-stop`（`strategy` = bot 名稱） | 只停那個 bot 的 compose project |

不在 `BOTS.json` 的名稱一律拒絕。三個 bot 加研究容器（1.5 GiB 上限）可能超過 t4g.medium 的 4 GiB，所以
`download`、`pipeline`、`holdout` 在主機可用記憶體 < 1600 MB 時拒絕啟動研究容器（結束碼 75），不讓研究工作把共用主機推進 OOM。

## 升級門檻檢查

```bash
python3 scripts/live_readiness.py --out /tmp/report                # 在 EC2 的 repo 目錄，所有 bot
python3 scripts/live_readiness.py --bot TurtleRegimeV2 --out /tmp/r  # 只看一個
```

門檻在 `live/live_gates.json`（`paper_to_l1`），來自 `plans/live-trading-roadmap.md` 第 1 節：

| Gate | 規則 |
|---|---|
| `frozen_files_match_lock` | 策略與 config 的 sha256 = lock |
| `research_verdict` | 來源研究 run 必須 PASS（H14 是 FAIL，所以這條永遠 FAIL） |
| `min_days` / `min_closed_trades` | ≥ 60 天、≥ 30 筆已平倉 |
| `return_in_backtest_band` | dry-run 總報酬落在回測 OOS 所有同長度（天）視窗報酬的 p5–p95 之間 |
| `mean_trade_in_backtest_band` | 每筆平均報酬落在 OOS 所有連續 N 筆（N = dry-run 筆數）平均的 p5–p95 之間 |
| `max_drawdown` | 已平倉權益最大回撤 ≤ OOS 回撤 × 1.5 |
| `bot_errors` / `heartbeat` / `stale_open_orders` | 啟動後 0 筆 ERROR/CRITICAL log、heartbeat ≤ 30 分鐘、沒有超過 24 小時的未成交訂單 |

筆數不到 30 時，兩個報酬比較標 NOT VERIFIED。路線圖原文的「每筆平均報酬差 < 50%」改用回測視窗分布的 p5–p95：
H14 的 OOS 平均 +4.1%/筆、勝率 31%，而且交易集中在少數行情，回測**自己**的連續 30 筆視窗只有 8.5% 落在平均 ±50% 內，
固定 ±50% 等於幾乎一定 FAIL。代價是區間很寬（30 筆時 p5–p95 約 −8.1% 到 +28.6%/筆），所以這條只擋得住明顯走樣，
真正有鑑別力的是回撤、錯誤與天數。要改門檻依 `validation_gates.json` 同樣的規則（MEMORY.md 寫理由、人類在 PR 同意）。

限制：dry-run 的成交是模擬的，報告只能證明訊號與回撤，不能證明實盤滑價；已平倉記帳，沒有逐日盯市。
