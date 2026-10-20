"""End-to-end test of scripts/research.py (local runner, synthetic data, stubbed markets).

Writes into a temp research dir, never into the repo's research/ records.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest
from conftest import REPO_ROOT, STRATEGY_DIR


@pytest.fixture
def workspace(tmp_path, synthetic_datadir):
    ud = tmp_path / "ud"
    shutil.copytree(synthetic_datadir, ud / "data" / "binance")
    strategies = tmp_path / "strategies"
    strategies.mkdir()
    shutil.copy(STRATEGY_DIR / "EmaTrendV1.py", strategies)
    shutil.copy(STRATEGY_DIR / "TsMomentumLsV1.py", strategies)
    research = tmp_path / "research"
    (research / "runs").mkdir(parents=True)

    splits = json.loads((REPO_ROOT / "research" / "splits.json").read_text())
    splits["splits"] = {
        "in_sample": "20240115-20240501",
        "out_of_sample": "20240501-20240719",
        "holdout": "20240719-",
    }
    (research / "splits.json").write_text(json.dumps(splits))
    gates = json.loads((REPO_ROOT / "research" / "validation_gates.json").read_text())
    gates.update(oos_min_trades=5, bootstrap_samples=500)
    (research / "gates.json").write_text(json.dumps(gates))
    (research / "FAILED_STRATEGIES.md").write_text("# Failed\n")

    env = dict(
        os.environ,
        CQL_RUNNER="local",
        CQL_FREQTRADE_CMD=f"{sys.executable} {REPO_ROOT / 'tests' / 'offline_freqtrade.py'}",
        CQL_USERDIR=str(ud),
        CQL_STRATEGY_PATH=str(strategies),
        CQL_SPLITS=str(research / "splits.json"),
        CQL_GATES=str(research / "gates.json"),
        CQL_RESEARCH_DIR=str(research),
    )
    return {"env": env, "research": research, "strategies": strategies}


def _research(ws, *args):
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "research.py"), *args],
        env=ws["env"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=900,
    )  # fmt: skip


def test_pipeline_records_complete_run(workspace):
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--epochs", "10", "--hypothesis", "ci smoke")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]

    runs = list((workspace["research"] / "runs").glob("*_EmaTrendV1"))
    assert len(runs) == 1
    rec = json.loads((runs[0] / "run.json").read_text())
    assert rec["verdict"] in ("PASS", "FAIL")
    assert set(rec["stages"]) == {"is_default", "is_optimized", "oos", "oos_stress"}
    assert rec["stages"]["oos_stress"]["fee"] == 0.002
    assert rec["strategy"]["version"] == "1.0.0" and len(rec["strategy"]["sha256"]) == 64
    assert rec["environment"]["freqtrade_version"]
    assert rec["hyperopt"]["epochs"] == 10
    assert (runs[0] / "params.json").is_file() and rec["params"]["strategy_name"] == "EmaTrendV1"
    assert all(f["exists"] for f in rec["data"]["files"])
    assert len(rec["validation"]["gates"]) == 7
    assert rec["validation"]["legacy"]["verdict"] in ("PASS", "FAIL")
    assert all("sharpe_daily" in m and m["starting_balance"] for m in rec["stages"].values())
    header = (runs[0] / "trades.csv").read_text().splitlines()[0]
    assert header == "stage,pair,open_date,close_date,profit_ratio,profit_abs,is_short,funding_fees"
    assert rec["data"]["market"] == "spot"
    assert (runs[0] / "summary.md").is_file()
    assert rec["run_id"] in (workspace["research"] / "RUNS.md").read_text()
    assert not (workspace["strategies"] / "EmaTrendV1.json").exists(), "params file must not linger"
    if rec["verdict"] == "FAIL":
        assert rec["run_id"] in (workspace["research"] / "FAILED_STRATEGIES.md").read_text()


def test_holdout_requires_confirmation(workspace):
    proc = _research(workspace, "backtest", "EmaTrendV1", "--split", "holdout")
    assert proc.returncode == 2
    assert not list((workspace["research"] / "runs").iterdir())


def test_missing_data_is_not_verified(workspace):
    shutil.rmtree(workspace["env"]["CQL_USERDIR"] + "/data")
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    assert proc.returncode == 2
    (run,) = (workspace["research"] / "runs").iterdir()
    rec = json.loads((run / "run.json").read_text())
    assert rec["verdict"] == "NOT VERIFIED" and rec["failure_reasons"]


def test_invalid_strategy_name_rejected(workspace):
    proc = _research(workspace, "pipeline", "../../etc/passwd")
    assert proc.returncode != 0
    assert not list((workspace["research"] / "runs").iterdir())


def test_import_run(workspace, tmp_path):
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]
    run_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    src = workspace["research"] / "runs" / run_id
    assert src.is_dir()

    # Simulate a second checkout (e.g. the GitHub runner) importing the EC2 run.
    other = tmp_path / "other_research"
    (other / "runs").mkdir(parents=True)
    (other / "FAILED_STRATEGIES.md").write_text("# Failed\n")
    env = dict(workspace["env"], CQL_RESEARCH_DIR=str(other))
    ws = dict(workspace, env=env)
    assert _research(ws, "import-run", str(src)).returncode == 0
    assert (other / "runs" / run_id / "run.json").is_file()
    assert run_id in (other / "RUNS.md").read_text()
    assert _research(ws, "import-run", str(src)).returncode != 0, "double import must be refused"


def test_rescore_reproduces_pipeline_verdict(workspace):
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]
    run_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    run_dir = workspace["research"] / "runs" / run_id
    rec = json.loads((run_dir / "run.json").read_text())

    assert _research(workspace, "rescore").returncode == 0
    r = json.loads((run_dir / "rescore.json").read_text())
    assert r["status"] == "OK" and set(r["sources"].values()) == {"result zip (sha256 verified)"}
    assert r["verdict"] == rec["verdict"] and r["reproduces_original_verdict"]
    assert r["bootstrap_daily_mean_ci95"] == rec["validation"]["bootstrap_daily_mean_ci95"]
    assert r["sharpe"]["oos_daily"] == rec["stages"]["oos"]["sharpe_daily"]


def test_futures_strategy_runs_on_futures(workspace):
    proc = _research(workspace, "pipeline", "TsMomentumLsV1", "--no-hyperopt", "--hypothesis", "ci smoke")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]
    (run,) = (workspace["research"] / "runs").glob("*_TsMomentumLsV1")
    rec = json.loads((run / "run.json").read_text())
    assert rec["verdict"] in ("PASS", "FAIL")
    assert rec["data"]["market"] == "futures"
    assert rec["data"]["pairs"][0] == "BTC/USDT:USDT"
    assert rec["costs"]["fee"] == 0.0005 and rec["stages"]["oos_stress"]["fee"] == 0.0015
    assert all(f["exists"] for f in rec["data"]["files"])
    rows = (run / "trades.csv").read_text().splitlines()[1:]
    assert any(r.split(",")[6] == "True" for r in rows), "short trades must be recorded"


def _set_holdout(ws, timerange):
    splits_file = ws["research"] / "splits.json"
    splits = json.loads(splits_file.read_text())
    splits["splits"]["holdout"] = timerange
    splits_file.write_text(json.dumps(splits))


def test_holdout_check_scores_frozen_run_once(workspace):
    _set_holdout(workspace, "20240601-20240719")  # synthetic data ends 2024-07-19
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]
    src_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    runs = workspace["research"] / "runs"

    assert _research(workspace, "holdout", src_id).returncode == 2, "needs --confirm-holdout"
    assert len(list(runs.iterdir())) == 1

    proc = _research(workspace, "holdout", src_id, "--confirm-holdout", "--hypothesis", "ci holdout")
    assert proc.returncode in (0, 1), proc.stdout[-3000:] + proc.stderr[-3000:]
    run_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    rec = json.loads((runs / run_id / "run.json").read_text())
    src = json.loads((runs / src_id / "run.json").read_text())
    assert rec["run_type"] == "holdout" and rec["source_run"] == src_id
    assert set(rec["stages"]) == {"holdout", "holdout_stress"}
    assert rec["stages"]["holdout_stress"]["fee"] == 0.002
    assert rec["strategy"]["sha256"] == src["strategy"]["sha256"]
    assert rec["data"]["splits"] == {"holdout": "20240601-20240719"}
    assert len(rec["validation"]["gates"]) == 7 and rec["verdict"] in ("PASS", "FAIL")
    assert set(rec["validation"]["block_ci_lower_sensitivity"]["by_mean_block_days"]) == {"1", "5", "20"}
    assert {r.split(",")[0] for r in (runs / run_id / "trades.csv").read_text().splitlines()[1:]} <= {
        "holdout",
        "holdout_stress",
    }
    assert run_id in (workspace["research"] / "RUNS.md").read_text()

    # The holdout can be looked at only once, by either command.
    assert _research(workspace, "holdout", src_id, "--confirm-holdout").returncode == 2
    proc = _research(workspace, "backtest", "EmaTrendV1", "--split", "holdout", "--confirm-holdout")
    assert proc.returncode == 2
    assert len(list(runs.iterdir())) == 2
    assert _research(workspace, "rescore").returncode == 0, "rescore skips holdout runs"


def test_holdout_refuses_changed_strategy(workspace):
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    src_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    strategy = workspace["strategies"] / "EmaTrendV1.py"
    strategy.write_text(strategy.read_text() + "\n# edited after the source run\n")

    proc = _research(workspace, "holdout", src_id, "--confirm-holdout")
    assert proc.returncode == 2
    run_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    rec = json.loads((workspace["research"] / "runs" / run_id / "run.json").read_text())
    assert rec["verdict"] == "NOT VERIFIED" and "sha256" in rec["failure_reasons"][0]
    assert not rec["stages"], "no backtest may run on a different strategy version"


def test_holdout_needs_data_to_the_end_of_the_split(workspace):
    _set_holdout(workspace, "20240601-20240901")  # synthetic data ends 2024-07-19
    proc = _research(workspace, "pipeline", "EmaTrendV1", "--no-hyperopt")
    src_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    proc = _research(workspace, "holdout", src_id, "--confirm-holdout")
    assert proc.returncode == 2
    run_id = proc.stdout.strip().splitlines()[-1].removeprefix("CQL_RUN_ID=")
    rec = json.loads((workspace["research"] / "runs" / run_id / "run.json").read_text())
    assert rec["verdict"] == "NOT VERIFIED" and "download first" in rec["failure_reasons"][0]
