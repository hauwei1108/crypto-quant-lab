#!/bin/bash
# Prepares the WSL distribution cql-crypto on the Owner's laptop as the home host
# of the dry-run forward bots (deploy/home/README.md). Run as root (sudo), one
# step at a time, from the clone at /opt/crypto-quant-lab/repo (made by the bootstrap
# commands in deploy/home/README.md, which also make the user cql and its read-only
# deploy key):
#
#   setup-home.sh base      WSL isolation, Docker without iptables and with its own bridge cql0, runner user, entry scripts
#   setup-home.sh runner    GitHub Actions runner as cql-runner (label cql-home); asks for the token
#   setup-home.sh ui-login  print the FreqUI user and password (Owner only, never paste it anywhere)
#   setup-home.sh check     what is in place
#
# The laptop's other WSL distribution, aiql-paper (AI Quant Lab Paper), shares the
# same network namespace: this Docker never makes iptables rules and never touches
# docker0 (it uses its own bridge cql0), so it cannot disturb that host's containers.
# No exchange key exists anywhere here.
set -euo pipefail
umask 022
test "$(id -u)" = 0 || { echo "run as root (sudo)" >&2; exit 2; }
BASE=/opt/crypto-quant-lab
REPO=$BASE/repo
RUN_USER=cql
RUN_HOME=/var/lib/cql
runner_home=/opt/cql-actions-runner
git_cql() { runuser -u "$RUN_USER" -- env HOME="$RUN_HOME" git -C "$REPO" "$@"; }

step_base() {
  grep -qi microsoft /proc/sys/kernel/osrelease || { echo "this is meant for the WSL distribution cql-crypto" >&2; exit 2; }
  owner=${SUDO_USER:-}
  { test -n "$owner" && test "$owner" != root && id "$owner" >/dev/null 2>&1; } || { echo "run base with sudo from your own Linux user" >&2; exit 2; }
  wanted=$'[boot]\nsystemd=true\n\n[automount]\nenabled=false\nmountFsTab=false\n\n[interop]\nenabled=false\nappendWindowsPath=false\n\n[user]\ndefault='"$owner"$'\n'
  if test "$(cat /etc/wsl.conf 2>/dev/null)" != "${wanted%$'\n'}"; then
    printf '%s' "$wanted" > /etc/wsl.conf
    echo "wrote /etc/wsl.conf: run 'wsl --terminate cql-crypto' in Windows PowerShell, reopen cql-crypto, then run base again" >&2
    exit 3
  fi
  test "$(ps -p 1 -o comm=)" = systemd || { echo "systemd is not running" >&2; exit 1; }
  ! test -d /mnt/c/Windows || { echo "/mnt/c is still mounted" >&2; exit 1; }
  timedatectl set-timezone Asia/Taipei
  # Docker must not touch the network namespace it shares with aiql-paper: no iptables,
  # and its own bridge cql0 instead of docker0 (deploy/home/docker/cql0.conf).
  install -d -m 0755 /etc/docker /etc/systemd/system/docker.service.d
  install -m 0644 "$REPO/deploy/home/docker/daemon.json" /etc/docker/daemon.json
  install -m 0644 "$REPO/deploy/home/docker/cql0.conf" /etc/systemd/system/docker.service.d/cql0.conf
  systemctl daemon-reload
  apt-get update -q
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q docker.io docker-compose-v2 git python3 jq curl unattended-upgrades
  install -d /etc/needrestart/conf.d
  printf '%s\n' "\$nrconf{restart} = 'l';" > /etc/needrestart/conf.d/90-cql.conf
  systemctl enable docker
  systemctl restart docker
  id "$RUN_USER" >/dev/null 2>&1 || useradd --system --create-home --home-dir "$RUN_HOME" --shell /usr/sbin/nologin "$RUN_USER"
  usermod -aG docker "$RUN_USER"
  id cql-runner >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/cql-runner --shell /bin/bash cql-runner
  install -d -m 0755 "$BASE" "$BASE/bin" "$BASE/etc"
  echo home > "$BASE/etc/role"
  echo "$RUN_USER" > "$BASE/etc/run-user"
  test -d "$REPO/.git" || { echo "clone the repository first (deploy/home/README.md)" >&2; exit 1; }
  git_cql fetch --quiet origin main
  sha=$(git_cql rev-parse origin/main)
  tmp=$(mktemp -d)
  git_cql show "$sha:deploy/ec2/cql-ssm-entry.sh" > "$tmp/entry"
  git_cql show "$sha:deploy/home/cql-home-command" > "$tmp/command"
  git_cql show "$sha:deploy/home/runner-job-check.sh" > "$tmp/check"
  install -o root -g root -m 0755 "$tmp/entry" "$BASE/bin/cql-ssm-entry"
  install -o root -g root -m 0755 "$tmp/command" /usr/local/bin/cql-home-command
  install -o root -g root -m 0755 "$tmp/check" /usr/local/sbin/cql-runner-job-check.sh
  rm -rf -- "$tmp"
  printf '%s\n' 'Defaults:cql-runner env_reset' 'cql-runner ALL=(root) NOPASSWD: /usr/local/bin/cql-home-command' > /etc/sudoers.d/cql-runner.tmp
  visudo -cf /etc/sudoers.d/cql-runner.tmp >/dev/null
  chmod 0440 /etc/sudoers.d/cql-runner.tmp
  mv /etc/sudoers.d/cql-runner.tmp /etc/sudoers.d/cql-runner
  echo "repo at $sha; entry installed"
  docker compose version
}

step_runner() {
  test -x /usr/local/sbin/cql-runner-job-check.sh || { echo "run base first" >&2; exit 1; }
  read -rsp "runner registration token: " token; echo
  [[ "$token" =~ ^[A-Za-z0-9]{20,64}$ ]] || { echo "token looks wrong" >&2; exit 2; }
  release=$(curl -fsS https://api.github.com/repos/actions/runner/releases/latest)
  version=$(jq -r .tag_name <<< "$release"); version=${version#v}
  [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "runner version unknown" >&2; exit 1; }
  file="actions-runner-linux-x64-$version.tar.gz"
  expected=$(jq -r .body <<< "$release" | grep -oE 'BEGIN SHA linux-x64 -->[0-9a-f]{64}' | grep -oE '[0-9a-f]{64}$' | head -n 1 || true)
  [[ "$expected" =~ ^[0-9a-f]{64}$ ]] || { echo "runner checksum not published" >&2; exit 1; }
  for unit in /etc/systemd/system/actions.runner.hauwei1108-crypto-quant-lab.*.service; do
    test -e "$unit" || continue
    systemctl disable --now "$(basename "$unit")" || true
    rm -rf -- "$unit" "$unit.d"
  done
  pkill -KILL -u cql-runner || true
  rm -rf -- "$runner_home"
  staging=$(mktemp -d)
  curl -fsSL -o "$staging/$file" "https://github.com/actions/runner/releases/download/v$version/$file"
  test "$(sha256sum "$staging/$file" | cut -d' ' -f1)" = "$expected" || { rm -rf -- "$staging"; echo "runner checksum mismatch" >&2; exit 1; }
  install -d -m 0755 "$runner_home"
  tar -xzf "$staging/$file" -C "$runner_home" --no-same-owner
  rm -rf -- "$staging"
  "$runner_home/bin/installdependencies.sh" >/dev/null
  install -d -o cql-runner -g cql-runner "$runner_home/_diag" "$runner_home/_work"
  chown cql-runner:cql-runner "$runner_home"
  (
    export ACTIONS_RUNNER_INPUT_TOKEN="$token"
    cd "$runner_home" && runuser -u cql-runner -- ./config.sh --unattended \
      --url https://github.com/hauwei1108/crypto-quant-lab --name "$(hostname)-cql-home" --labels cql-home --no-default-labels --replace
  )
  unset token
  (cd "$runner_home" && ./svc.sh install cql-runner >/dev/null)
  chown -R cql-runner:cql-runner "$runner_home"
  unit=$(cat "$runner_home/.service")
  [[ "$unit" =~ ^actions\.runner\.[A-Za-z0-9._-]+\.service$ ]] || { echo "runner unit unknown" >&2; exit 1; }
  install -d -m 0755 "/etc/systemd/system/$unit.d"
  printf '[Service]\nEnvironment=ACTIONS_RUNNER_HOOK_JOB_STARTED=/usr/local/sbin/cql-runner-job-check.sh\n' > "/etc/systemd/system/$unit.d/cql.conf"
  systemctl daemon-reload
  systemctl enable --now "$unit"
  echo "runner $unit active"
}

step_ui_login() {
  f=$REPO/forward/runtime/api.env
  test -s "$f" || { echo "no login yet: it is made by the first forward-start" >&2; exit 1; }
  echo "FreqUI (http://localhost:8082 ... 8087 in a Windows browser)"
  echo "username: cql-forward"
  echo "password: $(sed -n 's/^FREQTRADE__API_SERVER__PASSWORD=//p' "$f")"
}

step_check() {
  echo "wsl_isolated: $(test -d /mnt/c/Windows && echo no || echo yes)"
  echo "timezone: $(timedatectl show -p Timezone --value)"
  echo "docker: $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo missing)"
  echo "docker_iptables_off_own_bridge: $(jq -r '.iptables == false and .bridge == "cql0"' /etc/docker/daemon.json 2>/dev/null || echo missing)"
  echo "cql0: $(ip -4 -br addr show dev cql0 2>/dev/null || echo missing)"
  echo "memory_available_mib: $(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)"
  echo "disk_free: $(df -h / | awk 'NR==2 {print $4}')"
  echo "role: $(cat $BASE/etc/role 2>/dev/null || echo missing)"
  echo "repo: $(git_cql rev-parse --short HEAD 2>/dev/null || echo missing)"
  echo "entry: $(test -x $BASE/bin/cql-ssm-entry && echo present || echo missing)"
  echo "runner: $(systemctl is-active "$(cat "$runner_home/.service" 2>/dev/null || echo none)" 2>/dev/null || echo missing)"
  for host in api.binance.com fapi.binance.com api.bitget.com; do
    echo "reach_$host: $(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "https://$host/" || echo failed)"
  done
  echo "bots: $(docker ps --filter name=cql-forward --format '{{.Names}}' 2>/dev/null | tr '\n' ' ')"
}

case "${1:-}" in
  base) step_base ;;
  runner) step_runner ;;
  ui-login) step_ui_login ;;
  check) step_check ;;
  *) sed -n '7,12p' "$0" >&2; exit 2 ;;
esac
