# live/ — 小額實盤實驗（買資料，不是投資）

> 狀態：**規則草案，尚未啟用**。這個目錄目前只有門檻與流程；沒有任何實盤 config、金鑰或部署。
> 2026-10-21 使用者同意開這條路（交易所 Bitget）。`experiment_l1` 與 CLAUDE.md 規則 1 的例外都要使用者在 PR 明確同意。

## 兩條路

| 路線 | 條件 | 結果 |
|---|---|---|
| `paper_to_l1`（不變） | 研究判定 PASS + 模擬 60 天 / 30 筆 + 回撤、錯誤等 | 已證明的策略，之後可依 `l1_to_l2` 加碼 |
| `experiment_l1`（新增） | 研究七關中除了「日均 CI 下界」以外都 PASS + Bitget dry-run 工程檢查 PASS | 小錢買資料，**研究判定仍是 FAIL**，不加碼 |

候選：H14 TsMomentumV3、H15 TurtleRegimeV2（兩者都只敗 CI 下界）。兩個一起上、同一套規則，不事後挑。

## 事先寫死的規則（`live_gates.json` → `experiment_l1`）

| 項目 | 規則 |
|---|---|
| 帳戶 | 每個 bot 一個 Bitget **現貨**子帳戶，主帳戶的錢不進來 |
| 資金 | 每個 bot ≤ 1000 USDT，合計 ≤ 2000 USDT；槽數不改（1000 / 24 ≈ 41.7 USDT 一槽）。2026-10-22 使用者從 100 / 200 調高：100 USDT 時 H14 高波動幣的部位低於 Bitget 最小下單額（約 1.31 USDT）被略過 |
| 模擬檢查 | 使用者在 PR 選：A = 60 天且 30 筆；B（建議）= 14 天且 10 筆。都要 0 錯誤、心跳 ≤ 30 分、無卡單 |
| 總虧損上限 | 子帳戶虧掉起始資金 25%（1000 USDT 時 = 250 USDT）→ 全平、停機、實驗判 FAIL，同版本不再上真錢 |
| 每日虧損上限 | 24 小時內虧 5% → 停新倉 24 小時 |
| 下單錯誤 / 對帳不一致 | 一次就停新倉，通知使用者 |
| 滑價 | 30 筆後平均 > 0.20%/邊（回測壓力手續費的假設）→ 停 |
| 檢討 | 90 天或 30 筆，先到先算 |

## 金鑰與真錢開關（設計，尚未實作）

- git 裡永遠是 `dry_run: true`、沒有金鑰。`check_safety.py` 不放寬。
- 金鑰（API key、secret、passphrase）與開關 `dry_run=false` 只放在 AWS SSM Parameter Store（`SecureString`，路徑 `/cql-live/<bot>/...`），**使用者本人在 AWS 主控台貼上**。
- EC2 啟動實盤 bot 時讀參數，以 `FREQTRADE__EXCHANGE__KEY` / `__SECRET` / `__PASSWORD` / `FREQTRADE__DRY_RUN` 注入容器；沒有開關參數就一律 dry-run。
- Claude 用的兩個身分（`cql-claude-research`、GitHub 的 `cql-github-research`）在 CloudFormation 範本裡對 `/cql-live/*` 明確 Deny（`NeverLiveSecrets`）：讀、寫、刪都不行。
- 還擋不住的路：EC2 的 instance role 本來就能讀參數（實盤 bot 啟動時要用），而 EC2 上跑的是 repo 裡的腳本。所以 CI 的 `live-guard`：任何 PR 改到 `live/`、`deploy/`、`.github/workflows/` 或 `CLAUDE.md`，**必須由使用者加上 label `live-change-approved`** 才會綠燈。Claude 不加這個 label；這是流程上的鎖，不是技術上不可能，使用者 merge 前請看一眼這類 PR 有沒有讀 `/cql-live/` 或印出環境變數。
- Bitget API：只開現貨交易與讀取，**不開提幣**，綁 EC2 的固定 IP。

## Bitget 和回測的差異（要誠實看待）

| 項目 | 回測 | Bitget | 狀態 |
|---|---|---|---|
| 資料來源 | Binance K 線 | Bitget 成交 | 訊號可能不同 |
| 交易對 | 24 對 | 23 對（**沒有 DASH/USDT**） | 2026-10-21 公開 API 查證 |
| 手續費 | 0.10%/邊（壓力 0.20%） | 公開 API 列 0.10–0.20%/邊，帳戶實際費率要登入看 | NOT VERIFIED |
| 流動性 | 假設成交無滑價 | ONT、QTUM、WIN、NEO、VET 等 24 小時成交只有數千到數萬 USDT，WIN 價差約 1.2% | 單一時點快照 |
| freqtrade | 2026.9 | 官方支援 Bitget 現貨（market、limit、交易所端停損），需 passphrase | 官方文件；EC2 實跑 NOT VERIFIED |

結果只代表「這個凍結版本在 Bitget 上」，不能反推回 Binance 回測。
