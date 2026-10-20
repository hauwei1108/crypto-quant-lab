"""Re-scoring recorded runs (scripts/research.py rescore / import-rescore).

Uses hand-made run records and Freqtrade-shaped result zips; nothing here is
research evidence.
"""

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta

import pytest
from conftest import REPO_ROOT

STRATEGY = "FakeStratV1"
RUN_ID = "20240101-000000_FakeStratV1"


def _trades(start: str, n_days: int, every: int, pnl: float):
    t0 = datetime.fromisoformat(start)
    out = []
    for i in range(0, n_days, every):
        close = t0 + timedelta(days=i, hours=6)
        out.append(
            {
                "pair": "BTC/USDT" if i % 2 else "ETH/USDT",
                "open_date": (close - timedelta(hours=30)).isoformat(sep=" ") + "+00:00",
                "close_date": close.isoformat(sep=" ") + "+00:00",
                "profit_ratio": pnl / 100.0,
                "profit_abs": pnl if i % (every * 3) else -pnl / 2,
            }
        )
    return out


def _stats(start: str, end: str, trades):
    return {
        "trades": trades,
        "backtest_start": start,
        "backtest_end": end,
        "starting_balance": 1000,
        "sharpe": 0.5,
    }


def _write_zip(path, stats):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(path.with_suffix(".json").name, json.dumps({"strategy": {STRATEGY: stats}}))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def workspace(tmp_path):
    ud, research = tmp_path / "ud", tmp_path / "research"
    run_dir = research / "runs" / RUN_ID
    run_dir.mkdir(parents=True)
    spans = {
        "is": ("2020-01-01 00:00:00", "2021-01-01 00:00:00", 366),
        "oos": ("2023-07-01 00:00:00", "2024-07-01 00:00:00", 366),
        "oos_stress": ("2023-07-01 00:00:00", "2024-07-01 00:00:00", 366),
    }
    stages = {}
    for stage, (start, end, days) in spans.items():
        stats = _stats(start, end, _trades(start, days, 4, 12.0 if stage == "is" else 8.0))
        name = f"backtest-result-{stage}.zip"
        digest = _write_zip(ud / "backtest_results" / RUN_ID / stage / name, stats)
        stages[stage] = {
            "total_trades": len(stats["trades"]),
            "profit_total": 0.3,
            "profit_factor": 1.5,
            "max_drawdown_account": 0.1,
            "sharpe": 0.5 if stage == "is" else 0.4,
            "backtest_start": start,
            "backtest_end": end,
            "result_file": name,
            "result_sha256": digest,
        }
    rec = {
        "run_id": RUN_ID,
        "strategy": {"name": STRATEGY},
        "verdict": "FAIL",
        "failure_reasons": ["oos_bootstrap_mean_trade_ci_lower: ..."],
        "stages": stages,
        "validation": {"gates": [{"gate": "x"}], "bootstrap_mean_trade_ci95": [-0.001, 0.01]},
    }
    (run_dir / "run.json").write_text(json.dumps(rec))
    gates = json.loads((REPO_ROOT / "research" / "validation_gates.json").read_text())
    gates.update(bootstrap_samples=300)
    (research / "gates.json").write_text(json.dumps(gates))
    env = dict(
        os.environ,
        CQL_USERDIR=str(ud),
        CQL_GATES=str(research / "gates.json"),
        CQL_RESEARCH_DIR=str(research),
    )
    return {"env": env, "research": research, "run_dir": run_dir, "ud": ud, "tmp": tmp_path}


def _research(ws, *args):
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "research.py"), *args],
        env=ws["env"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300,
    )  # fmt: skip


def test_rescore_from_result_zip(workspace):
    before = (workspace["run_dir"] / "run.json").read_text()
    proc = _research(workspace, "rescore")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    r = json.loads((workspace["run_dir"] / "rescore.json").read_text())
    assert r["status"] == "OK"
    assert set(r["sources"].values()) == {"result zip (sha256 verified)"}
    assert r["oos_days"] == 366
    assert r["sharpe"]["oos_daily"] is not None and r["sharpe"]["oos_freqtrade"] == 0.4
    assert set(r["block_ci_lower_sensitivity"]["by_mean_block_days"]) == {"1", "5", "20"}
    assert [g["gate"] for g in r["legacy"]["gates"]] == [
        "oos_bootstrap_mean_trade_ci_lower",
        "oos_to_is_sharpe_ratio",
    ]
    assert (workspace["run_dir"] / "run.json").read_text() == before, "run.json must stay untouched"
    assert (workspace["run_dir"] / "trades.csv").is_file()
    table = (workspace["research"] / "RESCORE.md").read_text()
    assert RUN_ID in table and "1 → 1" in table


def test_rescore_falls_back_to_trades_csv(workspace):
    assert _research(workspace, "rescore").returncode == 0
    first = json.loads((workspace["run_dir"] / "rescore.json").read_text())
    # Repo checkout: no result zips, but trades.csv + starting_balance in the record.
    import shutil

    shutil.rmtree(workspace["ud"] / "backtest_results")
    rec = json.loads((workspace["run_dir"] / "run.json").read_text())
    for m in rec["stages"].values():
        m["starting_balance"] = 1000
    (workspace["run_dir"] / "run.json").write_text(json.dumps(rec))
    assert _research(workspace, "rescore").returncode == 0
    second = json.loads((workspace["run_dir"] / "rescore.json").read_text())
    assert set(second["sources"].values()) == {"trades.csv"}
    assert second["bootstrap_daily_mean_ci95"] == first["bootstrap_daily_mean_ci95"]
    assert second["sharpe"] == first["sharpe"]


def test_rescore_rejects_tampered_zip(workspace):
    oos_zip = next((workspace["ud"] / "backtest_results" / RUN_ID / "oos").glob("*.zip"))
    with zipfile.ZipFile(oos_zip, "a") as z:
        z.writestr("extra.txt", "x")
    proc = _research(workspace, "rescore")
    assert proc.returncode == 2
    r = json.loads((workspace["run_dir"] / "rescore.json").read_text())
    assert r["verdict"] == "NOT VERIFIED" and "sha256" in r["error"]


def test_rescore_without_trades_is_not_verified(workspace):
    import shutil

    shutil.rmtree(workspace["ud"] / "backtest_results")
    proc = _research(workspace, "rescore")
    assert proc.returncode == 2
    assert json.loads((workspace["run_dir"] / "rescore.json").read_text())["status"] == "NOT VERIFIED"


def test_import_rescore_copies_only_known_runs(workspace, tmp_path):
    src = tmp_path / "ec2" / "rescore-x"
    for run_id in (RUN_ID, "20240101-000001_UnknownV1"):
        d = src / "runs" / run_id
        d.mkdir(parents=True)
        (d / "rescore.json").write_text(
            json.dumps(
                {"run_id": run_id, "strategy": STRATEGY, "verdict": "FAIL", "original": {"verdict": "FAIL"}}
            )
        )
        (d / "trades.csv").write_text("stage,pair,open_date,close_date,profit_ratio,profit_abs\n")
    proc = _research(workspace, "import-rescore", str(src))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (workspace["run_dir"] / "rescore.json").is_file()
    assert not (workspace["research"] / "runs" / "20240101-000001_UnknownV1").exists()
    assert RUN_ID in (workspace["research"] / "RESCORE.md").read_text()
