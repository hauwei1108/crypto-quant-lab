# forward/ — dry-run forward test (研究資料收集，不是升級)

這個目錄凍結一個策略版本，在 EC2 上用 dry-run 從今天開始累積**真正的樣本外**資料。

- 目前凍結：**H14 TsMomentumV3 v1.0.0**，預設參數，來源 run `20261020-074142_TsMomentumV3`。
- **研究判定是 FAIL**（只差日均報酬 CI 下界，−1.94 bp/天），同一段 OOS 已經用了 19 次。
  所以這**不是** Paper 或實盤候選：`FORWARD_LOCK.json` 的 `promotion_eligible` 是 `false`，
  `scripts/check_safety.py` 擋住把 FAIL run 標成可升級，`live_readiness.py` 的 `research_verdict` gate 也會一直 FAIL。
- 跟 `paper/`（人類專用、`/opt/freqtrade` 的 FreqUI bot）完全分開：自己的 compose project `cql-forward`、
  只在 `/opt/crypto-quant-lab/repo` 內、無 port、`api_server` 關閉、`dry_run: true`、無 key、記憶體上限 768 MiB。

## 檔案

| 檔案 | 用途 |
|---|---|
| `FORWARD_LOCK.json` | 策略名、版本、`.py` 與 config 的 sha256、來源 run、研究判定 |
| `strategies/TsMomentumV3.py` | 凍結的策略檔（與研究 run 的 sha256 相同） |
| `config.forward.json` | 與 `user_data/config.research.json` 相同的幣池與資金（1000 USDT、24 槽），只改 bot 名稱、`initial_state: running`、資料庫路徑；沒有 `api_server` 區塊（不啟用） |
| `runtime/`（gitignored，只在 EC2） | sqlite 交易資料庫、log、K 線、`started_at` |

改策略或 config 一律是新版本：新的策略檔與新的 lock，重新開始計天數。

## 操作（CQL-Research SSM 固定動作）

| 動作 | 做什麼 |
|---|---|
| `forward-start` | 安全檢查 → 第一次啟動時寫 `runtime/started_at` → `docker compose -p cql-forward up -d` → 90 秒後回報狀態 |
| `forward-status` | 唯讀：容器狀態、最後 heartbeat、最近錯誤、log 尾端（研究工作執行中也能跑） |
| `forward-report` | 在 EC2 跑 `scripts/live_readiness.py`，報告上傳 S3 `runs/forward-report-<時間>.tar.gz` |
| `forward-stop` | 只停 `cql-forward` 這個 compose project |

## 升級門檻檢查

```bash
python3 scripts/live_readiness.py --out /tmp/report   # 在 EC2 的 repo 目錄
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
