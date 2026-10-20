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
set -euo pipefail

ACTION=${1:-}
SHA=${2:-}
STRATEGY=${3:-}
EPOCHS=${4:-200}
NO_HYPEROPT=${5:-false}
HYPOTHESIS=${6:-n/a}

BASE=/opt/crypto-quant-lab
REPO=$BASE/repo
RESULTS=$BASE/results            # CQL_RESEARCH_DIR on EC2 (outside the git checkout)
RUN_USER=ec2-user
BUCKET=$(cat "$BASE/etc/artifacts-bucket" 2>/dev/null || true)

# Defense in depth: re-validate everything the SSM document already restricted.
[[ $ACTION =~ ^(status|sync|download|pipeline|rescore)$ ]] || { echo "bad action"; exit 64; }
[[ $SHA =~ ^[0-9a-f]{40}$ ]] || { echo "bad sha"; exit 64; }
[[ $STRATEGY =~ ^[A-Z][A-Za-z0-9]{2,63}$ ]] || { echo "bad strategy"; exit 64; }
[[ $EPOCHS =~ ^[1-9][0-9]{0,3}$ ]] || { echo "bad epochs"; exit 64; }
[[ $NO_HYPEROPT =~ ^(true|false)$ ]] || { echo "bad noHyperopt"; exit 64; }
HYPOTHESIS_RE='^[A-Za-z0-9 .,:;()%/+_-]{1,200}$'
[[ $HYPOTHESIS =~ $HYPOTHESIS_RE ]] || { echo "bad hypothesis"; exit 64; }

as_user() { runuser -u "$RUN_USER" -- env CQL_RUNNER=docker CQL_RESEARCH_DIR="$RESULTS" "$@"; }

exec 9>"$BASE/run.lock"
flock -n 9 || { echo "another research job is running"; exit 75; }

if [[ $ACTION == status ]]; then
  as_user git -C "$REPO" log -1 --oneline
  docker ps --filter label=com.docker.compose.project=cql-research
  free -m
  df -h "$BASE"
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
    exit 0
    ;;
  download)
    as_user python3 scripts/research.py download
    ;;
  pipeline)
    args=(pipeline "$STRATEGY" --epochs "$EPOCHS" --hypothesis "$HYPOTHESIS")
    [[ $NO_HYPEROPT == true ]] && args+=(--no-hyperopt)
    set +e
    out=$(as_user python3 scripts/research.py "${args[@]}" 2>&1)
    rc=$?
    set -e
    printf '%s\n' "$out" | tail -n 60
    run_id=$(printf '%s\n' "$out" | sed -n 's/^CQL_RUN_ID=//p' | tail -n 1)
    if [[ -n $run_id && -n $BUCKET ]]; then
      tar -C "$RESULTS/runs" -czf "/tmp/$run_id.tar.gz" "$run_id"
      aws s3 cp --only-show-errors "/tmp/$run_id.tar.gz" "s3://$BUCKET/runs/$run_id.tar.gz"
      rm -f "/tmp/$run_id.tar.gz"
      echo "uploaded s3://$BUCKET/runs/$run_id.tar.gz"
    fi
    # research.py: 0 PASS, 1 FAIL (both are valid research outcomes), 2 NOT VERIFIED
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
