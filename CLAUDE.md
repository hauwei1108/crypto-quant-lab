# crypto-quant-lab — Claude Code 工作指南

Freqtrade 加密貨幣量化**研究**專案。目標是可重複、可稽核的研究流程：
資料下載 → 回測 → Hyperopt（樣本內）→ 樣本外驗證 → 統計 gate → 研究紀錄。
本專案**預設只做 Dry-run / Paper Trading**。唯一例外是絕對規則 1 底下的「小額實盤實驗」（買資料，不是投資）。

## 絕對規則（違反任何一條都必須停止並回報）

1. **永遠 Dry-run，不加槓桿**：所有 config `dry_run: true`；`trading_mode` 只能是 `spot`，或 `futures` 搭配 `margin_mode: isolated`（研究多空用，2026-10-20 人類同意）。期貨策略的 `leverage()` 只能回傳 1。不得啟用 Live Trading，不得加入真實交易所 API Key。
   - **唯一例外：小額實盤實驗**（2026-10-21 人類授權，2026-10-22 人類把金額改為每 bot 1000 USDT；門檻與砍掉規則見 `live/live_gates.json` 的 `experiment_l1`、流程見 `live/README.md`）。範圍只限 `experiment_l1.candidates` 裡的凍結策略、Bitget **現貨**、每個 bot 一個專用子帳戶、每個 bot ≤ 1000 USDT、合計 ≤ 2000 USDT、不加槓桿、API 金鑰不開提幣並綁 EC2 IP。這條路的研究判定仍是 FAIL，不得改標或宣稱策略已證明有效；不得加碼。
   - git 裡所有 config 仍然是 `dry_run: true`、沒有金鑰。轉成真錢的開關（`FREQTRADE__DRY_RUN=false`）與金鑰**只存在 AWS SSM Parameter Store**，由人類本人建立。AI 不得建立、讀取、輸出或轉貼金鑰，不得替人類寫入這個開關。AI 可以寫監控、風控、報表與 dry-run 部署，也可以在砍掉規則觸發或人類要求時停掉實盤 bot。
2. **不提交機密**：密碼、Token、JWT、API Key、`.env` 一律不進 git。需要時用環境變數 `FREQTRADE__...` 在 EC2 上注入。
3. **不修改 Freqtrade 核心**：只用官方 Docker image `freqtradeorg/freqtrade:2026.9`（CI 用 `freqtrade==2026.9`）。不 fork、不 patch、不 monkeypatch（`tests/offline_markets.py` 僅限測試）。
   - **FreqAI 例外（2026-10-21 人類同意）**：研究機（`etc/role = research`）上，使用 FreqAI 的策略可以用同版本的官方 FreqAI image `freqtradeorg/freqtrade:2026.9_freqai`（CI 用 `freqtrade[freqai]==2026.9`）。實盤機和 forward / 實盤 bot 仍只用 `2026.9`；FreqAI 策略要上模擬或實盤，另由人類明確同意。
4. **只動本專案的東西**：EC2 上只能動 `/opt/crypto-quant-lab`。不得執行影響其他容器的指令（`docker system prune`、`docker stop $(docker ps -q)`、對其他 compose project 的 `down/restart`）。AI Quant Lab 已於 2026-10-21 由人類宣告棄用，它的容器與資源只由人類自己停止、刪除，AI 不動。
   - **兩台分工（2026-10-21 人類決定）**：i-0505322df6b72ab44（t4g.medium）是**實盤機**，只跑 forward / 小額實盤 bot；研究容器（download、pipeline、holdout）在**研究機**跑（`deploy/cloudformation/cql-research-box.yaml`，x86、閒置 60 分鐘自動關機）。主機用 `/opt/crypto-quant-lab/etc/role`（`live` / `research`）標示，入口腳本會拒絕跑錯機器的動作。研究機上線、且實盤機寫上 `role=live` 之前，照舊共用一台。
5. **不修改 Paper Trading 策略**：`paper/` 目錄（含 `PAPER_LOCK.json`）只有人類可以修改。AI 不得編輯、不得部署到 `/opt/freqtrade`。
6. **不開 PR，留下可追蹤的 commit**（2026-12-07 人類決定，取代原本的「分支 → PR → CI 通過 → 人類 merge」）：改動直接 commit 到 `main`，commit 訊息寫清楚改了什麼、為什麼、驗證了什麼與沒驗證什麼（PASS / FAIL / NOT VERIFIED）。
   - 動真錢、放寬 gate、改本檔的絕對規則這三類，commit 前仍要人類明確同意（2026-11-11 人類決定）。
   - CI 的 `paper-guard`、`live-guard` 只在 PR 時執行，直接 commit 不會經過它們。動到 `live/`、`deploy/`、`.github/workflows/` 或本檔時，在 commit 訊息註明；`paper/` 仍只有人類可改（規則 5）。
   - `research-on-ec2` workflow 仍會自己開 PR 帶回 run 紀錄，那是 workflow 的機制，不受這條影響。
7. **FreqUI 8081 不對外**：compose 的 `ports` 只能綁 `127.0.0.1`。對外只走 Cloudflare Tunnel + Access。
8. **誠實標示結果**：每項測試/驗證結果必須標示 **PASS / FAIL / NOT VERIFIED**。沒實際跑過的就是 NOT VERIFIED。合成資料的 smoke test 不是研究證據。未取得 AWS 授權並實際執行前，不得宣稱已部署或已完成雲端回測。
9. **Holdout 不可隨意使用**：`holdout` 區間只在提議升級 Paper 策略時使用，需 `--confirm-holdout` 並寫入 `research/MEMORY.md` 的 Holdout 使用紀錄。

## 專案結構

```
CLAUDE.md                     本檔
docker-compose.research.yml   研究用 one-shot 容器（project: cql-research，無 port，1.5 GiB / 1 CPU 上限）
user_data/
  config.research.json        研究 config（dry-run、spot、Binance、USDT、24 個交易對見 splits.json、無 key）
  config.research.futures.json 期貨研究 config（dry-run、USDT-M 永續、1 倍隔離保證金、無 key）；can_short = True 的策略自動使用
  strategies/<Name>V<n>.py    策略；檔名 = 類別名；version() 回傳 semver
scripts/
  research.py                 研究 CLI（download / pipeline / backtest / index），只用標準函式庫
  check_safety.py             安全檢查（CI 與每次研究前自動執行）
  bot_dashboard.py            forward bot 的本機終端機狀態表（唯讀；筆電上 `python scripts\bot_dashboard.py --watch`）
  bot_dashboard_app.py        同一份狀態的桌面視窗（雙擊桌面捷徑；多一顆「啟動 bot」按鈕，見 deploy/home/README.md）
  make_synthetic_data.py      CI 用合成行情
research/
  MEMORY.md                   研究記憶：已確認事實、假說、決策、holdout 紀錄  ← 每次研究前必讀
  FAILED_STRATEGIES.md        失敗策略與原因（自動追加 + 人工分析）
  RUNS.md                     所有 run 的索引（自動產生）
  runs/<run_id>/              每次 run 的 run.json、summary.md、params.json
  splits.json                 固定的資料期間（IS / OOS / holdout）與交易成本
  validation_gates.json       樣本外驗證門檻
paper/                        凍結的 Paper Trading 策略（僅人類修改）
forward/                      dry-run 前向測試 bot 的凍結策略（BOTS.json 登記；H14 在 forward/，H15、H16 在 forward/h15、h16）；EC2 compose project cql-forward*，不是 Paper 升級
docker-compose.forward*.yml   前向測試 bot，一個 bot 一個檔（常駐、FreqUI 只綁 127.0.0.1:8082–8084、768 MiB / 0.5 CPU）
live/live_gates.json          模擬 → 實盤升級門檻與小額實驗門檻 experiment_l1（scripts/live_readiness.py 檢查）
live/README.md                小額實盤實驗：範圍、砍掉規則、金鑰流程（金鑰只在 SSM，不進 git）
deploy/                       AWS OIDC + SSM 部署（實盤機 cql-research-access、研究機 cql-research-box、實盤機告警 cql-live-alerts 三個 stack）
  home/                       家用主機（Owner 筆電的 WSL `cql-crypto`，role=home）：forward bot 從 2026-12 起在這裡跑，指令走 forward-on-home.yml 自架 runner（見 deploy/home/README.md）
tests/                        pytest：策略契約、lookahead、smoke backtest、pipeline e2e、安全檢查
```

## 常用指令

```bash
# 本機 / CI（需 pip install -r requirements-dev.txt）
python scripts/check_safety.py
pytest
ruff check .

# EC2（/opt/crypto-quant-lab，官方 Docker image）
python3 scripts/research.py download
python3 scripts/research.py pipeline EmaTrendV1 --hypothesis "..." [--epochs 200] [--no-hyperopt]
python3 scripts/research.py backtest EmaTrendV1 --split out_of_sample --params research/runs/<id>/params.json
python3 scripts/research.py index
```

`research.py` 結束碼：0 = PASS、1 = FAIL、2 = NOT VERIFIED。

Windows 本機跑 `pytest` 要先設 `PYTHONUTF8=1`：Windows 的預設編碼不是 UTF-8，測試用 `read_text()` 讀含中文的檔案會失敗（Linux、CI 不受影響）。

## 環境限制（重要）

- **Claude Code Cloud 沙箱與 GitHub Actions 無法連線 Binance**（api.binance.com 被擋 / 美國 IP 回 451）。
  因此真實行情下載與真實回測**只能在 EC2（ap-east-2）執行**。在沙箱或 CI 內只能跑合成資料 smoke test。
- 在 Claude Code Cloud 中，研究結果只能來自 EC2 產生、並以 PR 提交回來的 `research/runs/*`。不得自行捏造或推估回測數字。
- 實盤機是 t4g.medium（4 GiB，ARM）；研究機預設 t3.xlarge（16 GiB，x86，平常關機，workflow 跑研究時自動開機）。研究容器在研究機放寬到 8 GiB / 2 CPU（其他主機仍限 1.5 GiB / 1 CPU）、hyperopt 預設 `-j 1`，一次只跑一個研究容器。

## 研究工作流程

使用專案 Skills（`.claude/skills/`）：

- `research-run`：執行或規劃一次完整研究（pipeline）並解讀結果
- `new-strategy`：新增策略或策略新版本
- `research-memory`：讀寫研究記憶、記錄失敗原因

核心原則：

- 先讀 `research/MEMORY.md` 與 `research/FAILED_STRATEGIES.md`，不要重複已失敗的方向。
- 每次 run 都要有 `--hypothesis`。
- **策略邏輯一改就是新版本**：新類別/新檔案（`EmaTrendV2`），不要修改已有研究紀錄的版本。只改註解/格式可以 bump patch 版本。
- 不准為了讓結果 PASS 而放寬 `validation_gates.json` 或改 `splits.json`；若真的需要，先在 MEMORY.md 寫明理由並由人類明確同意。
- Hyperopt 只在 in-sample 跑；OOS 只用來驗證，不可回頭依 OOS 結果調參後再宣稱 OOS PASS（那等於把 OOS 變成 IS）。

## 回報格式

完成工作時列出：

| 項目 | 結果 | 證據 |
|---|---|---|
| 例：pytest | PASS | 36 passed（本機 / CI run 連結） |
| 例：EC2 真實回測 | NOT VERIFIED | 尚未取得 AWS 授權 |
