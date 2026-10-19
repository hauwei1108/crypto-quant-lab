#!/usr/bin/env python3
"""crypto-quant-lab research CLI.

Standard library only (Python >= 3.9) so it runs on the EC2 host; freqtrade
itself runs in the official Docker image (CQL_RUNNER=docker, default) or from
a local install (CQL_RUNNER=local, used by CI).

    python3 scripts/research.py download
    python3 scripts/research.py pipeline EmaTrendV1 --hypothesis "..."
    python3 scripts/research.py backtest EmaTrendV1 --split out_of_sample \
        --params research/runs/<run_id>/params.json
    python3 scripts/research.py index
    python3 scripts/research.py import-run /path/to/<run_id>

Every pipeline/backtest run writes research/runs/<run_id>/ (run.json,
summary.md, params.json) and refreshes research/RUNS.md. FAIL runs are also
appended to research/FAILED_STRATEGIES.md.

Verdicts: PASS / FAIL (all stages ran, gates evaluated) or NOT VERIFIED
(something did not run, or the run type does not validate anything).
Exit codes: 0 = PASS, 1 = FAIL, 2 = NOT VERIFIED.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "docker-compose.research.yml"
HYPEROPT_LOSS = "SharpeHyperOptLossDaily"
HYPEROPT_SPACES = ["buy", "sell"]
VERDICT_EXIT = {"PASS": 0, "FAIL": 1, "NOT VERIFIED": 2}

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_safety  # noqa: E402


class Settings:
    """Paths are relative to the repo root (which is /freqtrade in the container)."""

    def __init__(self) -> None:
        self.runner = os.environ.get("CQL_RUNNER", "docker")
        self.freqtrade_cmd = shlex.split(os.environ.get("CQL_FREQTRADE_CMD", "freqtrade"))
        self.config = os.environ.get("CQL_CONFIG", "user_data/config.research.json")
        self.userdir = os.environ.get("CQL_USERDIR", "user_data")
        self.strategy_path = os.environ.get("CQL_STRATEGY_PATH", "user_data/strategies")
        self.splits_file = REPO_ROOT / os.environ.get("CQL_SPLITS", "research/splits.json")
        self.gates_file = REPO_ROOT / os.environ.get("CQL_GATES", "research/validation_gates.json")
        self.research_dir = REPO_ROOT / os.environ.get("CQL_RESEARCH_DIR", "research")

    def path(self, rel: str) -> Path:
        return REPO_ROOT / rel


# --------------------------------------------------------------------------- helpers


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def load_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=False)
        f.write("\n")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def git_info() -> Dict[str, Any]:
    return {
        "commit": git("rev-parse", "HEAD") or None,
        "branch": git("rev-parse", "--abbrev-ref", "HEAD") or None,
        "dirty": bool(git("status", "--porcelain")),
    }


def freqtrade(settings: Settings, args: List[str], capture: bool = False) -> str:
    if settings.runner == "docker":
        cmd = ["docker", "compose", "-f", COMPOSE_FILE, "run", "--rm", "freqtrade", *args]
    elif settings.runner == "local":
        cmd = [*settings.freqtrade_cmd, *args]
    else:
        raise RuntimeError(f"Unknown CQL_RUNNER={settings.runner!r} (docker|local)")
    print("+ " + " ".join(shlex.quote(c) for c in cmd), flush=True)
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=capture, text=True)
    if proc.returncode != 0:
        tail = (proc.stdout or "")[-2000:] + (proc.stderr or "")[-2000:] if capture else ""
        raise RuntimeError(f"freqtrade {args[0]} failed (exit {proc.returncode}). {tail}".strip())
    return (proc.stdout or "") + (proc.stderr or "") if capture else ""


def freqtrade_version(settings: Settings) -> Optional[str]:
    try:
        out = freqtrade(settings, ["--version"], capture=True)
    except RuntimeError:
        return None
    m = re.search(r"freqtrade\s+(\d{4}\.\d+(?:\.\d+)?)", out, re.IGNORECASE)
    return m.group(1) if m else None


def validate_strategy_name(name: str) -> None:
    # Names become file paths; never allow separators or dots.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,63}", name):
        raise ValueError(f"Invalid strategy name: {name!r}")


def strategy_info(settings: Settings, name: str) -> Dict[str, Any]:
    validate_strategy_name(name)
    path = settings.path(settings.strategy_path) / f"{name}.py"
    if not path.is_file():
        raise FileNotFoundError(f"Strategy file not found: {path} (file name must equal class name)")
    source = path.read_text(encoding="utf-8")
    if not re.search(rf"^class\s+{name}\s*\(", source, re.MULTILINE):
        raise ValueError(f"{path.name} does not define class {name}")
    m = re.search(r"def version\(self\)[^:]*:\s*return\s*[\"']([^\"']+)[\"']", source)
    return {
        "name": name,
        "version": m.group(1) if m else None,
        "file": str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path),
        "sha256": sha256_file(path),
    }


def data_fingerprint(settings: Settings, exchange: str, pairs: List[str], timeframe: str) -> list:
    datadir = settings.path(settings.userdir) / "data" / exchange
    files = []
    for pair in pairs:
        f = datadir / f"{pair.replace('/', '_')}-{timeframe}.feather"
        files.append(
            {
                "file": f.name,
                "exists": f.is_file(),
                "bytes": f.stat().st_size if f.is_file() else None,
                "sha256": sha256_file(f) if f.is_file() else None,
            }
        )
    return files


def params_target(settings: Settings, strategy: str) -> Path:
    return settings.path(settings.strategy_path) / f"{strategy}.json"


def set_params(settings: Settings, strategy: str, params_file: Optional[Path]) -> None:
    """Make the strategy's parameter file state explicit before every run."""
    target = params_target(settings, strategy)
    if params_file is None:
        target.unlink(missing_ok=True)
    else:
        shutil.copyfile(params_file, target)


# --------------------------------------------------------------------------- freqtrade steps


def run_backtest(settings: Settings, strategy: str, timerange: str, fee: float, outdir_rel: str) -> Path:
    outdir = settings.path(outdir_rel)
    outdir.mkdir(parents=True, exist_ok=True)
    freqtrade(
        settings,
        [
            "backtesting",
            "--config",
            settings.config,
            "--userdir",
            settings.userdir,
            "--strategy-path",
            settings.strategy_path,
            "--strategy",
            strategy,
            "--timerange",
            timerange,
            "--fee",
            str(fee),
            "--export",
            "trades",
            "--backtest-directory",
            outdir_rel,
            "--cache",
            "none",
        ],
    )
    latest = load_json(outdir / ".last_result.json")["latest_backtest"]
    return outdir / latest


def run_hyperopt(
    settings: Settings,
    strategy: str,
    timerange: str,
    fee: float,
    epochs: int,
    jobs: int,
    min_trades: int,
    random_state: int,
) -> str:
    freqtrade(
        settings,
        [
            "hyperopt",
            "--config",
            settings.config,
            "--userdir",
            settings.userdir,
            "--strategy-path",
            settings.strategy_path,
            "--strategy",
            strategy,
            "--timerange",
            timerange,
            "--fee",
            str(fee),
            "--hyperopt-loss",
            HYPEROPT_LOSS,
            "--spaces",
            *HYPEROPT_SPACES,
            "--epochs",
            str(epochs),
            "-j",
            str(jobs),
            "--min-trades",
            str(min_trades),
            "--random-state",
            str(random_state),
        ],
    )
    pointer = settings.path(settings.userdir) / "hyperopt_results" / ".last_result.json"
    return load_json(pointer)["latest_hyperopt"]


def load_backtest_stats(result_zip: Path, strategy: str) -> Dict[str, Any]:
    with zipfile.ZipFile(result_zip) as z:
        name = result_zip.with_suffix(".json").name
        data = json.loads(z.read(name))
    return data["strategy"][strategy]


METRIC_KEYS = [
    "total_trades", "profit_total", "profit_total_abs", "profit_factor",
    "max_drawdown_account", "sharpe", "sortino", "calmar", "cagr", "winrate",
    "expectancy", "market_change", "p_value", "backtest_start", "backtest_end",
    "backtest_days", "trades_per_day",
]  # fmt: skip


def summarize_stats(stats: Dict[str, Any], result_zip: Path) -> Dict[str, Any]:
    metrics = {k: stats.get(k) for k in METRIC_KEYS}
    metrics["exit_reasons"] = {r.get("key"): r.get("trades") for r in stats.get("exit_reason_summary", [])}
    metrics["per_pair"] = {
        r.get("key"): {"trades": r.get("trades"), "profit_total": r.get("profit_total")}
        for r in stats.get("results_per_pair", [])
        if r.get("key") != "TOTAL"
    }
    metrics["result_file"] = result_zip.name
    metrics["result_sha256"] = sha256_file(result_zip)
    return metrics


def trade_profits(stats: Dict[str, Any]) -> List[float]:
    return [float(t["profit_ratio"]) for t in stats.get("trades", [])]


# --------------------------------------------------------------------------- validation


def bootstrap_mean_ci(values: List[float], samples: int, seed: int) -> Optional[List[float]]:
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    n = len(values)
    means = sorted(statistics.fmean(rng.choices(values, k=n)) for _ in range(samples))
    return [means[int(0.025 * samples)], means[int(0.975 * samples) - 1]]


def _gate(name: str, value: Any, op: str, threshold: float) -> Dict[str, Any]:
    if value is None:
        passed = False
    elif op == ">=":
        passed = value >= threshold
    elif op == ">":
        passed = value > threshold
    elif op == "<=":
        passed = value <= threshold
    else:
        raise ValueError(op)
    return {"gate": name, "value": value, "op": op, "threshold": threshold, "passed": passed}


def evaluate_gates(
    gates: Dict[str, Any],
    is_m: Dict[str, Any],
    oos_m: Dict[str, Any],
    stress_m: Dict[str, Any],
    oos_profits: List[float],
) -> Dict[str, Any]:
    ci = bootstrap_mean_ci(oos_profits, gates["bootstrap_samples"], gates["bootstrap_seed"])
    is_sharpe, oos_sharpe = is_m.get("sharpe"), oos_m.get("sharpe")
    sharpe_ratio = (
        oos_sharpe / is_sharpe if is_sharpe is not None and oos_sharpe is not None and is_sharpe > 0 else None
    )
    results = [
        _gate("oos_min_trades", oos_m.get("total_trades"), ">=", gates["oos_min_trades"]),
        _gate("oos_profit_total", oos_m.get("profit_total"), ">", gates["oos_min_profit_total"]),
        _gate("oos_profit_factor", oos_m.get("profit_factor"), ">=", gates["oos_min_profit_factor"]),
        _gate(
            "oos_max_drawdown_account",
            oos_m.get("max_drawdown_account"),
            "<=",
            gates["oos_max_drawdown_account"],
        ),
        _gate(
            "oos_stress_fee_profit_total",
            stress_m.get("profit_total"),
            ">",
            gates["oos_stress_min_profit_total"],
        ),
        _gate(
            "oos_bootstrap_mean_trade_ci_lower",
            ci[0] if ci else None,
            ">",
            gates["oos_bootstrap_mean_ci_lower"],
        ),
        _gate("oos_to_is_sharpe_ratio", sharpe_ratio, ">=", gates["oos_to_is_sharpe_min_ratio"]),
    ]
    return {
        "verdict": "PASS" if all(g["passed"] for g in results) else "FAIL",
        "gates": results,
        "bootstrap_mean_trade_ci95": ci,
        "failure_reasons": [
            f"{g['gate']}: {g['value']!r} not {g['op']} {g['threshold']}" for g in results if not g["passed"]
        ],
    }


# --------------------------------------------------------------------------- records


def _pct(v: Any) -> str:
    return f"{v * 100:.2f}%" if isinstance(v, (int, float)) else "n/a"


def _num(v: Any) -> str:
    return f"{v:.3f}" if isinstance(v, (int, float)) else "n/a"


def render_summary(rec: Dict[str, Any]) -> str:
    s = rec["strategy"]
    lines = [
        f"# {rec['run_id']}",
        "",
        f"- **Verdict:** {rec['verdict']}",
        f"- **Run type:** {rec['run_type']}",
        f"- **Strategy:** {s['name']} v{s['version']} (`{s['file']}`, sha256 `{s['sha256'][:12]}`)",
        f"- **Git:** {rec['git']['commit']} on {rec['git']['branch']}"
        + (" (dirty working tree)" if rec["git"]["dirty"] else ""),
        f"- **Freqtrade:** {rec['environment']['freqtrade_version']} via {rec['environment']['runner']}",
        f"- **Hypothesis:** {rec.get('hypothesis') or 'n/a'}",
        f"- **Pairs / timeframe:** {', '.join(rec['data']['pairs'])} / {rec['data']['timeframe']}",
        f"- **Costs:** fee {rec['costs']['fee']} per side; stress fee {rec['costs']['stress_fee']}. "
        + rec["costs"]["note"],
        "",
        "## Stages",
        "",
        "| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe | Market |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for stage, m in rec["stages"].items():
        lines.append(
            f"| {stage} | {m.get('timerange')} | {m.get('backtest_start')} → {m.get('backtest_end')} "
            f"| {m.get('total_trades')} | {_pct(m.get('profit_total'))} | {_num(m.get('profit_factor'))} "
            f"| {_pct(m.get('max_drawdown_account'))} | {_num(m.get('sharpe'))} "
            f"| {_pct(m.get('market_change'))} |"
        )
    if rec.get("validation"):
        lines += ["", "## Validation gates", "", "| Gate | Value | Rule | Result |", "|---|---|---|---|"]
        for g in rec["validation"]["gates"]:
            val = _num(g["value"]) if isinstance(g["value"], float) else g["value"]
            lines.append(
                f"| {g['gate']} | {val} | {g['op']} {g['threshold']} | {'PASS' if g['passed'] else 'FAIL'} |"
            )
    if rec.get("params"):
        lines += ["", "## Parameters", "", "```json", json.dumps(rec["params"], indent=2), "```"]
    if rec["failure_reasons"]:
        lines += ["", "## Failure reasons", ""] + [f"- {r}" for r in rec["failure_reasons"]]
    return "\n".join(lines) + "\n"


def rebuild_index(settings: Settings) -> Path:
    runs_dir = settings.research_dir / "runs"
    rows = []
    for run_json in sorted(runs_dir.glob("*/run.json")):
        rec = load_json(run_json)
        oos = rec.get("stages", {}).get("oos", {})
        stress = rec.get("stages", {}).get("oos_stress", {})
        reasons = "; ".join(rec.get("failure_reasons", []))[:160]
        rows.append(
            f"| [{rec['run_id']}](runs/{rec['run_id']}/summary.md) | {rec['strategy']['name']} "
            f"| {rec['strategy'].get('version')} | {rec['run_type']} | **{rec['verdict']}** "
            f"| {oos.get('total_trades', 'n/a')} | {_pct(oos.get('profit_total'))} "
            f"| {_num(oos.get('profit_factor'))} | {_pct(oos.get('max_drawdown_account'))} "
            f"| {_pct(stress.get('profit_total'))} | {reasons} |"
        )
    index = settings.research_dir / "RUNS.md"
    header = [
        "# Research runs index",
        "",
        "Generated by `python3 scripts/research.py index` — do not edit by hand.",
        "",
        "| Run | Strategy | Ver | Type | Verdict | OOS trades | OOS profit | OOS PF | OOS MaxDD "
        "| Stress profit | Reasons |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    index.write_text("\n".join(header + rows) + "\n", encoding="utf-8")
    return index


def append_failure(settings: Settings, rec: Dict[str, Any]) -> None:
    path = settings.research_dir / "FAILED_STRATEGIES.md"
    splits = rec["data"]["splits"]
    entry = [
        "",
        f"## {rec['run_id']} — {rec['strategy']['name']} v{rec['strategy']['version']}",
        "",
        f"- Verdict: FAIL ({rec['run_type']})",
        f"- Hypothesis: {rec.get('hypothesis') or 'n/a'}",
        f"- Data: IS {splits.get('in_sample')}, OOS {splits.get('out_of_sample')}",
        f"- Record: [runs/{rec['run_id']}/summary.md](runs/{rec['run_id']}/summary.md)",
        "- Failed gates:",
        *[f"  - {r}" for r in rec["failure_reasons"]],
        "- Analysis (why it failed, what to try or never retry): _pending_",
    ]
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n".join(entry) + "\n")


def save_record(settings: Settings, run_dir: Path, rec: Dict[str, Any]) -> None:
    write_json(run_dir / "run.json", rec)
    (run_dir / "summary.md").write_text(render_summary(rec), encoding="utf-8")
    rebuild_index(settings)
    if rec["verdict"] == "FAIL":
        append_failure(settings, rec)
    print(
        f"\nRecorded {run_dir.relative_to(REPO_ROOT) if run_dir.is_relative_to(REPO_ROOT) else run_dir}"
        f" -> verdict {rec['verdict']}"
    )
    for reason in rec["failure_reasons"]:
        print(f"  - {reason}")
    print(f"CQL_RUN_ID={rec['run_id']}")  # parsed by deploy automation


def new_record(settings: Settings, strategy: str, run_type: str, hypothesis: Optional[str]) -> tuple:
    validate_strategy_name(strategy)
    splits_cfg = load_json(settings.splits_file)
    run_id = f"{utc_now().strftime('%Y%m%d-%H%M%S')}_{strategy}"
    run_dir = settings.research_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    rec: Dict[str, Any] = {
        "run_id": run_id,
        "run_type": run_type,
        "created_at_utc": utc_now().isoformat(timespec="seconds"),
        "verdict": "NOT VERIFIED",
        "failure_reasons": [],
        "hypothesis": hypothesis,
        "strategy": {"name": strategy, "version": None, "file": None, "sha256": ""},
        "git": git_info(),
        "environment": {"runner": settings.runner, "freqtrade_version": None},
        "data": {
            "exchange": splits_cfg["exchange"],
            "pairs": splits_cfg["pairs"],
            "timeframe": None,
            "splits": {},
            "files": [],
        },
        "costs": splits_cfg["costs"],
        "hyperopt": None,
        "params": None,
        "stages": {},
        "validation": None,
    }
    return rec, run_dir, splits_cfg


def _strategy_timeframe(settings: Settings, strategy: str) -> str:
    source = (settings.path(settings.strategy_path) / f"{strategy}.py").read_text(encoding="utf-8")
    m = re.search(r"^\s+timeframe\s*=\s*[\"']([^\"']+)[\"']", source, re.MULTILINE)
    return m.group(1) if m else "1h"


def _prepare(settings: Settings, rec: Dict[str, Any], strategy: str, splits_cfg: Dict) -> None:
    problems = check_safety.run_checks(REPO_ROOT)
    if problems:
        raise RuntimeError("Safety check failed: " + "; ".join(problems))
    rec["strategy"] = strategy_info(settings, strategy)
    rec["environment"]["freqtrade_version"] = freqtrade_version(settings)
    tf = _strategy_timeframe(settings, strategy)
    rec["data"]["timeframe"] = tf
    rec["data"]["files"] = data_fingerprint(settings, splits_cfg["exchange"], splits_cfg["pairs"], tf)


# --------------------------------------------------------------------------- commands


def cmd_download(settings: Settings, args: argparse.Namespace) -> int:
    cfg = load_json(settings.splits_file)
    freqtrade(
        settings,
        [
            "download-data",
            "--config",
            settings.config,
            "--userdir",
            settings.userdir,
            "--pairs",
            *cfg["pairs"],
            "--timeframes",
            *(args.timeframes or cfg["timeframes"]),
            "--timerange",
            args.timerange or cfg["download_timerange"],
            "--data-format-ohlcv",
            "feather",
            "--trading-mode",
            "spot",
        ],
    )
    freqtrade(
        settings,
        ["list-data", "--config", settings.config, "--userdir", settings.userdir, "--show-timerange"],
    )
    return 0


def cmd_pipeline(settings: Settings, args: argparse.Namespace) -> int:
    gates = load_json(settings.gates_file)
    rec, run_dir, cfg = new_record(
        settings,
        args.strategy,
        "pipeline" if not args.no_hyperopt else "pipeline-no-hyperopt",
        args.hypothesis,
    )
    splits, costs = cfg["splits"], cfg["costs"]
    rec["data"]["splits"] = {"in_sample": splits["in_sample"], "out_of_sample": splits["out_of_sample"]}
    bt_root = f"{settings.userdir}/backtest_results/{rec['run_id']}"
    try:
        _prepare(settings, rec, args.strategy, cfg)
        s = args.strategy
        params_file: Optional[Path] = None
        stages: Dict[str, Any] = {}

        def stage(name: str, timerange: str, fee: float) -> Dict[str, Any]:
            set_params(settings, s, params_file)
            zip_path = run_backtest(settings, s, timerange, fee, f"{bt_root}/{name}")
            stats = load_backtest_stats(zip_path, s)
            m = summarize_stats(stats, zip_path)
            m.update({"timerange": timerange, "fee": fee})
            stages[name] = m
            rec["stages"] = stages
            return stats

        if not args.no_hyperopt:
            stage("is_default", splits["in_sample"], costs["fee"])
            set_params(settings, s, None)
            hyperopt_file = run_hyperopt(
                settings,
                s,
                splits["in_sample"],
                costs["fee"],
                args.epochs,
                args.jobs,
                gates["oos_min_trades"],
                args.random_state,
            )
            exported = params_target(settings, s)
            if not exported.is_file():
                raise RuntimeError(f"hyperopt did not export {exported.name}")
            params_file = run_dir / "params.json"
            shutil.move(str(exported), params_file)
            rec["params"] = load_json(params_file)
            rec["hyperopt"] = {
                "loss": HYPEROPT_LOSS,
                "spaces": HYPEROPT_SPACES,
                "epochs": args.epochs,
                "random_state": args.random_state,
                "min_trades": gates["oos_min_trades"],
                "timerange": splits["in_sample"],
                "result_file": hyperopt_file,
            }
            is_name = "is_optimized"
        else:
            is_name = "is"

        stage(is_name, splits["in_sample"], costs["fee"])
        oos_stats = stage("oos", splits["out_of_sample"], costs["fee"])
        stage("oos_stress", splits["out_of_sample"], costs["stress_fee"])
        set_params(settings, s, None)

        validation = evaluate_gates(
            gates, stages[is_name], stages["oos"], stages["oos_stress"], trade_profits(oos_stats)
        )
        rec["validation"] = {
            "gates": validation["gates"],
            "bootstrap_mean_trade_ci95": validation["bootstrap_mean_trade_ci95"],
            "gates_config": gates,
        }
        rec["verdict"] = validation["verdict"]
        rec["failure_reasons"] = validation["failure_reasons"]
    except Exception as e:  # noqa: BLE001 - every failure must be recorded
        set_params(settings, args.strategy, None)
        rec["verdict"] = "NOT VERIFIED"
        rec["failure_reasons"] = [f"{type(e).__name__}: {e}"]
    save_record(settings, run_dir, rec)
    return VERDICT_EXIT[rec["verdict"]]


def cmd_backtest(settings: Settings, args: argparse.Namespace) -> int:
    if args.split == "holdout" and not args.confirm_holdout:
        print(
            "Holdout is reserved for paper-promotion decisions. Re-run with --confirm-holdout "
            "and log the decision in research/MEMORY.md.",
            file=sys.stderr,
        )
        return 2
    rec, run_dir, cfg = new_record(settings, args.strategy, f"backtest-{args.split}", args.hypothesis)
    timerange = cfg["splits"][args.split]
    fee = args.fee if args.fee is not None else cfg["costs"]["fee"]
    rec["data"]["splits"] = {args.split: timerange}
    try:
        _prepare(settings, rec, args.strategy, cfg)
        params_file = None
        if args.params:
            params_file = run_dir / "params.json"
            shutil.copyfile(REPO_ROOT / args.params, params_file)
            rec["params"] = load_json(params_file)
            rec["params_source"] = args.params
        set_params(settings, args.strategy, params_file)
        zip_path = run_backtest(
            settings,
            args.strategy,
            timerange,
            fee,
            f"{settings.userdir}/backtest_results/{rec['run_id']}/{args.split}",
        )
        set_params(settings, args.strategy, None)
        m = summarize_stats(load_backtest_stats(zip_path, args.strategy), zip_path)
        m.update({"timerange": timerange, "fee": fee})
        rec["stages"] = {args.split: m}
        rec["failure_reasons"] = ["single backtest: no validation gates evaluated"]
    except Exception as e:  # noqa: BLE001
        set_params(settings, args.strategy, None)
        rec["failure_reasons"] = [f"{type(e).__name__}: {e}"]
    rec["verdict"] = "NOT VERIFIED"
    save_record(settings, run_dir, rec)
    return VERDICT_EXIT[rec["verdict"]]


def cmd_import_run(settings: Settings, args: argparse.Namespace) -> int:
    """Bring a run directory produced elsewhere (EC2 via S3) into research/runs."""
    src = Path(args.run_dir).resolve()
    rec = load_json(src / "run.json")
    validate_strategy_name(rec["strategy"]["name"])
    run_id_ok = re.fullmatch(r"\d{8}-\d{6}_[A-Za-z][A-Za-z0-9_]{2,63}", rec["run_id"])
    if not run_id_ok or src.name != rec["run_id"]:
        raise ValueError(f"{src} does not look like a run directory")
    dest = settings.research_dir / "runs" / rec["run_id"]
    if dest.exists():
        raise FileExistsError(f"{dest} already imported")
    shutil.copytree(src, dest)
    rebuild_index(settings)
    if rec["verdict"] == "FAIL":
        append_failure(settings, rec)
    print(f"imported {rec['run_id']} ({rec['verdict']})")
    return 0


def cmd_index(settings: Settings, args: argparse.Namespace) -> int:
    print(rebuild_index(settings))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("download", help="download/append OHLCV for research pairs")
    p.add_argument("--timeframes", nargs="+")
    p.add_argument("--timerange")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("pipeline", help="IS backtest -> hyperopt(IS) -> OOS + stress -> gates -> record")
    p.add_argument("strategy")
    p.add_argument("--hypothesis", help="what this run is testing (recorded)")
    p.add_argument("--epochs", type=int, default=200)
    p.add_argument("--jobs", type=int, default=1, help="hyperopt workers; keep 1 on t4g.medium")
    p.add_argument("--random-state", type=int, default=42)
    p.add_argument("--no-hyperopt", action="store_true", help="validate default parameters only")
    p.set_defaults(func=cmd_pipeline)

    p = sub.add_parser("backtest", help="single recorded backtest (NOT VERIFIED by design)")
    p.add_argument("strategy")
    p.add_argument("--split", choices=["in_sample", "out_of_sample", "holdout"], required=True)
    p.add_argument("--params", help="params.json from an earlier run (repo-relative)")
    p.add_argument("--fee", type=float)
    p.add_argument("--hypothesis")
    p.add_argument("--confirm-holdout", action="store_true")
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("import-run", help="import a run directory produced on EC2")
    p.add_argument("run_dir")
    p.set_defaults(func=cmd_import_run)

    p = sub.add_parser("index", help="rebuild research/RUNS.md")
    p.set_defaults(func=cmd_index)

    args = parser.parse_args(argv)
    return args.func(Settings(), args)


if __name__ == "__main__":
    sys.exit(main())
