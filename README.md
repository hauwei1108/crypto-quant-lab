# crypto-quant-lab

Freqtrade 加密貨幣量化研究專案（**僅 Dry-run / Paper Trading**）。
官方 Freqtrade `2026.9`（Docker image `freqtradeorg/freqtrade:2026.9`），不修改核心。
規則與工作方式見 [CLAUDE.md](CLAUDE.md)。

## 研究流程

```
download (EC2) ─► is_default ─► hyperopt (IS only) ─► is_optimized ─► oos ─► oos_stress (2x fee)
                                                                          └─► 7 gates ─► PASS / FAIL
                                                       any crash / missing data ─► NOT VERIFIED
每個 run ─► research/runs/<run_id>/{run.json, summary.md, params.json} + RUNS.md (+ FAILED_STRATEGIES.md)
```

| 期間 | 範圍 | 用途 |
|---|---|---|
| In-sample | 2020-01-01 → 2023-07-01 | 回測 + hyperopt |
| Out-of-sample | 2023-07-01 → 2025-07-01 | 驗證（gates） |
| Holdout | 2025-07-01 → 2026-10-01 | 只在升級 Paper 前用一次 |

成本：手續費 0.10%/邊，壓力測試 0.20%/邊。Gates：OOS 交易數 ≥ 30、OOS 報酬 > 0、PF ≥ 1.1、
MaxDD ≤ 25%、壓力手續費下報酬 > 0、每筆報酬平均值 bootstrap 95% CI 下界 > 0、OOS/IS Sharpe ≥ 0.3。

每個 run 記錄：策略名稱/版本/sha256、git commit、Freqtrade 版本、資料期間（設定值與實際）、
資料檔 sha256、參數、手續費、各階段結果、各 gate 結果與失敗原因。

## 基準策略（long-only, spot, 1h, BTC/USDT + ETH/USDT）

| 策略 | 概念 |
|---|---|
| `EmaTrendV1` | EMA 快慢線交叉 + EMA200 趨勢過濾 |
| `BollingerMeanReversionV1` | 跌破布林下軌 + RSI 超賣，回到中軌或 RSI 高位出場 |
| `DonchianBreakoutV1` | 收盤突破前 N 根高點 + 量能放大，跌破前 M 根低點出場 |

## 使用方式

```bash
# 開發 / CI（合成資料，不需網路連 Binance）
pip install -r requirements-dev.txt
python scripts/check_safety.py && ruff check . && pytest

# EC2：/opt/crypto-quant-lab/repo（官方 Docker image）
python3 scripts/research.py download
python3 scripts/research.py pipeline EmaTrendV1 --no-hyperopt --hypothesis "baseline defaults"
python3 scripts/research.py pipeline EmaTrendV1 --epochs 200 --hypothesis "..."
```

## 目錄

- `user_data/` — 研究 config 與策略
- `scripts/` — `research.py`（研究 CLI）、`check_safety.py`、`make_synthetic_data.py`
- `research/` — 研究記憶、失敗策略、run 紀錄、期間與 gates 設定
- `paper/` — 凍結的 Paper Trading 策略（僅人類修改）
- `deploy/` — AWS OIDC + SSM 部署**規格（尚未部署）**
- `.claude/skills/` — `research-run`、`new-strategy`、`research-memory`

## 狀態

| 項目 | 狀態 |
|---|---|
| 專案結構、策略、測試、CI | 已建立 |
| 真實行情下載 | NOT VERIFIED（需在 EC2 執行） |
| 真實資料回測 / 驗證 | NOT VERIFIED（需在 EC2 執行） |
| AWS OIDC + SSM | 僅規格，尚未部署 |
| Paper Trading 策略 | 尚未指定 |
