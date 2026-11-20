"""live_heartbeat.py liveness rules (synthetic logs — not evidence about the live box)."""

import json
from datetime import datetime, timedelta, timezone

from live_heartbeat import check_all, last_heartbeat

NOW = datetime(2026, 10, 27, 4, 0, tzinfo=timezone.utc)
MAX_AGE = timedelta(minutes=16)
BOTS = {
    "TsMomentumV3": {"project": "cql-forward", "runtime": "forward/runtime"},
    "CsMomentumLsV1": {"project": "cql-forward-h16", "runtime": "forward/h16/runtime"},
}


def beat(ts: datetime, state: str = "RUNNING") -> str:
    return (
        f"{ts:%Y-%m-%d %H:%M:%S},123 - freqtrade.worker - INFO - "
        f"Bot heartbeat. PID=1, version='2026.9', state='{state}'\n"
    )


def make_repo(tmp_path, log_text: str):
    (tmp_path / "forward").mkdir(parents=True)
    (tmp_path / "forward" / "BOTS.json").write_text(json.dumps(BOTS))
    logs = tmp_path / "forward" / "runtime" / "logs"
    logs.mkdir(parents=True)
    (logs / "freqtrade.log").write_text(log_text)
    expected = tmp_path / "expected"
    expected.mkdir()
    (expected / "TsMomentumV3").touch()
    return tmp_path, expected


def running(_name):
    return "running"


def test_fresh_heartbeat_is_alive_and_unexpected_bots_are_ignored(tmp_path):
    repo, expected = make_repo(tmp_path, beat(NOW - timedelta(minutes=20)) + beat(NOW - timedelta(minutes=4)))
    assert check_all(repo, expected, NOW, MAX_AGE, running) == (["TsMomentumV3"], {})


def test_stale_heartbeat_stopped_state_or_dead_container_is_down(tmp_path):
    repo, expected = make_repo(tmp_path, beat(NOW - timedelta(minutes=30)))
    _, down = check_all(repo, expected, NOW, MAX_AGE, running)
    assert down == {"TsMomentumV3": "last heartbeat 30 min ago"}

    repo, expected = make_repo(tmp_path / "b", beat(NOW - timedelta(minutes=1), "STOPPED"))
    assert check_all(repo, expected, NOW, MAX_AGE, running)[1] == {"TsMomentumV3": "bot state STOPPED"}

    _, down = check_all(repo, expected, NOW, MAX_AGE, lambda _n: "exited")
    assert down == {"TsMomentumV3": "container exited"}


def test_rotated_log_and_missing_heartbeat(tmp_path):
    repo, expected = make_repo(tmp_path, "2026-10-27 03:59:00,1 - freqtrade - INFO - just rotated\n")
    logs = repo / "forward" / "runtime" / "logs"
    assert check_all(repo, expected, NOW, MAX_AGE, running)[1] == {"TsMomentumV3": "no heartbeat in log"}
    (logs / "freqtrade.log.1").write_text(beat(NOW - timedelta(minutes=3)))
    assert last_heartbeat(logs) == (NOW - timedelta(minutes=3), "RUNNING")
    assert check_all(repo, expected, NOW, MAX_AGE, running)[1] == {}
