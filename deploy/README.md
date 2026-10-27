# 部署規格：GitHub Actions → AWS OIDC → SSM → EC2

> **2026-10-21 更新：拆成兩台（第 12 步）。** 實盤機 i-0505322df6b72ab44 只跑 forward / 實盤 bot；研究機另開（`cloudformation/cql-research-box.yaml`）。
>
> **原始狀態說明：workflow 已放進 `.github/workflows/`，AWS 端尚未部署。**
> `research-on-ec2` workflow 已在 repo 中，但 AWS 資源、角色、SSM 文件、S3 bucket 與 GitHub environment 都還沒建立；
> 在完成第 4 節之前，手動觸發只會在 preflight 步驟失敗（不會呼叫 AWS）。
> 下面所有 AWS 項目，在人類用自己的 AWS 權限實際執行之前，一律視為 **NOT VERIFIED**。

## 1. 目標環境（依提供資訊，未獨立查證）

| 項目 | 值 |
|---|---|
| Region | ap-east-2（台北） |
| Instance | i-0505322df6b72ab44，t4g.medium（4 GiB），Amazon Linux 2023 arm64 |
| Docker / Compose | 已安裝 / v2.40.3 |
| Paper Trading + FreqUI | `/opt/freqtrade`（webserver 模式，`dry_run: true`）；FreqUI 經 Cloudflare Tunnel + Access 對外 |
| 共用者 | AI Quant Lab（2026-10-21 人類宣告棄用，由人類自己停止與刪除；本專案流程仍不碰） |
| 研究機（第 12 步） | `cql-research-box` stack，t3.xlarge（16 GiB，x86_64），Amazon Linux 2023，平常關機 |

## 2. EC2 上的隔離設計

| | 研究（本 repo） | Paper Trading（現有） | AI Quant Lab |
|---|---|---|---|
| 目錄 | `/opt/crypto-quant-lab/{repo,results,bin,etc}` | `/opt/freqtrade` | 不變 |
| Compose project | `cql-research`（一次性 `run --rm`） | 現有 project | 不變 |
| Port | 無 | `127.0.0.1:8081` → Cloudflare Tunnel | 不變 |
| 資料 / 結果 | `repo/user_data/{data,backtest_results,hyperopt_results}` | `/opt/freqtrade/user_data` | — |
| 策略來源 | `repo/user_data/strategies`（研究版本） | 只用 `paper/` 中凍結的版本（人工複製） | — |
| 資源 | 同時只跑 1 個容器（`flock`），1.5 GiB、1 CPU，hyperopt `-j 1` | 常駐 Bot | — |
| 誰可以變更 | SSM 文件 `CQL-Research`（固定動作） | **只有人類** | **本專案任何流程都不碰** |

研究容器的限制：

- 不掛載 `/opt/freqtrade`；
- 不對外開 Port；
- 不執行 `docker stop/rm/prune` 或 `compose down`。

`scripts/check_safety.py` 在 CI 中、以及每次研究前都會執行。它會擋下以下 compose 設定：

- Port 綁定在 127.0.0.1 以外；
- 掛載主機的絕對路徑或 `docker.sock`；
- 使用 host 網路。

## 3. 存取路徑（最小權限）

```
workflow_dispatch（只限 main 分支；GitHub Environment "aws-research"，需指定審核人）
  └─ OIDC token  sub = repo:hauwei1108@56538181/crypto-quant-lab@1425305902:environment:aws-research
                 （GitHub 新格式，含 owner/repo 數字 id；舊格式 repo:hauwei1108/crypto-quant-lab:environment:aws-research 也接受）
      └─ sts:AssumeRoleWithWebIdentity → IAM 角色 cql-github-research（最長 6 小時，配合 SSM 的 6 小時上限）
          ├─ ssm:SendCommand   只能用文件 CQL-Research，只能對實盤機 i-0505322df6b72ab44 與研究機（ResearchInstanceId）
          ├─ ec2:StartInstances 只能開研究機那一台（它閒置會自己關機）；Describe* 唯讀
          ├─ ssm:GetCommandInvocation / List*（唯讀）
          ├─ s3:GetObject      artifacts bucket 的 runs/*、ssm-output/*
          └─ 明確 Deny：AWS-* 文件（AWS-RunShellScript 等）、Start/ResumeSession、
                         Automation、Create/UpdateDocument、PutParameter、ec2 的 Run/Stop/Terminate/Modify/Create/Delete 等、
                         開研究機以外的 instance、iam:*、/cql-live/* 金鑰
CQL-Research 文件（Command，schema 2.2）
  └─ action ∈ {status, sync, download, pipeline, holdout, rescore, self-update, forward-start, forward-stop, forward-status, forward-report}；gitSha ^[0-9a-f]{40}$；
     strategy ^[A-Z][A-Za-z0-9]{2,63}$；sourceRun `none` 或 run id；epochs ^[1-9][0-9]{0,3}$；hypothesis 限安全 ASCII 字元
  └─ 只執行 /opt/crypto-quant-lab/bin/cql-ssm-entry（root 擁有，人工安裝）
        ├─ 重新驗證所有參數
        ├─ 拒絕不在 origin/main 上的 commit（只執行經 PR 審核的程式碼）
        ├─ 以 ec2-user 身分執行，flock 保證同時只有一個工作
        └─ 把 research/runs/<run_id> 打包上傳 S3 → workflow 開 PR 帶回紀錄
```

**沒有任何公開入口，也沒有可執行任意指令的路徑：**

- 這個角色不能使用 `AWS-RunShellScript`；
- 不能開 Session；
- 不能修改 SSM 文件；
- 在主機上執行的程式碼，僅限經 PR 審核並合併進 `main` 的內容。

檔案：

- `cloudformation/cql-research-access.yaml`：IAM 角色、SSM 文件、artifacts bucket，以及可選的 instance 附加權限。cfn-lint 檢查結果為 0 errors / 0 warnings（ap-east-2）。
- `ec2/cql-ssm-entry.sh`：SSM 文件呼叫的入口腳本。
- `../.github/workflows/research-on-ec2.yml`：手動觸發的 workflow（只限 `main`、需 `aws-research` environment 審核）。動作：`status`、`sync`、`download`、`pipeline`、`holdout`（把一個已記錄 run 的凍結策略在 holdout 區間跑一次，需 `source_run`；holdout 只能看一次，見第 4 節第 11 步）、`rescore`（用 EC2 上保留的回測結果檔重新打分既有 run，不重跑回測，會開一個 `research/rescore-<時間>` PR），以及前向測試 bot 的 `forward-start`、`forward-stop`、`forward-status`、`forward-report`（見第 4 節第 9 步）。缺少 environment 變數時會在 preflight 直接失敗並列出缺項。

## 4. 啟用檢查清單（人工依序執行）

每一步都需要 AWS 或 GitHub 管理權限。完成後請記錄在 `research/MEMORY.md`。

1. **確認前置條件（唯讀檢查）：**
   - instance 有掛 IAM instance profile，且含 `AmazonSSMManagedInstanceCore`；
   - 在 SSM Fleet Manager 中顯示為 *Online*；
   - `ec2-user` 在 `docker` 群組內；
   - `python3 --version` ≥ 3.9，已安裝 `git`；
   - AWS 帳號是否已有 `token.actions.githubusercontent.com` OIDC provider（IAM → Identity providers）。
2. **建立 EC2 目錄結構**（除註明外，以 ec2-user 執行）：
   ```bash
   sudo mkdir -p /opt/crypto-quant-lab/{bin,etc,results} && sudo chown ec2-user: /opt/crypto-quant-lab /opt/crypto-quant-lab/results
   # 給私有 repo 用的唯讀 deploy key（GitHub → repo → Settings → Deploy keys，不要勾寫入權限）
   ssh-keygen -t ed25519 -N '' -f ~/.ssh/cql_deploy && cat ~/.ssh/cql_deploy.pub
   GIT_SSH_COMMAND='ssh -i ~/.ssh/cql_deploy' git clone git@github.com:hauwei1108/crypto-quant-lab.git /opt/crypto-quant-lab/repo
   git -C /opt/crypto-quant-lab/repo config core.sshCommand 'ssh -i ~/.ssh/cql_deploy'
   sudo install -o root -g root -m 0755 /opt/crypto-quant-lab/repo/deploy/ec2/cql-ssm-entry.sh /opt/crypto-quant-lab/bin/cql-ssm-entry
   ```
3. **在 EC2 上手動試跑**（在啟用任何自動化之前）：
   ```bash
   cd /opt/crypto-quant-lab/repo
   python3 scripts/check_safety.py
   docker compose -f docker-compose.research.yml pull
   python3 scripts/research.py download
   python3 scripts/research.py pipeline EmaTrendV1 --no-hyperopt --hypothesis "baseline defaults"
   docker ps   # 確認 /opt/freqtrade 與 AI Quant Lab 的容器仍在執行
   ```
4. **部署 CloudFormation stack**（Console 或 CLI，region ap-east-2）。參數：
   - `CreateOidcProvider=true`：只有在第 1 步確認帳號裡沒有 OIDC provider 時才設；
   - `InstanceRoleName=<instance 角色名稱>`：會在這個角色上附加一條 S3 PutObject 權限（只增加、不修改既有權限）。因為角色與 AI Quant Lab 共用，請先與 AI Quant Lab 的負責人確認。

   部署完成後執行：`echo <ArtifactsBucketName> | sudo tee /opt/crypto-quant-lab/etc/artifacts-bucket`
5. **GitHub 設定：**
   - 建立 environment `aws-research`：審核人設為 `hauwei1108`，Deployment branches 只允許 `main`；
   - 在這個 environment 設定變數：`CQL_AWS_ROLE_ARN`、`CQL_ARTIFACTS_BUCKET`、`CQL_INSTANCE_ID=i-0505322df6b72ab44`；
   - Settings → Actions：允許 GitHub Actions 建立 PR；
   - `main` 分支保護：要求透過 PR，且 CI（`safety`、`paper-guard`、`host-compat`、`test`）必須通過。
6. 第一次觸發：GitHub → Actions → `research-on-ec2` → Run workflow（branch 選 `main`），`action=status`，在 environment 審核畫面按 Approve。
   成功後依序試 `sync` → `download` → `pipeline`（`no_hyperopt=true` 先跑 baseline）。
   `pipeline` 完成後 workflow 會開一個 `research/<run_id>` PR，並自動觸發該分支的 CI（GITHUB_TOKEN 開的 PR 不會自動跑 CI，所以改用 `workflow_dispatch` 觸發）。
   需要 Settings → Actions → General → Workflow permissions 勾選 *Allow GitHub Actions to create and approve pull requests*。

7. **入口腳本更新（self-update）：** 更新 `deploy/ec2/cql-ssm-entry.sh` 並合併到 `main` 後，執行 `research-on-ec2`、`action=self-update`。SSM 文件會：
   - 確認該 commit 已在 `origin/main` 上；
   - 把 checkout 裡被本機修改的檔案先 stash（之後用 `git stash list` 找得回來）；
   - 從該 commit 以 root 安裝入口腳本。

   這個動作在 2026-10-19 經擁有者同意加入，代價是「合併到 main 的程式碼可以更新 EC2 上以 root 執行的入口腳本」，範圍只限 `/opt/crypto-quant-lab`。

8. **Claude Code 專用身分（`cql-claude-research`）：** stack 參數 `CreateClaudeUser=true`（預設）會建立 IAM user `cql-claude-research`，權限與 `cql-github-research` 相同（只能對這台 EC2 送 `CQL-Research` 固定動作、讀 bucket 的 `runs/*` 與 `ssm-output/*`，明確 Deny shell、session、IAM、EC2）。stack 不建立金鑰：由人類在 IAM 主控台替這個 user 建一把 access key，存成 Claude 雲端環境的 secret `CQL_AWS_ACCESS_KEY_ID`、`CQL_AWS_SECRET_ACCESS_KEY`（不進 git、不貼在聊天裡）。Claude 執行後由 Claude 自己開 PR 帶回紀錄，merge 仍由人類決定。

   這個身分在 2026-10-20 經擁有者同意加入，代價是「Claude 執行 EC2 研究動作不需要 GitHub environment 審核」；SSM 文件只接受固定動作、只跑 `origin/main` 上的程式碼，範圍不變。撤銷：停用或刪除 access key，或以 `CreateClaudeUser=false` 更新 stack。

9. **前向測試 bot（`forward-*` 動作，2026-10-20 加入）：** SSM 文件的 `action` 允許值加了 `forward-start`、`forward-stop`、`forward-status`、`forward-report`。需要人類做一次：
   - CloudFormation → 這個 stack → Update → Replace current template → 上傳 main 上的 `cloudformation/cql-research-access.yaml`，參數全部沿用 → 提交（只會更新 `CQL-Research` 文件的新版本，不動 IAM 與 bucket）。
   - 之後由 Claude 或 workflow 執行 `self-update`（安裝新的入口腳本），再執行 `forward-start`。
   這些動作只操作 `forward/BOTS.json` 登記的 compose project `cql-forward*`（每個 bot 一個 `docker-compose.forward*.yml`，掛載 repo 內的 `forward/`，FreqUI/API 只綁 127.0.0.1:8082–8084、密碼在 EC2 產生、dry-run、768 MiB / 0.5 CPU），不碰 `/opt/freqtrade` 與 AI Quant Lab。`forward-start`、`forward-stop` 用 `strategy` 參數指定 bot（2026-10-21 起；H14 是 `TsMomentumV3`），`forward-status`、`forward-report` 涵蓋全部。說明見 `../forward/README.md`。

10. **Claude 自己更新 stack（`cql-cfn-exec`，2026-10-20 經擁有者在 thread 文字同意）：** 範本新增 CloudFormation 執行角色 `cql-cfn-exec`，並給 `cql-claude-research` 更新**這一個** stack 的權限（建立/執行 change set、讀 stack），以及只能把 `cql-cfn-exec` 交給 CloudFormation 用（`iam:PassRole`）。其他 IAM、EC2、直接改 SSM 文件仍然 Deny。
   - 執行角色只能動這個範本自己的資源：`CQL-Research` 文件、`cql-*` 的 IAM 角色/使用者/政策（只能附加 `cql-*` 政策，不能建 access key）、GitHub OIDC provider、artifacts bucket 的設定（不能讀寫物件）。
   - 代價：merge 進 main 的範本可以擴大 `cql-*` 權限或改 SSM 文件（等於能在 EC2 上執行指令），不再需要主控台步驟。Claude 只部署 `origin/main` 上的範本，用 change set（先列出變更再執行）。
   - 第一次需要人類在主控台用含這段的範本更新一次（Capabilities 勾選 IAM）；之後由 Claude 以 `RoleARN=cql-cfn-exec` 更新，所有既有參數沿用。
   - 撤銷：以 `CreateClaudeUser=false` 更新 stack（同時刪除 user 與執行角色），或停用 access key。

11. **`holdout` 動作（2026-10-20 加入）：** SSM 文件加了 `holdout` 動作與 `sourceRun` 參數（pattern 限 `none` 或 run id）。入口腳本執行 `research.py holdout <sourceRun> --confirm-holdout`：策略檔 sha256、交易對、成本必須和來源 run 相同，只換成 holdout 區間（基本與壓力手續費各一次），用同樣 7 個 gate 打分，紀錄上傳 S3 `runs/<run_id>.tar.gz`。任何 holdout 結果存在後，`holdout` 與 `backtest --split holdout` 都會拒絕再跑。使用前要有已 merge 的事先登記（`research/proposals/`），結果寫入 `research/MEMORY.md` 第 6 節（CLAUDE.md 規則 9）。

12. **研究機（2026-10-21 經擁有者在 thread 選項卡同意）：** 研究與實盤分開，實盤 bot 不會被回測搶記憶體，研究也不必再停 bot。
   - 主控台 CloudFormation → Create stack → 上傳 `cloudformation/cql-research-box.yaml`，stack 名稱 `cql-research-box`，參數沿用預設（Capabilities 勾選 IAM，含具名資源）。它建立：無 inbound 的 security group、角色與 instance profile `cql-research-box`（SSM 代理＋上傳 `runs/*`、`ssm-output/*`，明確 Deny `/cql-live/*`）、instance（IMDSv2、40 GiB 加密 gp3、`shutdown` 只會停止不會刪除）。用預設 VPC。
   - 開機時自動裝 Docker / Compose，產生**唯讀** deploy key，把**公鑰**上傳到 `runs/research-box-deploy-key.pub`。人類把它加到 GitHub → repo → Settings → Deploy keys（不勾寫入）。之後一分鐘內自動 clone、安裝入口腳本、寫入 `etc/role=research`；每次開機最多等 2 小時，沒有 deploy key 就自己關機。
   - 更新 `cql-research-access` stack：參數 `ResearchInstanceId` 填研究機 stack 的輸出值（其他參數沿用）。GitHub environment `aws-research` 加變數 `CQL_RESEARCH_INSTANCE_ID`。
   - 之後 workflow 的 `host=auto` 會把 `download`、`pipeline`、`holdout` 送到研究機：先 `ec2:StartInstances`、等 SSM 上線再送指令。入口腳本每個工作開始時取消關機計時，結束後重設 60 分鐘，閒置就自己關機。`rescore` 讀的是實盤機上保留的回測檔，仍在實盤機跑。
   - 研究機第一次要先跑 `download`（`host=research`）。驗證過後，人類在實盤機執行 `echo live | sudo tee /opt/crypto-quant-lab/etc/role`，入口腳本從此拒絕在實盤機跑 `download`、`pipeline`、`holdout`。
   - 注意：stack 每次更新會重新解析最新 AMI，AMI 有新版就會**換掉整台研究機**（資料重新下載、deploy key 要重加）。研究機可以丟，所以接受；不想要就把 `ImageId` 參數改成固定的 `ami-...`。
   - 費用（AWS 公開價目，ap-east-2 Linux 按需）：t3.xlarge 每小時 0.1958 美元，只在開機時收；硬碟與開機時的公網 IPv4 另計（NOT VERIFIED）。
   - 撤銷：刪除 `cql-research-box` stack，`ResearchInstanceId` 改回空白、刪掉 GitHub 變數；實盤機的 `etc/role` 刪掉就恢復成一台全包。

13. **實盤機告警（`cql-live-alerts` stack，2026-10-27 使用者要求）：** 實盤機當掉或 bot 停掉時寄 email，只通知、不自動處理。
   - 主控台 CloudFormation → Create stack → 上傳 `cloudformation/cql-live-alerts.yaml`，stack 名稱 `cql-live-alerts`。參數：`AlertEmail`（收信信箱，不進 git）、`InstanceRoleName`（實盤機的 IAM 角色，EC2 → 執行個體 → 安全性 → IAM 角色），其他沿用預設；Capabilities 勾選 IAM（含具名資源）。建完後 AWS 會先寄一封確認信，要按信裡的連結。
   - 它建立：SNS topic `cql-live-alerts`（email）、EventBridge 規則（實盤機停止／終止／恢復 running 立刻寄信）、三個 CloudWatch 告警：`cql-live-box-status`（EC2 狀態檢查失敗或沒資料 10 分鐘）、`cql-live-bots-down`（該在跑的 bot 有任一個停了或 15 分鐘沒心跳，持續 10 分鐘；沒收到回報也算）、`cql-live-memory-low`（可用記憶體低於 300 MB 持續 15 分鐘）。每個告警恢復時也會寄一封 OK。
   - 給實盤機角色**附加**一條政策 `cql-live-heartbeat-metrics`：只能 `cloudwatch:PutMetricData` 到 namespace `CQL/Live`。
   - 之後執行 `self-update`、再執行 `sync`（實盤機）：入口腳本安裝 `scripts/live_heartbeat.py` 與 systemd timer `cql-live-heartbeat`（每分鐘以 ec2-user 檢查容器狀態與 freqtrade 日誌的心跳，上傳 `BotsDown`、`BotsExpected`、`MemAvailableMB`）。第一次安裝時，正在跑的 bot 都記為「該在跑」（`etc/bots-expected/<名稱>`）；之後 `forward-start` 加入、`forward-stop` 移除，所以刻意停掉的 bot 不會告警。`forward-status` 會印出心跳檢查結果。
   - stack 建好、`sync` 還沒跑之前，`cql-live-bots-down` 會因為沒資料先寄一封 ALARM，`sync` 後寄 OK：這正好是第一次的端到端測試。
   - 費用：3 個告警、3 個自訂指標、每分鐘一次上傳，都在 CloudWatch 免費額度內；SNS email 每月前 1000 封免費（NOT VERIFIED 本帳號是否已用掉免費額度）。
   - 撤銷：刪除 `cql-live-alerts` stack，在實盤機 `sudo systemctl disable --now cql-live-heartbeat.timer`。

**回滾：** 先執行 `forward-stop`，再刪除 CloudFormation stack（S3 bucket 會保留），再刪除 `/opt/crypto-quant-lab`。這兩個動作都不會影響 `/opt/freqtrade` 或 AI Quant Lab。

## 5. Paper Trading 部署（人工操作，不在自動化範圍內）

SSM 文件沒有任何會碰到 `/opt/freqtrade` 的動作。策略升級依照 `paper/README.md` 的流程，由人類執行：

1. 把鎖定的策略複製到 `/opt/freqtrade/user_data/strategies/`。
2. 把該 Bot 從 `webserver` 模式切換為 `trade` 模式，並**維持 `dry_run: true`**。
3. `api_server` 維持原本給 Cloudflare Tunnel 使用的綁定設定。
4. 只重啟該 compose project。

交易所 API Key 維持空白，Dry-run 不需要 Key。

## 6. 成本（粗估，未用 AWS Pricing API 查證）

EC2 已經存在，不額外計算。新增的項目：

- S3：只存 KB 等級的 tarball，SSM 輸出 30 天後自動刪除；
- SSM Run Command：標準指令不收費；
- CloudFormation：免費。

預期新增成本可忽略。
