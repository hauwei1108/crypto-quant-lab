"""live_readiness.py gates and the forward-test lock (synthetic bot data — not evidence)."""

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from check_safety import run_checks
from conftest import REPO_ROOT
from live_readiness import coverage, evaluate, main, max_drawdown, strategy_timeframe, window_band

LOCK = json.loads((REPO_ROOT / "forward" / "FORWARD_LOCK.json").read_text())
START = datetime(2026, 10, 21, tzinfo=timezone.utc)


@pytest.fixture
def repo(tmp_path):
    for rel in ("forward/FORWARD_LOCK.json", "forward/config.forward.json", LOCK["strategy_file"]):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / rel, tmp_path / rel)
    shutil.copytree(REPO_ROOT / "live", tmp_path / "live")
    shutil.copy(REPO_ROOT / "docker-compose.forward.yml", tmp_path)
    registry = json.loads((REPO_ROOT / "forward" / "BOTS.json").read_text())
    (tmp_path / "forward" / "BOTS.json").write_text(json.dumps({"TsMomentumV3": registry["TsMomentumV3"]}))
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


def test_experiment_track(repo):
    now = START + timedelta(days=20)
    trades = [(1 + i, 0.04, 1.5) for i in range(12)]
    _bot(repo, trades, logs=[_heartbeat(now - timedelta(minutes=1))])
    rep, g = _eval(repo, now)
    assert g["research_verdict"] == "FAIL" and rep["verdict"] == "FAIL"  # PASS route unchanged
    exp = {x["gate"]: x["result"] for x in rep["experiment"]["gates"]}
    assert exp["candidate"] == exp["research_gates_except_waived"] == "PASS"  # only the CI gate fails
    assert exp["min_days"] == exp["min_closed_trades"] == "PASS"  # option B: 14 days, 10 trades
    assert "research_verdict" not in exp
    gates_path = repo / "live" / "live_gates.json"
    gates = json.loads(gates_path.read_text())
    gates["experiment_l1"]["sim_check"]["selected"] = "A"
    gates_path.write_text(json.dumps(gates))
    rep, _ = _eval(repo, now)
    exp = {x["gate"]: x["result"] for x in rep["experiment"]["gates"]}
    assert exp["min_days"] == exp["min_closed_trades"] == "FAIL"  # option A: 60 days, 30 trades
    gates["experiment_l1"]["research_gates_waived"] = []
    gates_path.write_text(json.dumps(gates))
    rep, _ = _eval(repo, now)
    assert rep["experiment"]["gates"][1]["result"] == "FAIL"


def test_experiment_gates_file():
    e = json.loads((REPO_ROOT / "live" / "live_gates.json").read_text())["experiment_l1"]
    assert e["research_gates_waived"] == ["oos_bootstrap_daily_mean_ci_lower"]
    assert e["market"] == "spot" and e["capital"]["max_capital_usdt_total"] <= 2000
    cap = e["capital"]
    assert cap["max_capital_usdt_per_bot"] * len(e["candidates"]) <= cap["max_capital_usdt_total"]
    assert 0 < e["kill_rules"]["max_daily_loss_fraction"] < e["kill_rules"]["max_total_loss_fraction"] <= 0.25
    assert e["sim_check"]["selected"] in e["sim_check"]["options"]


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


def _beats(first, last, step=timedelta(minutes=5)):
    out = []
    while first <= last:
        out.append(first)
        first += step
    return out


def test_coverage_counts_running_time_and_gaps():
    """Calendar days overstate a laptop bot: only time with heartbeats counts as running."""
    h = timedelta(hours=1)
    now = START + 24 * h
    # running 00:00-10:00, silent 10:00-19:00 (laptop asleep), running 19:00-24:00
    beats = _beats(START, START + 10 * h) + _beats(START + 19 * h, now)
    seen = coverage(beats, START, now, 4 * h)
    assert (seen["hours_since_start"], seen["hours_running"], seen["hours_down"]) == (24.0, 15.0, 9.0)
    assert seen["running_ratio"] == 0.625 and seen["gaps"] == 1
    assert seen["longest_gaps"] == [{"from": "2026-10-21T10:00Z", "to": "2026-10-21T19:00Z", "hours": 9.0}]
    # 4h closes at 04, 08, 12, 16, 20, 24: the bot was down at 12 and 16, and the 12:00 candle
    # was never the latest one it saw (still down at 16:00); 16:00 was seen late, at 19:00
    assert seen["candles"] == {
        "timeframe_minutes": 240,
        "closes": 6,
        "running_at_close": 4,
        "down_at_close": 2,
        "down_until_next_close": 1,
    }


def test_coverage_edges():
    h = timedelta(hours=1)
    # no heartbeat at all: the whole period is one gap
    seen = coverage([], START, START + 8 * h, 4 * h)
    assert (seen["hours_running"], seen["gaps"], seen["running_ratio"]) == (0.0, 1, 0.0)
    assert seen["candles"]["down_at_close"] == 2 and seen["candles"]["down_until_next_close"] == 1
    # a silence up to the limit is not a gap; the bot stopped 3 h before now is
    beats = [START, START + timedelta(minutes=16), START + timedelta(minutes=32)]
    seen = coverage(beats, START, START + timedelta(minutes=32), None)
    assert (seen["gaps"], seen["hours_down"], seen["candles"]) == (0, 0.0, None)
    seen = coverage(_beats(START, START + 5 * h), START, START + 8 * h, None)
    assert seen["longest_gaps"] == [{"from": "2026-10-21T05:00Z", "to": "2026-10-21T08:00Z", "hours": 3.0}]


def test_strategy_timeframe(repo, tmp_path):
    assert strategy_timeframe(repo / LOCK["strategy_file"]) == timedelta(hours=4)
    other = tmp_path / "X.py"
    other.write_text("class X:\n    timeframe = '15m'\n")
    assert strategy_timeframe(other) == timedelta(minutes=15)
    other.write_text("class X:\n    pass\n")
    assert strategy_timeframe(other) is None and strategy_timeframe(tmp_path / "missing.py") is None


def test_report_shows_running_share_next_to_days(repo, capsys):
    now = START + timedelta(days=2)
    _bot(repo, [], logs=[_heartbeat(t) for t in _beats(START, START + timedelta(days=1))])
    rep, g = _eval(repo, now)
    assert rep["days"] == 2.0 and rep["coverage"]["running_ratio"] == 0.5
    assert g["heartbeat"] == "FAIL"  # the gate itself is unchanged: last heartbeat is a day old
    main(["--repo", str(repo), "--now", now.isoformat()])
    md = capsys.readouterr().out
    assert "| Bot | Started | Days | Running |" in md and "| 2.0 | 50.0% |" in md
    assert "- **Observed running:** 24.0 h of 48.0 h since the start (50.0%)" in md
    assert "running at the close: 6 · down at the close: 6 · of those, still down at the next close: 5" in md
    assert "| 2026-10-22T00:00Z | 2026-10-23T00:00Z | 24.0 |" in md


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
    assert fwd["dry_run"] is True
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


BOTS = json.loads((REPO_ROOT / "forward" / "BOTS.json").read_text())


@pytest.mark.parametrize("name", sorted(BOTS))
def test_every_forward_bot_frozen_from_its_run(name):
    strategy = BOTS[name].get("strategy", name)
    lock = json.loads((REPO_ROOT / BOTS[name]["lock"]).read_text())
    run = json.loads((REPO_ROOT / "research" / "runs" / lock["source_run_id"] / "run.json").read_text())
    assert lock["strategy"] == strategy == run["strategy"]["name"]
    strat = (REPO_ROOT / lock["strategy_file"]).read_bytes()
    assert hashlib.sha256(strat).hexdigest() == run["strategy"]["sha256"]
    assert lock["research_verdict"] == run["verdict"] and not lock["promotion_eligible"]
    fwd = json.loads((REPO_ROOT / lock["config"]).read_text())
    base = "config.research.futures.json" if fwd["trading_mode"] == "futures" else "config.research.json"
    research = json.loads((REPO_ROOT / "user_data" / base).read_text())
    assert fwd["dry_run"] is True
    api = fwd["api_server"]  # monitoring only: secrets come from the EC2-only env file
    assert api["enabled"] and api["listen_port"] == 8080
    assert api["password"] == api["jwt_secret_key"] == api["ws_token"] == ""
    pairs = research["exchange"]["pair_whitelist"]
    wallet = research["dry_run_wallet"]
    if fwd["exchange"]["name"] == "bitget":  # small live experiment: venue and capital cap differ
        experiment = json.loads((REPO_ROOT / "live" / "live_gates.json").read_text())["experiment_l1"]
        assert lock["track"] == "experiment_l1" and strategy in experiment["candidates"]
        assert fwd["trading_mode"] == experiment["market"] == "spot"
        pairs = [p for p in pairs if p != "DASH/USDT"]  # not listed on Bitget spot (2026-10-21)
        wallet = experiment["capital"]["max_capital_usdt_per_bot"]
    else:
        assert fwd["exchange"]["name"] == research["exchange"]["name"]
    for key in ("trading_mode", "stake_currency", "stake_amount", "max_open_trades"):
        assert fwd[key] == research[key], key
    assert fwd["dry_run_wallet"] == wallet
    assert fwd.get("margin_mode") == research.get("margin_mode")
    assert fwd["exchange"]["pair_whitelist"] == pairs
    compose = (REPO_ROOT / BOTS[name]["compose"]).read_text()
    assert f'"--strategy", "{strategy}"' in compose and f"name: {BOTS[name]['project']}\n" in compose
    assert f"./{BOTS[name]['runtime']}:/freqtrade/user_data" in compose
    assert f'"127.0.0.1:{BOTS[name]["ui_port"]}:8080"' in compose


def test_cli_reports_every_bot_side_by_side(tmp_path):
    rc = main(["--now", "2026-10-21T03:00:00Z", "--out", str(tmp_path)])
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rc == 1 and rep["verdict"] == "FAIL"
    assert [b["bot"] for b in rep["bots"]] == list(BOTS)
    md = (tmp_path / "report.md").read_text()
    assert md.count("## ") >= len(BOTS) and "| Bot | Started |" in md
    with pytest.raises(SystemExit):
        main(["--bot", "EmaTrendV1"])


@pytest.fixture
def full_repo(tmp_path):
    for rel in ["forward", "live", "paper", "user_data"]:
        shutil.copytree(REPO_ROOT / rel, tmp_path / rel, ignore=shutil.ignore_patterns("runtime", "data"))
    for f in REPO_ROOT.glob("docker-compose*.yml"):
        shutil.copy(f, tmp_path / f.name)
    for bot in BOTS.values():
        run = json.loads((REPO_ROOT / bot["lock"]).read_text())["source_run_id"]
        shutil.copytree(
            REPO_ROOT / "research" / "runs" / run, tmp_path / "research" / "runs" / run, dirs_exist_ok=True
        )
    return tmp_path


def test_safety_enforces_bot_registry(full_repo):
    assert run_checks(full_repo) == []
    extra = full_repo / "forward" / "h16" / "strategies" / "Other.py"
    extra.write_text("x = 1\n")
    assert run_checks(full_repo), "unlocked file next to a registered bot must fail"
    extra.unlink()
    registry = full_repo / "forward" / "BOTS.json"
    bots = json.loads(registry.read_text())
    registry.write_text(json.dumps({k: v for k, v in bots.items() if k != "TurtleRegimeV2"}))
    assert any("not registered" in p for p in run_checks(full_repo))
    registry.write_text(json.dumps(dict(bots, TurtleRegimeV2=dict(bots["TurtleRegimeV2"], project="other"))))
    assert run_checks(full_repo), "compose project outside cql-forward* must fail"
    registry.write_text(json.dumps(bots))
    compose = full_repo / bots["CsMomentumLsV1"]["compose"]
    compose.write_text(compose.read_text().replace('"CsMomentumLsV1"', '"TurtleRegimeV2"'))
    assert run_checks(full_repo), "compose must run the registered strategy"
    compose.write_text((REPO_ROOT / bots["CsMomentumLsV1"]["compose"]).read_text())
    assert run_checks(full_repo) == []
    text = compose.read_text()
    compose.write_text(text.replace('"127.0.0.1:8084:8080"', '"127.0.0.1:9999:8080"'))
    assert run_checks(full_repo), "API must be published only on the registered loopback port"
    compose.write_text(text.replace("      - ./forward/runtime/api.env\n", ""))
    assert run_checks(full_repo), "API secrets must come from the EC2-only env file"
    compose.write_text(text)
    registry.write_text(json.dumps(dict(bots, TurtleRegimeV2=dict(bots["TurtleRegimeV2"], ui_port=8084))))
    assert any("unique" in p for p in run_checks(full_repo))
    registry.write_text(
        json.dumps(dict(bots, TsMomentumV3Bitget=dict(bots["TsMomentumV3Bitget"], strategy="TurtleRegimeV2")))
    )
    assert run_checks(full_repo), "a second bot must run the strategy its lock names"
