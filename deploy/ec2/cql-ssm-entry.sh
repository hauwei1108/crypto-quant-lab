#!/usr/bin/env bash
# CQL-Research SSM entry point. Installed by the CQL-Research SSM document's
# `self-update` action from a commit on origin/main (first install by hand):
#
#   sudo install -o root -g root -m 0755 deploy/ec2/cql-ssm-entry.sh \
#        /opt/crypto-quant-lab/bin/cql-ssm-entry
#
# Called only by the CQL-Research SSM document with pattern-restricted
# arguments. Runs reviewed code only (commit must be on origin/main), as
# ec2-user, one job at a time, inside /opt/crypto-quant-lab. It never touches
# /opt/freqtrade (paper trading) or AI Quant Lab.
#
# holdout scores the frozen strategy of one recorded run (SOURCE_RUN) on the
# holdout split; research.py refuses if the holdout was already looked at.
#
# forward-* actions manage the dry-run forward-test bots registered in
# forward/BOTS.json (one compose project cql-forward* per bot, strategy frozen
# in that bot's FORWARD_LOCK.json). forward-start / forward-stop address only
# the bot named by STRATEGY; status and report cover every registered bot.
#
# Host role (/opt/crypto-quant-lab/etc/role, written once per host; absent =
# the original single host that does everything):
#   research  dedicated research box (deploy/cloudformation/cql-research-box.yaml):
#             no forward bots; stops itself 60 min after the last job
#   live      always-on live / forward-test box: no research containers, so a
#             backtest can never take memory from a bot trading real money
#   home      the Owner's Windows laptop (WSL distribution cql-crypto, deploy/home/):
#             forward bots only, called by deploy/home/cql-home-command from the
#             repository's self-hosted runner instead of SSM. Docker there shares
#             the network namespace with the laptop's other WSL distribution (the
#             AI Quant Lab Paper host), so the daemon runs without iptables or a
#             bridge and each bot runs on the host network with its API on
#             127.0.0.1:<ui_port> (deploy/home/compose.home.yml). No S3, no CloudWatch.
#
# Alerts (deploy/cloudformation/cql-live-alerts.yaml): on the live box `sync`
# installs scripts/live_heartbeat.py and its systemd timer, which report every
# minute to CloudWatch whether each expected bot is alive. A bot is expected
# while $BASE/etc/bots-expected/<name> exists: forward-start writes it,
# forward-stop removes it, so a deliberate stop never alerts.
set -euo pipefail

ACTION=${1:-}
SHA=${2:-}
STRATEGY=${3:-}
EPOCHS=${4:-200}
NO_HYPEROPT=${5:-false}
HYPOTHESIS=${6:-n/a}
SOURCE_RUN=${7:-none}

BASE=/opt/crypto-quant-lab
REPO=$BASE/repo
RESULTS=$BASE/results            # CQL_RESEARCH_DIR on EC2 (outside the git checkout)
RUN_USER=$(cat "$BASE/etc/run-user" 2>/dev/null || echo ec2-user)
BUCKET=$(cat "$BASE/etc/artifacts-bucket" 2>/dev/null || true)
ROLE=$(cat "$BASE/etc/role" 2>/dev/null || echo shared)

# Defense in depth: re-validate everything the SSM document already restricted.
[[ $ACTION =~ ^(status|sync|download|pipeline|holdout|rescore|forward-start|forward-stop|forward-status|forward-report)$ ]] || { echo "bad action"; exit 64; }
[[ $SHA =~ ^[0-9a-f]{40}$ ]] || { echo "bad sha"; exit 64; }
[[ $STRATEGY =~ ^[A-Z][A-Za-z0-9]{2,63}$ ]] || { echo "bad strategy"; exit 64; }
[[ $EPOCHS =~ ^[1-9][0-9]{0,3}$ ]] || { echo "bad epochs"; exit 64; }
[[ $NO_HYPEROPT =~ ^(true|false)$ ]] || { echo "bad noHyperopt"; exit 64; }
HYPOTHESIS_RE='^[A-Za-z0-9 .,:;()%/+_-]{1,200}$'
[[ $HYPOTHESIS =~ $HYPOTHESIS_RE ]] || { echo "bad hypothesis"; exit 64; }
[[ $SOURCE_RUN =~ ^(none|[0-9]{8}-[0-9]{6}_[A-Za-z][A-Za-z0-9]{2,63})$ ]] || { echo "bad sourceRun"; exit 64; }
[[ $RUN_USER =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || { echo "bad run user"; exit 64; }
[[ $ROLE =~ ^(shared|research|live|home)$ ]] || { echo "bad host role '$ROLE'"; exit 64; }

case $ROLE:$ACTION in
  research:forward-*)
    echo "this is the research box (role=research); forward bots run on the live box - refused"; exit 64 ;;
  live:download|live:pipeline|live:holdout)
    echo "this is the live box (role=live); research runs on the research box - refused"; exit 64 ;;
  home:download|home:pipeline|home:holdout|home:rescore)
    echo "this is the home host (role=home); research runs on the research box - refused"; exit 64 ;;
esac

RUN_HOME=$(getent passwd "$RUN_USER" | cut -d: -f6)
as_user() { runuser -u "$RUN_USER" -- env HOME="$RUN_HOME" CQL_RUNNER=docker CQL_RESEARCH_DIR="$RESULTS" "$@"; }
# Research containers are capped at 1.5 GiB; with the forward bots running,
# refuse to start one unless the host still has that much available, so a
# research job can never push the shared host (AI Quant Lab) into the OOM killer.
MIN_AVAILABLE_MB=1600
EXPECTED=$BASE/etc/bots-expected
HEARTBEAT=$BASE/bin/cql-live-heartbeat

bot_names() {
  python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))))' "$REPO/forward/BOTS.json"
}

# Point FWD_* at one registered bot; refuses names not in forward/BOTS.json.
select_bot() {
  local fields
  fields=$(python3 -c '
import json, re, sys
bot = json.load(open(sys.argv[1])).get(sys.argv[2])
if not bot:
    sys.exit(1)
vals = [bot["project"], bot["compose"], bot["runtime"]]
assert re.fullmatch(r"cql-forward[a-z0-9-]*", vals[0])
assert all(re.fullmatch(r"[A-Za-z0-9._/-]+", v) and ".." not in v for v in vals[1:])
assert vals[2].startswith("forward/")
port = bot.get("ui_port", 0)
assert isinstance(port, int) and (port == 0 or 1024 < port < 65536)
print(" ".join(vals + [str(port)]))' "$REPO/forward/BOTS.json" "$1") || { echo "unknown forward bot $1 (see forward/BOTS.json)"; exit 64; }
  read -r FWD_PROJECT FWD_COMPOSE_FILE FWD_RUNTIME_REL FWD_UI_PORT <<< "$fields"
  FWD_COMPOSE=(docker compose -p "$FWD_PROJECT" -f "$REPO/$FWD_COMPOSE_FILE")
  if [[ $ROLE == home ]]; then
    # The bot runs as uid 1000 with the run user's group (compose.home.yml).
    FWD_COMPOSE=(env CQL_UI_PORT="$FWD_UI_PORT" CQL_GID="$(id -g "$RUN_USER")" docker compose -p "$FWD_PROJECT" -f "$REPO/$FWD_COMPOSE_FILE" -f "$REPO/deploy/home/compose.home.yml")
    # forward/runtime/api.env sits inside H14's user_data, which freqtrade chowns to
    # uid 1000; compose (run user) reads it for every bot.
    if [[ -e $REPO/forward/runtime/api.env ]]; then
      chown "$RUN_USER:" "$REPO/forward/runtime/api.env"
      chmod 600 "$REPO/forward/runtime/api.env"
    fi
  fi
  FWD_RUNTIME=$REPO/$FWD_RUNTIME_REL
}

# FreqUI/API of the forward bots (127.0.0.1 only, reached through Cloudflare
# Tunnel + Access). Password, JWT secret and ws token are generated here once,
# kept only in this mode-600 file (gitignored) and, for the owner to log in, in
# the private artifacts bucket. They are never printed to SSM output.
API_ENV=$REPO/forward/runtime/api.env

ensure_api_env() {
  [[ -s $API_ENV ]] && return 0
  as_user mkdir -p "$(dirname "$API_ENV")"
  local pw
  pw=cql$(python3 -c 'import secrets; print(secrets.token_hex(12))')
  # Upload the login first: if that fails, no env file is written and the next
  # forward-start generates a fresh one, so the owner never ends up locked out.
  if [[ -n $BUCKET ]]; then
    printf 'FreqUI login for the cql-forward dry-run bots (H14 8082, H15 8083, H16 8084)\nusername: cql-forward\npassword: %s\n' "$pw" \
      | aws s3 cp --only-show-errors - "s3://$BUCKET/runs/forward-ui-login.txt"
    echo "API login uploaded to s3://$BUCKET/runs/forward-ui-login.txt (password not printed)"
  fi
  (
    umask 077
    printf 'FREQTRADE__API_SERVER__PASSWORD=%s\nFREQTRADE__API_SERVER__JWT_SECRET_KEY=cql%s\nFREQTRADE__API_SERVER__WS_TOKEN=cql%s\n' \
      "$pw" "$(python3 -c 'import secrets; print(secrets.token_hex(32))')" \
      "$(python3 -c 'import secrets; print(secrets.token_hex(16))')" > "$API_ENV"
  )
  chown "$RUN_USER" "$API_ENV"
  chmod 600 "$API_ENV"
}

api_ping() {
  [[ $FWD_UI_PORT != 0 ]] || return 0
  if curl -fsS --max-time 5 "http://127.0.0.1:$FWD_UI_PORT/api/v1/ping" > /dev/null 2>&1; then
    echo "api 127.0.0.1:$FWD_UI_PORT ping: ok"
  else
    echo "api 127.0.0.1:$FWD_UI_PORT ping: FAILED"
  fi
}

forward_status() {
  echo "=== $1 ($FWD_PROJECT) ==="
  as_user "${FWD_COMPOSE[@]}" ps --all
  api_ping
  if [[ -f $FWD_RUNTIME/started_at ]]; then echo "started_at $(cat "$FWD_RUNTIME/started_at")"; fi
  if [[ -f $FWD_RUNTIME/logs/freqtrade.log ]]; then
    echo "--- last heartbeat / errors ---"
    grep -h 'heartbeat' "$FWD_RUNTIME/logs/freqtrade.log" | tail -n 1 || true
    grep -hE ' - (ERROR|CRITICAL) - ' "$FWD_RUNTIME"/logs/freqtrade.log* | tail -n 5 || true
    echo "--- log tail ---"
    tail -n 15 "$FWD_RUNTIME/logs/freqtrade.log"
  fi
  if [[ $ROLE == home ]]; then
    echo "--- container output ---"
    docker logs --tail 15 "$FWD_PROJECT-freqtrade-1" 2>&1 || true
  fi
}

forward_status_all() {
  local name
  for name in $(bot_names); do
    select_bot "$name"
    forward_status "$name"
  done
  if [[ -x $HEARTBEAT ]]; then
    echo "=== alert heartbeat (expected bots) ==="
    runuser -u "$RUN_USER" -- python3 "$HEARTBEAT" --repo "$REPO" --expected "$EXPECTED" || true
    systemctl list-timers cql-live-heartbeat.timer --no-pager 2>/dev/null | head -n 2 || true
  fi
  echo "=== resources ==="
  local ids
  ids=$(docker ps -q --filter name=cql-forward)
  # shellcheck disable=SC2086
  [[ -z $ids ]] || docker stats --no-stream --format '{{.Name}} {{.MemUsage}} {{.CPUPerc}}' $ids || true
  free -m
}

require_memory() {
  local avail
  avail=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo)
  if (( avail < MIN_AVAILABLE_MB )); then
    echo "only ${avail} MB available (< ${MIN_AVAILABLE_MB} MB); not starting a research container next to the forward bots"
    exit 75
  fi
}

# Live box only: install the heartbeat reporter and its timer from the reviewed
# checkout. The first time, every registered bot whose container is running
# now becomes expected.
install_heartbeat() {
  [[ $ROLE != research && $ROLE != home ]] || return 0
  install -o root -g root -m 0755 "$REPO/scripts/live_heartbeat.py" "$HEARTBEAT"
  install -o root -g root -m 0644 "$REPO/deploy/ec2/cql-live-heartbeat.service" \
    "$REPO/deploy/ec2/cql-live-heartbeat.timer" /etc/systemd/system/
  if [[ ! -d $EXPECTED ]]; then
    install -d -o root -g root -m 0755 "$EXPECTED"
    local name
    for name in $(bot_names); do
      select_bot "$name"
      if [[ $(docker inspect -f '{{.State.Status}}' "$FWD_PROJECT-freqtrade-1" 2>/dev/null || true) == running ]]; then
        touch "$EXPECTED/$name"
      fi
    done
  fi
  systemctl daemon-reload
  systemctl enable --now cql-live-heartbeat.timer
  echo "heartbeat timer installed; expected bots: $(ls "$EXPECTED" | tr '\n' ' ')"
  runuser -u "$RUN_USER" -- python3 "$HEARTBEAT" --repo "$REPO" --expected "$EXPECTED" --publish \
    || echo "heartbeat publish FAILED (is stack cql-live-alerts deployed?)"
}

# Print the tail of a research.py run and upload its run directory to S3.
ship_run() {
  printf '%s\n' "$1" | tail -n 60
  local run_id
  run_id=$(printf '%s\n' "$1" | sed -n 's/^CQL_RUN_ID=//p' | tail -n 1)
  if [[ -n $run_id && -n $BUCKET ]]; then
    tar -C "$RESULTS/runs" -czf "/tmp/$run_id.tar.gz" "$run_id"
    aws s3 cp --only-show-errors "/tmp/$run_id.tar.gz" "s3://$BUCKET/runs/$run_id.tar.gz"
    rm -f "/tmp/$run_id.tar.gz"
    echo "uploaded s3://$BUCKET/runs/$run_id.tar.gz"
  fi
}

# Read-only; no checkout, so it also works while a research job holds the lock.
if [[ $ACTION == forward-status ]]; then
  forward_status_all
  exit 0
fi

exec 9>"$BASE/run.lock"
flock -n 9 || { echo "another research job is running"; exit 75; }

# Research box: cancel the idle stop while this job holds the lock and re-arm it
# (60 min) when the job ends, so the instance stops itself after the last job.
# The box is shared with ai-quant-lab (its entry does the same): re-arm only when
# no container at all is still running, so neither project stops the other's job.
if [[ $ROLE == research ]]; then
  shutdown -c 2>/dev/null || true
  trap '[[ -n $(docker ps -q 2>/dev/null) ]] || shutdown -h +60 "cql research box idle" 2>/dev/null || true' EXIT
fi

if [[ $ACTION == status ]]; then
  as_user git -C "$REPO" log -1 --oneline
  docker ps --filter label=com.docker.compose.project=cql-research
  docker ps --filter name=cql-forward
  free -m
  df -h "$BASE"
  echo "host role: $ROLE"
  exit 0
fi

cd "$REPO"
as_user git fetch --quiet origin main
as_user git merge-base --is-ancestor "$SHA" origin/main \
  || { echo "commit $SHA is not on origin/main (unreviewed) - refused"; exit 65; }
# The checkout must stay pristine (research output goes to $RESULTS). If a
# manual run left edits in tracked files, stash them (recoverable with
# `git stash list`) instead of failing the checkout.
if ! as_user git diff --quiet || ! as_user git diff --cached --quiet; then
  echo "stashing local edits in $REPO: $(as_user git diff --name-only HEAD | tr '\n' ' ')"
  as_user git -c user.name=cql-ssm-entry -c user.email=cql-ssm-entry@localhost stash push --quiet -m "cql-ssm-entry auto-stash $(date -u +%Y%m%dT%H%M%SZ)"
fi
as_user git checkout --quiet --detach "$SHA"
as_user python3 scripts/check_safety.py

case $ACTION in
  sync)
    install_heartbeat
    exit 0
    ;;
  forward-start)
    # Dry-run only: check_safety above has verified dry_run, no keys, no public
    # ports and every FORWARD_LOCK hash at this commit.
    select_bot "$STRATEGY"
    if [[ $ROLE == home ]]; then
      # freqtrade chowns its user_data to ftuser (uid 1000, via sudo inside the image)
      # at every start; here uid 1000 is not the run user. Hand the runtime back to the
      # run user and make it group-writable (setgid) for the container, which runs as
      # uid 1000 with the run user's group (compose.home.yml), before each start.
      chown -R "$RUN_USER:" "$FWD_RUNTIME"
      find "$FWD_RUNTIME" ! -name api.env -exec chmod g+rwX {} +
      find "$FWD_RUNTIME" -type d -exec chmod g+s {} +
    fi
    # Expected from now on: if this start fails, the alarm says so.
    [[ ! -d $EXPECTED ]] || touch "$EXPECTED/$STRATEGY"
    as_user mkdir -p "$FWD_RUNTIME/logs"
    # The forward-test clock starts with the bot's first successful start (when
    # freqtrade creates its trade database). Until then, a failed attempt resets
    # the clock and its logs are moved aside so they do not count as bot errors.
    if [[ ! -f $FWD_RUNTIME/tradesv3.forward.sqlite ]]; then
      as_user "${FWD_COMPOSE[@]}" stop
      if compgen -G "$FWD_RUNTIME/logs/freqtrade.log*" > /dev/null; then
        failed=$FWD_RUNTIME/logs/failed-start-$(date -u +%Y%m%dT%H%M%SZ)
        as_user mkdir -p "$failed"
        as_user sh -c "mv '$FWD_RUNTIME'/logs/freqtrade.log* '$failed'/"
      fi
      as_user rm -f "$FWD_RUNTIME/started_at"
    fi
    [[ -f $FWD_RUNTIME/started_at ]] || as_user sh -c "date -u +%Y-%m-%dT%H:%M:%SZ > '$FWD_RUNTIME/started_at'"
    if [[ $FWD_UI_PORT != 0 ]]; then
      ensure_api_env
      # Refuse a port someone else (AI Quant Lab, /opt/freqtrade) already listens on,
      # before --force-recreate takes the running bot down.
      if ss -ltnH "sport = :$FWD_UI_PORT" | grep -q . \
        && ! docker port "$FWD_PROJECT-freqtrade-1" 2>/dev/null | grep -q ":$FWD_UI_PORT\$" \
        && ! { [[ $ROLE == home ]] && [[ $(docker inspect -f '{{.State.Status}}' "$FWD_PROJECT-freqtrade-1" 2>/dev/null) == running ]]; }; then
        echo "port 127.0.0.1:$FWD_UI_PORT is already in use by another service - refused"
        exit 1
      fi
    fi
    as_user "${FWD_COMPOSE[@]}" pull --quiet
    as_user "${FWD_COMPOSE[@]}" up -d --force-recreate
    sleep 90
    forward_status "$STRATEGY"
    free -m
    restarts=$(docker inspect -f '{{.RestartCount}}' "$FWD_PROJECT-freqtrade-1" 2>/dev/null || echo unknown)
    echo "restart count: $restarts"
    as_user "${FWD_COMPOSE[@]}" ps --status running --quiet | grep -q . && [[ $restarts == 0 ]] \
      && grep -q 'to: RUNNING' "$FWD_RUNTIME/logs/freqtrade.log" \
      || { echo "forward-test bot did not start cleanly"; as_user "${FWD_COMPOSE[@]}" stop; exit 1; }
    ;;
  forward-stop)
    select_bot "$STRATEGY"
    rm -f "$EXPECTED/$STRATEGY"
    as_user "${FWD_COMPOSE[@]}" stop
    as_user "${FWD_COMPOSE[@]}" ps --all
    ;;
  forward-report)
    report_id=forward-report-$(date -u +%Y%m%d-%H%M%S)
    stage=$(mktemp -d)
    chown "$RUN_USER" "$stage"
    set +e
    as_user python3 scripts/live_readiness.py --out "$stage/$report_id"
    rc=$?
    set -e
    for name in $(bot_names); do
      select_bot "$name"
      as_user "${FWD_COMPOSE[@]}" ps --all >> "$stage/$report_id/compose-ps.txt" 2>&1 || true
    done
    # No bucket (home host): the report goes to this command's output instead.
    [[ -n $BUCKET ]] || cat "$stage/$report_id/report.md" 2>/dev/null || true
    if [[ -n $BUCKET ]]; then
      tar -C "$stage" -czf "/tmp/$report_id.tar.gz" "$report_id"
      aws s3 cp --only-show-errors "/tmp/$report_id.tar.gz" "s3://$BUCKET/runs/$report_id.tar.gz"
      rm -f "/tmp/$report_id.tar.gz"
      echo "uploaded s3://$BUCKET/runs/$report_id.tar.gz"
    fi
    rm -rf "$stage"
    echo "CQL_FORWARD_REPORT_ID=$report_id"
    [[ $rc -le 2 ]] || exit "$rc"  # 0/1/2 = PASS/FAIL/NOT VERIFIED are all valid reports
    ;;
  download)
    require_memory
    as_user python3 scripts/research.py download
    ;;
  pipeline)
    require_memory
    args=(pipeline "$STRATEGY" --epochs "$EPOCHS" --hypothesis "$HYPOTHESIS")
    [[ $NO_HYPEROPT == true ]] && args+=(--no-hyperopt)
    set +e
    out=$(as_user python3 scripts/research.py "${args[@]}" 2>&1)
    rc=$?
    set -e
    ship_run "$out"
    # research.py: 0 PASS, 1 FAIL (both are valid research outcomes), 2 NOT VERIFIED
    [[ $rc -le 1 ]] || exit "$rc"
    ;;
  holdout)
    [[ $SOURCE_RUN != none ]] || { echo "holdout needs sourceRun"; exit 64; }
    require_memory
    set +e
    out=$(as_user python3 scripts/research.py holdout "$SOURCE_RUN" --confirm-holdout \
      --hypothesis "$HYPOTHESIS" 2>&1)
    rc=$?
    set -e
    ship_run "$out"
    [[ $rc -le 1 ]] || exit "$rc"
    ;;
  rescore)
    # Re-score recorded runs from the backtest result zips kept on this host
    # (no new backtests), then ship only rescore.json / trades.csv per run.
    set +e
    as_user python3 scripts/research.py rescore 2>&1 | tail -n 60
    rc=${PIPESTATUS[0]}
    set -e
    rescore_id=rescore-$(date -u +%Y%m%d-%H%M%S)
    if [[ -n $BUCKET ]]; then
      stage=$(mktemp -d)
      mkdir -p "$stage/$rescore_id/runs"
      for f in "$RESULTS"/runs/*/rescore.json; do
        [[ -f $f ]] || continue
        d=$(dirname "$f")
        mkdir -p "$stage/$rescore_id/runs/$(basename "$d")"
        cp "$f" "$stage/$rescore_id/runs/$(basename "$d")/"
        [[ -f $d/trades.csv ]] && cp "$d/trades.csv" "$stage/$rescore_id/runs/$(basename "$d")/"
      done
      tar -C "$stage" -czf "/tmp/$rescore_id.tar.gz" "$rescore_id"
      aws s3 cp --only-show-errors "/tmp/$rescore_id.tar.gz" "s3://$BUCKET/runs/$rescore_id.tar.gz"
      rm -rf "$stage" "/tmp/$rescore_id.tar.gz"
      echo "uploaded s3://$BUCKET/runs/$rescore_id.tar.gz"
      echo "CQL_RESCORE_ID=$rescore_id"
    fi
    [[ $rc -le 2 ]] || exit "$rc"  # 2 = some runs NOT VERIFIED (recorded per run)
    ;;
esac
