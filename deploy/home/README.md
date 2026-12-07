# 家用主機（Owner 的 Windows 筆電）

2026-12-03 Owner 決定離開 AWS，forward / dry-run bot 從實盤機 `i-0505322df6b72ab44` 搬到自己的 Windows 筆電，
和 AI Quant Lab 的 Paper 主機同一台筆電、不同的 WSL distribution。AWS 上的研究機照舊（研究工作不在筆電跑）。

| 項目 | 值 |
|---|---|
| WSL distribution | `cql-crypto`（Ubuntu 24.04，不設為預設）；`aiql-paper` 是 AI Quant Lab 的，不碰 |
| 目錄 | `/opt/crypto-quant-lab/repo`（與 EC2 相同，bot 的 `runtime/` 在 repo 內、gitignored） |
| 使用者 | `cql`（跑 git 與 docker compose，在 docker 群組）、`cql-runner`（GitHub runner，只能 sudo `cql-home-command`） |
| 主機角色 | `/opt/crypto-quant-lab/etc/role` = `home`：只跑 forward bot，拒絕 download / pipeline / holdout / rescore |
| 指令通道 | `.github/workflows/forward-on-home.yml` → 自架 runner（標籤 `cql-home`）→ `sudo cql-home-command` → `cql-ssm-entry`（與 EC2 同一支） |
| FreqUI | 只在筆電本機：Windows 瀏覽器開 `http://localhost:8082`～`8087`；Cloudflare 的外部網址不再指到這裡 |

## 為什麼 bot 用 host 網路

同一台筆電上所有 WSL distribution 共用一個網路 namespace。`aiql-paper` 的 Docker 有自己的 bridge 與 iptables 規則；
這裡的 Docker 若也建、刪 `docker0` 或改 iptables，會弄斷台指期 Paper 的容器網路。所以 `cql-crypto` 的 Docker 設
`"iptables": false`，預設 bridge 用自己的 `cql0`（`deploy/home/docker/`；`docker.service` 啟動前建好、位址 192.0.2.1/30）。
不能用 `"bridge": "none"`：dockerd 每次啟動都會刪掉 `docker0`，刪到的是 `aiql-paper` 的（2026-12-07 出過事）。每個 bot 疊加 `compose.home.yml`：`network_mode: host`、API 只聽 `127.0.0.1:<ui_port>`。
`scripts/check_safety.py` 只在這一個檔允許 host 網路，而且必須同時綁 127.0.0.1。

## 限制

- 筆電沒有管理員權限：排程工作 `cql-crypto keep running` 在 Owner 登入 Windows 時才叫醒 distribution。關機、睡眠、登出時 bot 停，
  forward 資料會有空窗（freqtrade 重開後從資料庫接著跑）。
- 這個排程工作是唯一撐住 `cql-crypto` 的東西：它一結束，WSL 15 秒後就把 distribution 關掉，所有 bot 跟著停。
  2026-12-07 之前它用 `powershell -WindowStyle Hidden` 啟動，結果在這台筆電上是一個**最小化的 Windows Terminal 視窗**
  （標題 `...powershell.exe`；預設終端機是「讓 Windows 決定」時主控台會被交給 Windows Terminal）。那個視窗一被關掉，
  工作就以 `0xC000013A` 結束，當天因此停了 2 次。現在改用 `conhost.exe --headless`（沒有任何視窗），
  並多一個每 5 分鐘的觸發：撐住的行程不在時自動再啟動，已經在跑時忽略。改排程工作只要重跑
  `powershell -ExecutionPolicy Bypass -File deploy\home\windows-setup.ps1 -TaskOnly`。
- 筆電的網路不放行 TCP 9443（Binance 現貨的即時行情 `stream.binance.com:9443`；443 可以）。2026-12-07 前兩個 Binance 現貨 bot
  每根 4h K 線、每個幣各記一行 `RequestTimeout: Connection timeout` 的 ERROR，再退回 REST 拿 K 線，`bot_errors` 關卡因此 FAIL。
  `compose.home.yml` 設 `FREQTRADE__EXCHANGE__ENABLE_WS: "false"`，這台的所有 bot 一律用 REST 拿 K 線（這個檔所有 bot 共用，
  所以 Bitget 與 Binance 永續的 bot 也一起關）；凍結的 `config.forward.json` 不變，EC2 不受影響。
- 沒有 CloudWatch 告警（`cql-live-alerts` 只看 AWS 實盤機）；`forward-status` 與 `forward-report` 改從 workflow 的輸出看。
- 這台不放任何交易所金鑰；小額實盤實驗（`live/README.md`）的金鑰綁 EC2 IP，若要在筆電做實盤要另外決定。

## 看 bot 狀態（筆電本機）

在 Windows 的 repo 資料夾執行，只用 Python 標準函式庫，不用登入、不用 Docker 權限：

```powershell
python scripts\bot_dashboard.py            # 印一次
python scripts\bot_dashboard.py --watch    # 每 30 秒重畫，Ctrl+C 離開
```

- 一列一個 bot（`forward/BOTS.json`）：狀態、本次啟動時間、最後心跳、持倉、已平倉筆數、已實現損益、
  本次啟動後與最近 24 小時的 ERROR 行數、最近 24 小時沒有心跳的時數（`停機24h`；一直在跑就是 0，
  16 分鐘以內的中斷不算）。上方兩行是主機：`cql-crypto` 有沒有在跑、撐住它的排程工作有沒有在跑、
  freqtrade 行程數與記憶體。
- 「運作中」= API 的 `/api/v1/ping` 有回應，而且 log 在這次啟動後有 `state='RUNNING'` 的心跳、距今不超過 16 分鐘
  （和 `scripts/live_heartbeat.py` 同一條規則）。24 小時內停掉的 bot 標紅色，更早停的標灰色。
- `cql-crypto` 是 Stopped 時它**不會**進去讀資料，只顯示怎麼啟動：對一個沒被撐住的 distribution 下指令會把它叫醒，
  指令結束約 20 秒後它又停，每個 bot 就多重開一次（2026-12-07 發生過 3 次）。
- 唯讀：不讀 `api.env`、不啟動也不停止任何東西。記憶體只能列「每個行程」，對不到個別 bot（預設帳號沒有 Docker 權限）。
- 結束碼：0 = 沒有要看的；1 = 有 bot 異常或在 24 小時內停掉、或 `cql-crypto` 沒在跑；2 = 讀不到資料。

不想打指令就用視窗版 `scripts/bot_dashboard_app.py`（同一份資料，tkinter，一樣只用標準函式庫）：

```powershell
python scripts\bot_dashboard_app.py --install-shortcut   # 只做一次：在桌面放捷徑「crypto-quant-lab bots」
```

之後雙擊桌面捷徑。視窗每 60 秒自己更新（有 bot 在啟動時每 15 秒），雙擊一列開該 bot 的 FreqUI。
`cql-crypto` 沒在跑、或排程工作沒在跑時，右上角會出現「啟動 bot」：它執行
`Start-ScheduledTask -TaskName 'cql-crypto keep running'`，這是視窗唯一會改變的東西。沒有停止按鈕。
repo 資料夾或 Python 搬位置後，重跑一次 `--install-shortcut`。

2026-12-07 的觀察：排程工作當天在沒有重開機的情況下也結束過（15:01:21，`0xC000013A`），bot 跟著停；
原因見上面「限制」的第二點（撐住它的行程是一個可以被關掉的視窗）。筆電當機重開（14:26）之後，排程工作在登入時有啟動，63 秒後就結束，bot 沒有自己回來；
手動 `Start-ScheduledTask -TaskName 'cql-crypto keep running'` 才起來。重開機後 bot 會不會自己回來：NOT VERIFIED（1 次觀察是不會）。

## 安裝（Owner 動作，只做一次）

1. Windows PowerShell（一般權限）：下載這個資料夾的 `windows-setup.ps1`，執行 `powershell -ExecutionPolicy Bypass -File windows-setup.ps1`，
   再 `wsl -d cql-crypto` 建自己的 Linux 帳號。
2. cql-crypto 視窗（bootstrap，建 `cql` 與唯讀 deploy key，git 走 `ssh.github.com:443`）：

   ```bash
   sudo useradd --system --create-home --home-dir /var/lib/cql --shell /usr/sbin/nologin cql
   sudo -u cql mkdir -m 700 -p /var/lib/cql/.ssh
   sudo -u cql ssh-keygen -q -t ed25519 -N '' -C cql-home-host -f /var/lib/cql/.ssh/cql_deploy
   echo '[ssh.github.com]:443 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl' | sudo -u cql tee /var/lib/cql/.ssh/known_hosts >/dev/null
   printf 'Host github.com\n  HostName ssh.github.com\n  Port 443\n  IdentityFile /var/lib/cql/.ssh/cql_deploy\n  IdentitiesOnly yes\n' | sudo -u cql tee /var/lib/cql/.ssh/config >/dev/null
   sudo cat /var/lib/cql/.ssh/cql_deploy.pub
   ```

   印出的公鑰加成 `hauwei1108/crypto-quant-lab` 的唯讀 deploy key（公鑰不是秘密）。
3. cql-crypto 視窗：

   ```bash
   sudo install -d -o cql -g cql /opt/crypto-quant-lab /opt/crypto-quant-lab/repo
   sudo -u cql env HOME=/var/lib/cql git clone --quiet git@github.com:hauwei1108/crypto-quant-lab.git /opt/crypto-quant-lab/repo
   sudo bash /opt/crypto-quant-lab/repo/deploy/home/setup-home.sh base
   ```

   第一次 `base` 會寫 `/etc/wsl.conf` 後停下：在 PowerShell 執行 `wsl --terminate cql-crypto`，重開 cql-crypto 視窗，再跑一次 `base`。
4. `sudo bash /opt/crypto-quant-lab/repo/deploy/home/setup-home.sh runner`：貼上 Settings → Actions → Runners → New self-hosted runner
   頁面上的 token（不放在指令列）。
5. `sudo bash /opt/crypto-quant-lab/repo/deploy/home/setup-home.sh check`：確認 Docker、iptables 關閉、Binance / Bitget 連得到、runner active。

## 切換（Agent 動作）

1. AWS 實盤機：`CQL-Research` 的 `forward-stop` 停掉正在跑的 bot，把 `forward/runtime` 與 `forward/*/runtime`
   （不含 `forward/runtime/api.env`）打包，經預簽網址放到 artifacts bucket 的 `transfers/forward-runtime/`。
2. 筆電：`forward-on-home` 的 `forward-restore <sha256>:<預簽 GET 網址>`：核對 sha256，只接受 runtime 底下的一般檔案與資料夾，
   已有交易資料庫就拒絕（只還原一次）。
3. 筆電：每個 bot `forward-start <bot>`（第一次會產生新的 FreqUI 密碼；Owner 用 `setup-home.sh ui-login` 自己看）。
   `started_at` 沿用 AWS 上的，forward 天數不歸零。
4. `forward-status` 確認都在跑之後，刪掉 bucket 上的暫存檔。AWS 主機本身要不要停、刪，問 Owner。

第一次在筆電上執行的每一項都還是 NOT VERIFIED，直到實際跑過。
