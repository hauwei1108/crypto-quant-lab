"""bot_dashboard.py status rules and rendering (synthetic logs and trades — not evidence about any bot)."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone

import bot_dashboard as bd

NOW = datetime(2026, 12, 7, 6, 30, tzinfo=timezone.utc)


def stamp(ts: datetime) -> str:
    return f"{ts:%Y-%m-%d %H:%M:%S},123"


def start(ts: datetime) -> str:
    return f"{stamp(ts)} - freqtrade.loggers - INFO - Verbosity set to 0\n"


def stop(ts: datetime) -> str:
    return f"{stamp(ts)} - freqtrade - INFO - SIGINT received, aborting ...\n"


def beat(ts: datetime, state: str = "RUNNING") -> str:
    return (
        f"{stamp(ts)} - freqtrade.worker - INFO - Bot heartbeat. PID=1, version='2026.9', state='{state}'\n"
    )


def error(ts: datetime, text: str = "RequestTimeout: Connection timeout") -> str:
    return f"{stamp(ts)} - freqtrade.exchange.exchange_ws - ERROR - {text}\n"


def ago(**kw) -> datetime:
    return NOW - timedelta(**kw)


def make_repo(tmp_path, log_text: str, rotated: str = ""):
    """One bot (TsMomentumV3, port 8082) with a log and a trade database."""
    fwd = tmp_path / "forward"
    runtime = fwd / "runtime"
    (runtime / "logs").mkdir(parents=True)
    registry = {
        "TsMomentumV3": {
            "lock": "forward/FORWARD_LOCK.json",
            "compose": "docker-compose.forward.yml",
            "runtime": "forward/runtime",
            "ui_port": 8082,
        }
    }
    (fwd / "BOTS.json").write_text(json.dumps(registry))
    lock = {
        "config": "forward/config.forward.json",
        "db_file": "tradesv3.forward.sqlite",
        "hypothesis": "H14",
    }
    (fwd / "FORWARD_LOCK.json").write_text(json.dumps(lock))
    config = {
        "dry_run": True,
        "dry_run_wallet": 1000,
        "stake_currency": "USDT",
        "max_open_trades": 24,
        "exchange": {"name": "binance"},
    }
    (fwd / "config.forward.json").write_text(json.dumps(config))
    (tmp_path / "docker-compose.forward.yml").write_text("services:\n  freqtrade:\n    mem_limit: 768m\n")
    (runtime / "started_at").write_text("2026-10-20T12:09:27Z\n")
    (runtime / "logs" / "freqtrade.log").write_text(log_text)
    if rotated:
        (runtime / "logs" / "freqtrade.log.1").write_text(rotated)
    con = sqlite3.connect(runtime / "tradesv3.forward.sqlite")
    con.execute(
        "CREATE TABLE trades (pair TEXT, is_open INT, open_date TEXT, close_date TEXT, close_profit_abs REAL)"
    )
    con.executemany(
        "INSERT INTO trades VALUES (?, ?, ?, ?, ?)",
        [
            ("BTC/USDT", 0, "2026-11-01 00:00:00", "2026-11-02 00:00:00", -30.0),
            ("ETH/USDT", 0, "2026-11-03 00:00:00", "2026-11-04 00:00:00", 2.1),
            ("SOL/USDT", 1, "2026-12-01 00:00:00", None, None),
        ],
    )
    con.commit()
    con.close()
    return tmp_path


def collect(repo, ping=True, processes=(480,)):
    return bd.collect(repo, NOW, ping_of=lambda port: ping, processes_of=lambda: list(processes))


def test_scan_log_counts_errors_since_the_last_start_and_in_24_hours(tmp_path):
    log = (
        start(ago(days=3))
        + error(ago(days=2))  # before the last start and older than 24 h
        + stop(ago(hours=5))
        + start(ago(hours=4))
        + error(ago(hours=3))
        + error(ago(minutes=50))
        + beat(ago(minutes=4))
    )
    (tmp_path / "freqtrade.log").write_text(log)
    got = bd.scan_log(tmp_path, NOW)
    assert got["last_start"] == bd.iso(ago(hours=4))
    assert got["last_stop"] == bd.iso(ago(hours=5))
    assert (got["heartbeat"], got["heartbeat_state"]) == (bd.iso(ago(minutes=4)), "RUNNING")
    assert (got["errors_since_start"], got["errors_24h"]) == (2, 2)
    assert got["last_error"]["text"].endswith("RequestTimeout: Connection timeout")


def test_scan_log_adds_up_the_time_without_heartbeats_in_24_hours(tmp_path):
    """The bots must keep running: a stop shows up as hours, a short silence does not."""
    log = start(ago(days=2)) + beat(ago(hours=30))
    log += "".join(beat(ago(minutes=m)) for m in range(23 * 60, 9 * 60 - 1, -5))  # 23 h to 9 h ago
    log += "".join(beat(ago(minutes=m)) for m in range(6 * 60, 20, -5))  # 6 h ago to 25 min ago
    log += beat(ago(minutes=10)) + beat(ago(minutes=5))  # a 15 min silence is not a stop
    (tmp_path / "freqtrade.log").write_text(log)
    # 24 h to 23 h ago (1 h) and 9 h to 6 h ago (3 h)
    assert bd.scan_log(tmp_path, NOW)["down_24h_minutes"] == 240
    (tmp_path / "freqtrade.log").write_text(start(ago(hours=2)) + beat(ago(hours=2)))
    # a log that begins 2 h ago: only those 2 h are judged
    assert bd.scan_log(tmp_path, NOW)["down_24h_minutes"] == 120


def test_row_shows_hours_down_only_for_bots_that_should_be_running(tmp_path):
    quiet = start(ago(hours=20)) + beat(ago(hours=20)) + beat(ago(hours=17)) + beat(ago(minutes=2))
    data = collect(make_repo(tmp_path, quiet))
    cells, code, _ = bd.bot_row(data["bots"][0], bd.statuses(data, NOW)[0], NOW)
    assert code == "ok" and cells[len(bd.HEADERS) - 1] == ("20.0h", "warn")
    long_gone = dict(data["bots"][0], down_24h_minutes=1440)
    assert bd.bot_row(long_gone, ("stopped", "停止", ""), NOW)[0][-1] == ("-", None)
    steady = dict(data["bots"][0], down_24h_minutes=0)
    assert bd.bot_row(steady, ("ok", "運作中", ""), NOW)[0][-1] == ("0", None)


def test_scan_log_reads_the_rotated_file_when_the_current_one_is_short(tmp_path):
    (tmp_path / "freqtrade.log.1").write_text(start(ago(hours=10)) + error(ago(hours=9)))
    (tmp_path / "freqtrade.log").write_text(beat(ago(minutes=2)))
    got = bd.scan_log(tmp_path, NOW)
    assert got["last_start"] == bd.iso(ago(hours=10))
    assert (got["errors_since_start"], got["errors_24h"]) == (1, 1)
    assert bd.scan_log(tmp_path / "missing", NOW) == {"log_error": "no freqtrade.log"}


def test_collect_reads_config_trades_and_log(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)))
    snap = collect(repo)
    bot = snap["bots"][0]
    assert (bot["name"], bot["port"], bot["exchange"], bot["trading_mode"]) == (
        "TsMomentumV3",
        8082,
        "binance",
        "spot",
    )
    assert (bot["open_trades"], bot["open_pairs"], bot["closed_trades"]) == (1, ["SOL/USDT"], 2)
    assert round(bot["profit_abs"], 2) == -27.9
    assert (bot["wallet"], bot["mem_limit_mib"], bot["dry_run"]) == (1000, 768, True)
    assert bot["forward_started"] == "2026-10-20T12:09:27Z"
    assert snap["process_rss_mib"] == [480]
    json.dumps(snap)  # the collector's output crosses wsl.exe as JSON


def test_collect_reports_a_missing_database_instead_of_failing(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)))
    (repo / "forward" / "runtime" / "tradesv3.forward.sqlite").unlink()
    assert collect(repo)["bots"][0]["db_error"] == "no trade database"


def status(tmp_path, log_text, ping):
    return bd.classify(collect(make_repo(tmp_path, log_text), ping=ping)["bots"][0], NOW)[0]


def test_running_needs_api_and_a_fresh_heartbeat_since_the_last_start(tmp_path):
    assert status(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)), ping=True) == "ok"


def test_stale_heartbeat_is_abnormal(tmp_path):
    assert status(tmp_path, start(ago(hours=4)) + beat(ago(minutes=17)), ping=True) == "bad"


def test_heartbeat_from_before_the_restart_does_not_count(tmp_path):
    log = start(ago(hours=4)) + beat(ago(minutes=20)) + stop(ago(minutes=19)) + start(ago(minutes=10))
    assert status(tmp_path, log, ping=True) == "bad"


def test_bot_state_other_than_running_is_abnormal(tmp_path):
    assert status(tmp_path, start(ago(hours=4)) + beat(ago(minutes=1), "STOPPED"), ping=True) == "bad"


def test_just_started_bot_is_starting_with_or_without_api(tmp_path):
    assert status(tmp_path, start(ago(minutes=1)), ping=True) == "starting"
    assert status(tmp_path / "b", start(ago(minutes=1)), ping=False) == "starting"


def test_heartbeat_without_api_is_abnormal(tmp_path):
    assert status(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)), ping=False) == "bad"


def test_stop_within_24_hours_is_flagged_and_an_old_stop_is_not(tmp_path):
    recent = start(ago(hours=6)) + beat(ago(hours=3)) + stop(ago(hours=2))
    assert status(tmp_path, recent, ping=False) == "stopped_recent"
    old = start(ago(days=47)) + beat(ago(days=46, minutes=5)) + stop(ago(days=46))
    assert status(tmp_path / "b", old, ping=False) == "stopped"


def test_recently_stopped_bot_with_an_unaccounted_process_is_starting(tmp_path):
    # A hard kill leaves no stop line; after the restart the process runs before it logs.
    repo = make_repo(tmp_path, start(ago(hours=1)) + beat(ago(minutes=20)))
    booting = collect(repo, ping=False, processes=(290,))
    assert bd.statuses(booting, NOW)[0][0] == "starting"
    assert "啟動中" in bd.render({"host": {"kind": "linux"}, "data": booting, "error": None}, now=NOW)
    assert bd.statuses(collect(repo, ping=False, processes=()), NOW)[0][0] == "stopped_recent"


def test_parse_wsl_list_reads_utf16_output():
    text = "  NAME              STATE           VERSION\r\n* Ubuntu-22.04      Stopped         2\r\n"
    text += "  cql-crypto        Running         2\r\n  aiql-paper        Stopped         2\r\n"
    states = bd.parse_wsl_list(text.encode("utf-16-le"))
    assert states == {"Ubuntu-22.04": "Stopped", "cql-crypto": "Running", "aiql-paper": "Stopped"}
    assert bd.parse_wsl_list(text.encode("utf-8"))["cql-crypto"] == "Running"  # WSL_UTF8=1


def windows_host(state="Running", task="Running"):
    return {"kind": "windows", "distro": "cql-crypto", "distro_state": state, "task": "t", "task_state": task}


def test_render_table_columns_line_up_with_wide_characters(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + error(ago(hours=3)) + beat(ago(minutes=4)))
    snap = {"host": windows_host(), "data": collect(repo), "error": None}
    lines = bd.render(snap, now=NOW).splitlines()
    head = next(i for i, line in enumerate(lines) if line.startswith("Bot"))
    table = lines[head : head + 3]
    assert len({bd.width(line) for line in table}) == 1
    assert "TsMomentumV3" in table[2] and "binance 現貨" in table[2] and "-2.79%" in table[2]
    text = "\n".join(lines)
    assert "freqtrade 1 個" in text and "480 MiB" in text and "上限 768 MiB" in text
    assert "最近一筆錯誤" in text
    assert "\x1b[" not in text and "\x1b[" in bd.render(snap, color=True, now=NOW)


def test_render_a_stopped_distribution_never_asks_for_bot_data():
    snap = {"host": windows_host("Stopped", "Ready"), "data": None, "error": None}
    text = bd.render(snap)
    assert "沒在跑" in text and "Start-ScheduledTask" in text
    assert bd.exit_code(snap) == 1


def test_snapshot_on_windows_does_not_enter_a_stopped_distribution(monkeypatch):
    monkeypatch.setattr(bd, "on_windows", lambda: True)
    monkeypatch.setattr(bd, "distro_state", lambda distro: "Stopped")
    monkeypatch.setattr(bd, "task_state", lambda task: "Ready")

    def boom(*_args):
        raise AssertionError("a stopped distribution must not be woken")

    monkeypatch.setattr(bd, "collect_in_distro", boom)
    args = bd.argparse.Namespace(distro="cql-crypto", repo=None)
    assert bd.snapshot(args)["data"] is None


def test_render_warns_when_nothing_holds_the_distribution_open(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)))
    snap = {"host": windows_host("Running", "Ready"), "data": collect(repo), "error": None}
    assert "排程工作沒在跑" in bd.render(snap, now=NOW)


def test_exit_code_follows_the_worst_bot(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)))
    linux = {"kind": "linux"}
    assert bd.exit_code({"host": linux, "data": collect(repo, ping=True), "error": None}, NOW) == 0
    assert bd.exit_code({"host": linux, "data": collect(repo, ping=False), "error": None}, NOW) == 1
    assert bd.exit_code({"host": linux, "data": None, "error": "collector exited 1"}, NOW) == 2
    assert "role=" in bd.render({"host": linux, "data": collect(repo), "error": None}, now=NOW)
