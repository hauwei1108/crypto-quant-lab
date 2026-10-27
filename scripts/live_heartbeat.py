#!/usr/bin/env python3
"""Liveness check of the forward / live bots on the live box, for CloudWatch alarms.

Standard library only (Python >= 3.9). Installed by the CQL-Research entry
script (`sync` on the live box) as /opt/crypto-quant-lab/bin/cql-live-heartbeat
and run every minute by the systemd timer cql-live-heartbeat.timer as ec2-user.

A bot counts as expected while its marker file <expected-dir>/<name> exists
(forward-start writes it, forward-stop removes it). An expected bot is down when
its container is not running, or its freqtrade log has no heartbeat with
state='RUNNING' in the last --max-age-minutes (heartbeat_interval is 300 s).

    python3 scripts/live_heartbeat.py --repo . --expected /opt/crypto-quant-lab/etc/bots-expected
    ... --publish    # also send BotsDown / BotsExpected / MemAvailableMB to CloudWatch (CQL/Live)

The alarms (deploy/cloudformation/cql-live-alerts.yaml) treat missing data as
breaching, so a dead host or a dead timer also alerts. Read-only apart from
the metric upload: it never starts, stops or changes a bot, and reads no
secrets (no /cql-live parameters, no environment dumps).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

NAMESPACE = "CQL/Live"
DEFAULT_REGION = "ap-east-2"
HEARTBEAT = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\S* - \S+ - \w+ - Bot heartbeat\..*state='(\w+)'"
)
TAIL_BYTES = 512 * 1024


def last_heartbeat(log_dir: Path) -> Optional[Tuple[datetime, str]]:
    """Newest heartbeat (UTC time, bot state) in freqtrade.log, else in the rotated freqtrade.log.1."""
    for name in ("freqtrade.log", "freqtrade.log.1"):
        path = log_dir / name
        if not path.is_file():
            continue
        with path.open("rb") as fh:
            fh.seek(max(0, path.stat().st_size - TAIL_BYTES))
            lines = fh.read().decode("utf-8", "replace").splitlines()
        for line in reversed(lines):
            m = HEARTBEAT.match(line)
            if m:
                ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                return ts, m.group(2)
    return None


def container_status(name: str) -> str:
    try:
        out = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Status}}", name],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return out.stdout.strip() if out.returncode == 0 else "missing"


def check_bot(
    repo: Path, bot: Dict, now: datetime, max_age: timedelta, status_of=container_status
) -> Optional[str]:
    """None if the bot is alive, else the reason it counts as down."""
    status = status_of(f"{bot['project']}-freqtrade-1")
    if status != "running":
        return f"container {status}"
    hb = last_heartbeat(repo / bot["runtime"] / "logs")
    if hb is None:
        return "no heartbeat in log"
    ts, state = hb
    if state != "RUNNING":
        return f"bot state {state}"
    if now - ts > max_age:
        return f"last heartbeat {int((now - ts).total_seconds() // 60)} min ago"
    return None


def check_all(
    repo: Path, expected_dir: Path, now: datetime, max_age: timedelta, status_of=container_status
) -> Tuple[List[str], Dict[str, str]]:
    bots = json.loads((repo / "forward" / "BOTS.json").read_text())
    markers = expected_dir.iterdir() if expected_dir.is_dir() else []
    expected = sorted(p.name for p in markers if p.name in bots)
    down = {}
    for name in expected:
        reason = check_bot(repo, bots[name], now, max_age, status_of)
        if reason:
            down[name] = reason
    return expected, down


def mem_available_mb() -> Optional[int]:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def instance_region() -> str:
    """Region from IMDSv2; falls back to ap-east-2 (the live box) off EC2."""
    try:
        req = urllib.request.Request(
            "http://169.254.169.254/latest/api/token",
            method="PUT",
            headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"},
        )
        token = urllib.request.urlopen(req, timeout=2).read().decode()
        req = urllib.request.Request(
            "http://169.254.169.254/latest/meta-data/placement/region",
            headers={"X-aws-ec2-metadata-token": token},
        )
        return urllib.request.urlopen(req, timeout=2).read().decode().strip() or DEFAULT_REGION
    except OSError:
        return DEFAULT_REGION


def publish(metrics: Dict[str, int], region: str) -> int:
    units = {"MemAvailableMB": "Megabytes"}
    data = [{"MetricName": k, "Value": v, "Unit": units.get(k, "Count")} for k, v in metrics.items()]
    cmd = ["aws", "cloudwatch", "put-metric-data", "--region", region, "--namespace", NAMESPACE]
    cmd += ["--metric-data", json.dumps(data)]
    return subprocess.run(cmd, timeout=60).returncode


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--expected", type=Path, required=True, help="directory of marker files, one per bot")
    ap.add_argument("--max-age-minutes", type=int, default=16)
    ap.add_argument("--publish", action="store_true", help="send the metrics to CloudWatch")
    args = ap.parse_args(argv)

    now = datetime.now(timezone.utc)
    expected, down = check_all(args.repo, args.expected, now, timedelta(minutes=args.max_age_minutes))
    for name in expected:
        print(f"{name}: {'DOWN (' + down[name] + ')' if name in down else 'ok'}")
    metrics = {"BotsDown": len(down), "BotsExpected": len(expected)}
    mem = mem_available_mb()
    if mem is not None:
        metrics["MemAvailableMB"] = mem
    print(" ".join(f"{k}={v}" for k, v in metrics.items()))
    if args.publish:
        rc = publish(metrics, instance_region())
        if rc != 0:
            print("put-metric-data failed (instance role needs stack cql-live-alerts)", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
