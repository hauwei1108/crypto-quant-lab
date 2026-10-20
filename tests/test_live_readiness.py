"""live_readiness.py gates and the forward-test lock (synthetic bot data — not evidence)."""

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from check_safety import run_checks
from conftest import REPO_ROOT
from live_readiness import evaluate, main, max_drawdown, window_band

LOCK = json.loads((REPO_ROOT / "forward" / "FORWARD_LOCK.json").read_text())
START = datetime(2026, 10, 21, tzinfo=timezone.utc)


@pytest.fixture
def repo(tmp_path):
    for rel in ("forward/FORWARD_LOCK.json", "forward/config.forward.json", LOCK["strategy_file"]):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / rel, tmp_path / rel)
    shutil.copytree(REPO_ROOT / "live", tmp_path / "live")
    run = f"research/runs/{LOCK['source_run_id']}"
    shutil.copytree(REPO_ROOT / run, tmp_path / run)
    (tmp_path / "forward" / "runtime" / "logs").mkdir(parents=True)
    return tmp_path


def _bot(repo, trades, logs=(), started=START, open_orders=()):
    rt = repo / "forward" / "runtime"
    (rt / "started_at").write_text(started.strftime("%Y-%m-%dT%H:%M:%SZ"))
    con = sqlite3.connect(rt / LOCK["db_file"])
    con.execute(
        "CREATE TABLE trades (id INTEGER PRIMARY KEY, pair TEXT, is_open BOOLEAN, open_date DATETIME, "
        "close_date DATETIME, close_profit FLOAT, close_profit_abs FLOAT, exit_reason TEXT)"
    )
    con.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, ft_is_open BOOLEAN, order_date DATETIME)")
    for i, (day, ratio, absolute) in enumerate(trades):
        close = START + timedelta(days=day)
        con.execute(
            "INSERT INTO trades VALUES (?, 'BTC/USDT', 0, ?, ?, ?, ?, 'exit_signal')",
            (i, str(close - timedelta(days=1))[:19], str(close)[:19], ratio, absolute),
        )
    for d in open_orders:
        con.execute("INSERT INTO orders (ft_is_open, order_date) VALUES (1, ?)", (str(d)[:19],))
    con.commit()
    con.close()
    (rt / "logs" / "freqtrade.log").write_text("".join(logs))


def _eval(repo, now):
    rt = repo / "forward" / "runtime"
    rep = evaluate(
        repo,
        repo / "forward" / "FORWARD_LOCK.json",
        repo / "live" / "live_gates.json",
        rt / LOCK["db_file"],
        rt / "logs",
        rt / "started_at",
        now,
    )
    return rep, {g["gate"]: g["result"] for g in rep["gates"]}


def _heartbeat(ts):
    return f"{ts:%Y-%m-%d %H:%M:%S},123 - freqtrade.worker - INFO - Bot heartbeat. PID=1, state='RUNNING'\n"


def test_helpers():
    trades = [{"profit_abs": a} for a in (100, -220, 50)]
    assert max_drawdown(trades, 1000) == pytest.approx(220 / 1100)
    assert window_band([0.1, 0.1, -0.1], 2, [0, 100], compound=True) == pytest.approx([-0.01, 0.21])
    assert window_band([1.0], 2, [5, 95], compound=False) is None


def test_not_started(repo):
    rep, g = _eval(repo, START)
    assert g["bot_started"] == "NOT VERIFIED"
    assert rep["verdict"] == "FAIL"  # research verdict FAIL, 0 days, 0 trades


def test_fresh_bot_progress(repo):
    now = START + timedelta(days=10)
    _bot(repo, [(5, 0.04, 2.0)], logs=[_heartbeat(now - timedelta(minutes=5))])
    rep, g = _eval(repo, now)
    assert g["frozen_files_match_lock"] == "PASS"
    assert g["research_verdict"] == "FAIL"
    assert (g["min_days"], g["min_closed_trades"]) == ("FAIL", "FAIL")
    assert g["return_in_backtest_band"] == "NOT VERIFIED"  # too few trades to compare
    assert (g["bot_errors"], g["heartbeat"], g["stale_open_orders"]) == ("PASS", "PASS", "PASS")
    assert rep["days"] == 10.0 and rep["closed_trades"] == 1


def test_mature_bot_every_operational_gate(repo):
    now = START + timedelta(days=70)
    trades = [(1 + 2 * i, 0.04, 1.5) for i in range(32)]
    _bot(repo, trades, logs=[_heartbeat(now - timedelta(minutes=1))])
    rep, g = _eval(repo, now)
    for name in ("min_days", "min_closed_trades", "max_drawdown", "bot_errors", "heartbeat"):
        assert g[name] == "PASS", name
    assert g["mean_trade_in_backtest_band"] in ("PASS", "FAIL")  # compared, not skipped
    assert g["return_in_backtest_band"] in ("PASS", "FAIL")
    assert rep["verdict"] == "FAIL"  # still blocked by the FAIL research run
    assert not rep["promotion_eligible"]


def test_operational_failures(repo):
    now = START + timedelta(days=3)
    logs = [
        "2026-10-20 23:00:00,000 - freqtrade - ERROR - before start, ignored\n",
        "2026-10-22 01:00:00,000 - freqtrade.freqtradebot - ERROR - Unable to create order\n",
        _heartbeat(now - timedelta(hours=2)),
    ]
    _bot(repo, [(1, -0.3, -300.0)], logs=logs, open_orders=[now - timedelta(days=2)])
    _, g = _eval(repo, now)
    assert g["bot_errors"] == "FAIL"
    assert g["heartbeat"] == "FAIL"
    assert g["stale_open_orders"] == "FAIL"
    assert g["max_drawdown"] == "FAIL"  # 30% > OOS 17.4% x 1.5


def test_tampered_strategy_fails(repo):
    (repo / LOCK["strategy_file"]).write_text("# changed\n")
    _, g = _eval(repo, START)
    assert g["frozen_files_match_lock"] == "FAIL"


def test_cli_writes_report(repo, capsys):
    now = START + timedelta(days=2)
    _bot(repo, [], logs=[_heartbeat(now)])
    rc = main(["--repo", str(repo), "--now", now.isoformat(), "--out", str(repo / "out")])
    assert rc == 1
    assert json.loads((repo / "out" / "report.json").read_text())["verdict"] == "FAIL"
    assert "Forward test report" in (repo / "out" / "report.md").read_text()


def test_forward_freeze_matches_source_run():
    run = json.loads((REPO_ROOT / "research" / "runs" / LOCK["source_run_id"] / "run.json").read_text())
    strat = (REPO_ROOT / LOCK["strategy_file"]).read_bytes()
    assert hashlib.sha256(strat).hexdigest() == run["strategy"]["sha256"]
    assert LOCK["research_verdict"] == run["verdict"] and not LOCK["promotion_eligible"]
    fwd = json.loads((REPO_ROOT / "forward" / "config.forward.json").read_text())
    research = json.loads((REPO_ROOT / "user_data" / "config.research.json").read_text())
    assert fwd["dry_run"] is True and fwd["api_server"]["enabled"] is False
    for key in ("trading_mode", "stake_currency", "stake_amount", "max_open_trades", "dry_run_wallet"):
        assert fwd[key] == research[key], key
    assert fwd["exchange"]["pair_whitelist"] == research["exchange"]["pair_whitelist"]


def test_safety_enforces_forward_lock(repo):
    shutil.copytree(REPO_ROOT / "paper", repo / "paper")
    assert run_checks(repo) == []
    (repo / "forward" / "strategies" / "Other.py").write_text("x = 1\n")
    assert run_checks(repo), "unlocked file in forward/strategies must fail"
    (repo / "forward" / "strategies" / "Other.py").unlink()
    lock_path = repo / "forward" / "FORWARD_LOCK.json"
    lock = json.loads(lock_path.read_text())
    lock_path.write_text(json.dumps(dict(lock, promotion_eligible=True)))
    assert run_checks(repo), "a FAIL run must never be promotion-eligible"
    lock_path.write_text(json.dumps(lock))
    cfg_path = repo / "forward" / "config.forward.json"
    cfg = json.loads(cfg_path.read_text())
    cfg_path.write_text(json.dumps(dict(cfg, api_server={"enabled": True})))
    assert run_checks(repo), "modified forward config must fail"
