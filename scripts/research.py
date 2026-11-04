#!/usr/bin/env python3
"""crypto-quant-lab research CLI.

Standard library only (Python >= 3.9) so it runs on the EC2 host; freqtrade
itself runs in the official Docker image (CQL_RUNNER=docker, default) or from
a local install (CQL_RUNNER=local, used by CI).

    python3 scripts/research.py download
    python3 scripts/research.py pipeline EmaTrendV1 --hypothesis "..."
    python3 scripts/research.py backtest EmaTrendV1 --split out_of_sample \
        --params research/runs/<run_id>/params.json
    python3 scripts/research.py holdout <run_id> --confirm-holdout --hypothesis "..."
    python3 scripts/research.py index
    python3 scripts/research.py import-run /path/to/<run_id>
    python3 scripts/research.py rescore [<run_id> ...]
    python3 scripts/research.py import-rescore /path/to/rescore-<ts>

Every pipeline/backtest run writes research/runs/<run_id>/ (run.json,
summary.md, params.json) and refreshes research/RUNS.md. FAIL runs are also
appended to research/FAILED_STRATEGIES.md.

Verdicts: PASS / FAIL (all stages ran, gates evaluated) or NOT VERIFIED
(something did not run, or the run type does not validate anything).
Exit codes: 0 = PASS, 1 = FAIL, 2 = NOT VERIFIED.
"""

from __future__ import annotations

import argparse
import csv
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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "docker-compose.research.yml"
HYPEROPT_LOSS = "SharpeHyperOptLossDaily"
HYPEROPT_SPACES = ["buy", "sell"]
VERDICT_EXIT = {"PASS": 0, "FAIL": 1, "NOT VERIFIED": 2}
# Host role file next to the checkout on EC2 (/opt/crypto-quant-lab/etc/role).
HOST_ROLE_FILE = REPO_ROOT.parent / "etc" / "role"
# Container caps on the dedicated research box (16 GiB, nothing else running).
# A 24-pair 1h hyperopt over the 3.5-year IS was OOM-killed at the 1.5 GiB default.
RESEARCH_BOX_LIMITS = {"CQL_RESEARCH_MEM": "8g", "CQL_RESEARCH_CPUS": "2.0"}
# FreqAI strategies (CLAUDE.md rule 3 exception): official FreqAI image of the same
# release, research box only, with the FreqAI settings merged as a second --config.
FREQAI_IMAGE_TAG = "2026.9_freqai"
FREQAI_CONFIG = "user_data/config.research.freqai.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_safety  # noqa: E402


class Settings:
    """Paths are relative to the repo root (which is /freqtrade in the container)."""

    def __init__(self) -> None:
        self.runner = os.environ.get("CQL_RUNNER", "docker")
        self.freqtrade_cmd = shlex.split(os.environ.get("CQL_FREQTRADE_CMD", "freqtrade"))
        self.config = os.environ.get("CQL_CONFIG", "user_data/config.research.json")
        self.futures_config = os.environ.get("CQL_FUTURES_CONFIG", "user_data/config.research.futures.json")
        self.userdir = os.environ.get("CQL_USERDIR", "user_data")
        self.strategy_path = os.environ.get("CQL_STRATEGY_PATH", "user_data/strategies")
        self.splits_file = REPO_ROOT / os.environ.get("CQL_SPLITS", "research/splits.json")
        self.gates_file = REPO_ROOT / os.environ.get("CQL_GATES", "research/validation_gates.json")
        self.research_dir = REPO_ROOT / os.environ.get("CQL_RESEARCH_DIR", "research")

    def path(self, rel: str) -> Path:
        return REPO_ROOT / rel

    def config_for(self, market: str) -> str:
        return self.futures_config if market == "futures" else self.config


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


def host_role(role_file: Path = HOST_ROLE_FILE) -> str:
    try:
        return role_file.read_text(encoding="utf-8").strip() or "shared"
    except OSError:
        return "shared"


def container_env(role: str, freqai: bool = False) -> Dict[str, str]:
    """Environment for `docker compose run`: bigger caps only on the research box.

    FreqAI runs only there, on the official FreqAI image of the same release.
    """
    env = dict(os.environ)
    if role == "research":
        for key, value in RESEARCH_BOX_LIMITS.items():
            env.setdefault(key, value)
    if freqai:
        if role != "research":
            raise RuntimeError("FreqAI strategies run only on the research box (CLAUDE.md rule 3)")
        env["FREQTRADE_IMAGE_TAG"] = FREQAI_IMAGE_TAG
    return env


def freqtrade(settings: Settings, args: List[str], capture: bool = False, freqai: bool = False) -> str:
    env = None
    if settings.runner == "docker":
        cmd = ["docker", "compose", "-f", COMPOSE_FILE, "run", "--rm", "freqtrade", *args]
        env = container_env(host_role(), freqai)
    elif settings.runner == "local":
        cmd = [*settings.freqtrade_cmd, *args]
    else:
        raise RuntimeError(f"Unknown CQL_RUNNER={settings.runner!r} (docker|local)")
    print("+ " + " ".join(shlex.quote(c) for c in cmd), flush=True)
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=capture, text=True, env=env)
    if proc.returncode != 0:
        tail = (proc.stdout or "")[-2000:] + (proc.stderr or "")[-2000:] if capture else ""
        raise RuntimeError(f"freqtrade {args[0]} failed (exit {proc.returncode}). {tail}".strip())
    return (proc.stdout or "") + (proc.stderr or "") if capture else ""


def freqtrade_version(settings: Settings, freqai: bool = False) -> Optional[str]:
    try:
        out = freqtrade(settings, ["--version"], capture=True, freqai=freqai)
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


def data_fingerprint(
    settings: Settings, exchange: str, pairs: List[str], timeframe: str, market: str = "spot"
) -> list:
    datadir = settings.path(settings.userdir) / "data" / exchange
    if market == "futures":
        datadir, suffix = datadir / "futures", "-futures"
    else:
        suffix = ""
    files = []
    for pair in pairs:
        stem = pair.replace("/", "_").replace(":", "_")
        f = datadir / f"{stem}-{timeframe}{suffix}.feather"
        files.append(
            {
                "file": f.name,
                "exists": f.is_file(),
                "bytes": f.stat().st_size if f.is_file() else None,
                "sha256": sha256_file(f) if f.is_file() else None,
            }
        )
    return files


def uses_freqai(settings: Settings, strategy: str) -> bool:
    """FreqAI strategies hand populate_indicators to self.freqai.start()."""
    path = settings.path(settings.strategy_path) / f"{strategy}.py"
    return path.is_file() and "self.freqai.start(" in path.read_text(encoding="utf-8")


def freqai_config(settings: Settings, strategy: str) -> str:
    """Per-strategy FreqAI settings (config.research.freqai.<Strategy>.json) or the H27 default."""
    own = FREQAI_CONFIG.replace(".json", f".{strategy}.json")
    return own if settings.path(own).is_file() else FREQAI_CONFIG


def config_args(settings: Settings, strategy: str, market: str) -> List[str]:
    args = ["--config", settings.config_for(market)]
    if uses_freqai(settings, strategy):
        args += ["--config", freqai_config(settings, strategy)]
    return args


def reset_freqai_models(settings: Settings, strategy: str) -> Dict[str, Any]:
    """Every FreqAI run trains from scratch: drop saved models/predictions of the identifier.

    Within one run, oos_stress reuses the oos predictions (same window, only fees differ).
    """
    config = freqai_config(settings, strategy)
    cfg_path = settings.path(config)
    identifier = load_json(cfg_path)["freqai"]["identifier"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,63}", identifier):
        raise ValueError(f"bad freqai identifier {identifier!r}")
    shutil.rmtree(settings.path(settings.userdir) / "models" / identifier, ignore_errors=True)
    return {
        "image_tag": FREQAI_IMAGE_TAG,
        "config": config,
        "config_sha256": sha256_file(cfg_path),
        "identifier": identifier,
    }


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


def run_backtest(
    settings: Settings, strategy: str, timerange: str, fee: float, outdir_rel: str, market: str = "spot"
) -> Path:
    outdir = settings.path(outdir_rel)
    outdir.mkdir(parents=True, exist_ok=True)
    freqtrade(
        settings,
        [
            "backtesting",
            *config_args(settings, strategy, market),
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
        freqai=uses_freqai(settings, strategy),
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
    market: str = "spot",
) -> str:
    freqtrade(
        settings,
        [
            "hyperopt",
            *config_args(settings, strategy, market),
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
        freqai=uses_freqai(settings, strategy),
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
    "backtest_days", "trades_per_day", "starting_balance",
]  # fmt: skip
TRADE_COLUMNS = [
    "stage", "pair", "open_date", "close_date", "profit_ratio", "profit_abs", "is_short", "funding_fees",
]  # fmt: skip


def summarize_stats(stats: Dict[str, Any], result_zip: Path) -> Dict[str, Any]:
    metrics = {k: stats.get(k) for k in METRIC_KEYS}
    metrics["exit_reasons"] = {r.get("key"): r.get("trades") for r in stats.get("exit_reason_summary", [])}
    metrics["per_pair"] = {
        r.get("key"): {"trades": r.get("trades"), "profit_total": r.get("profit_total")}
        for r in stats.get("results_per_pair", [])
        if r.get("key") != "TOTAL"
    }
    metrics["sharpe_daily"] = daily_sharpe(stage_daily_returns(stats))
    metrics["yearly_returns"] = yearly_returns(
        stats.get("trades", []), stats["backtest_start"], stats["backtest_end"], stats["starting_balance"]
    )
    metrics["result_file"] = result_zip.name
    metrics["result_sha256"] = sha256_file(result_zip)
    return metrics


def trade_profits(stats: Dict[str, Any]) -> List[float]:
    return [float(t["profit_ratio"]) for t in stats.get("trades", [])]


def trade_rows(stage: str, stats: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The per-trade fields later re-scoring needs (archived as trades.csv in the run dir)."""
    return [{"stage": stage, **{k: t.get(k) for k in TRADE_COLUMNS[1:]}} for t in stats.get("trades", [])]


def write_trades_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TRADE_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_trades_csv(path: Path, stage: str) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8", newline="") as f:
        return [
            dict(r, profit_ratio=float(r["profit_ratio"]), profit_abs=float(r["profit_abs"]))
            for r in csv.DictReader(f)
            if r["stage"] == stage
        ]


# --------------------------------------------------------------------------- daily equity curve


def daily_returns(trades: List[Dict[str, Any]], start: Any, end: Any, starting_balance: float) -> List[float]:
    """Daily returns of the realized equity curve over the whole backtest period.

    P&L is booked on each trade's close day (as Freqtrade's daily_profit and
    SharpeHyperOptLossDaily do); open positions are not marked to market. Days
    without a closed trade count as 0 % days. All pairs share one equity curve,
    so trades of correlated pairs that close together land in the same day.
    """
    first = date.fromisoformat(str(start)[:10])
    end_ts = str(end)
    last = date.fromisoformat(end_ts[:10])
    if end_ts[11:19] in ("", "00:00:00"):
        last -= timedelta(days=1)  # Freqtrade timeranges end exclusive at midnight
    pnl: Dict[date, float] = {}
    for t in trades:
        day = date.fromisoformat(str(t["close_date"])[:10])
        if day < first:
            raise ValueError(f"trade closed {day} before backtest start {first}")
        pnl[day] = pnl.get(day, 0.0) + float(t["profit_abs"])
    if pnl:
        last = max(last, max(pnl))
    equity = float(starting_balance)
    out = []
    day = first
    while day <= last:
        if equity <= 0:
            raise ValueError(f"equity curve hit {equity} on {day}")
        p = pnl.get(day, 0.0)
        out.append(p / equity)
        equity += p
        day += timedelta(days=1)
    return out


def yearly_returns(
    trades: List[Dict[str, Any]], start: Any, end: Any, starting_balance: float
) -> Dict[str, float]:
    """Realized return per calendar year (P&L booked on close day, as daily_returns).

    Report only, not a gate: shows whether a result comes from one good or bad
    year. Every year the backtest period touches is listed, 0 % if no trade closed.
    """
    first, last = int(str(start)[:4]), int(str(end)[:4])
    pnl: Dict[int, float] = {}
    for t in trades:
        year = int(str(t["close_date"])[:4])
        pnl[year] = pnl.get(year, 0.0) + float(t["profit_abs"])
        last = max(last, year)
    equity = float(starting_balance)
    out = {}
    for year in range(first, last + 1):
        p = pnl.get(year, 0.0)
        out[str(year)] = p / equity if equity > 0 else None
        equity += p
    return out


def stage_daily_returns(stats: Dict[str, Any]) -> List[float]:
    return daily_returns(
        stats.get("trades", []), stats["backtest_start"], stats["backtest_end"], stats["starting_balance"]
    )


def daily_sharpe(returns: List[float]) -> Optional[float]:
    """Annualized Sharpe of daily returns (risk-free 0, 365 trading days)."""
    if len(returns) < 2:
        return None
    sd = statistics.stdev(returns)
    return statistics.fmean(returns) / sd * 365**0.5 if sd > 0 else None


# --------------------------------------------------------------------------- validation


def bootstrap_mean_ci(values: List[float], samples: int, seed: int) -> Optional[List[float]]:
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    n = len(values)
    means = sorted(statistics.fmean(rng.choices(values, k=n)) for _ in range(samples))
    return [means[int(0.025 * samples)], means[int(0.975 * samples) - 1]]


def block_bootstrap_mean_ci(
    values: List[float], samples: int, seed: int, mean_block: float
) -> Optional[List[float]]:
    """95 % CI of the mean via the stationary bootstrap (Politis & Romano 1994).

    Resamples blocks of consecutive values with geometric lengths (mean
    `mean_block`), wrapping around the end, so serial dependence inside a block
    survives resampling. mean_block=1 reduces to the iid bootstrap.
    """
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    n = len(values)
    p_new = 1.0 / mean_block
    means = []
    for _ in range(samples):
        i = rng.randrange(n)
        total = 0.0
        for _ in range(n):
            total += values[i]
            i = rng.randrange(n) if rng.random() < p_new else (i + 1) % n
        means.append(total / n)
    means.sort()
    return [means[int(0.025 * samples)], means[int(0.975 * samples) - 1]]


def _ratio(num: Optional[float], den: Optional[float]) -> Optional[float]:
    return num / den if num is not None and den is not None and den > 0 else None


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
    oos_daily: List[float],
) -> Dict[str, Any]:
    """Gate a run. Significance and degradation use the daily equity curve.

    The pre-2026-10-20 per-trade bootstrap and Freqtrade Sharpe ratio are kept
    under "legacy" for comparison only; they do not affect the verdict.
    """
    block_ci = block_bootstrap_mean_ci(
        oos_daily, gates["bootstrap_samples"], gates["bootstrap_seed"], gates["bootstrap_mean_block_days"]
    )
    common = [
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
    ]
    results = common + [
        _gate(
            "oos_bootstrap_daily_mean_ci_lower",
            block_ci[0] if block_ci else None,
            ">",
            gates["oos_bootstrap_mean_ci_lower"],
        ),
        _gate(
            "oos_to_is_daily_sharpe_ratio",
            _ratio(oos_m.get("sharpe_daily"), is_m.get("sharpe_daily")),
            ">=",
            gates["oos_to_is_sharpe_min_ratio"],
        ),
    ]
    trade_ci = bootstrap_mean_ci(oos_profits, gates["bootstrap_samples"], gates["bootstrap_seed"])
    legacy_gates = [
        _gate(
            "oos_bootstrap_mean_trade_ci_lower",
            trade_ci[0] if trade_ci else None,
            ">",
            gates["oos_bootstrap_mean_ci_lower"],
        ),
        _gate(
            "oos_to_is_sharpe_ratio",
            _ratio(oos_m.get("sharpe"), is_m.get("sharpe")),
            ">=",
            gates["oos_to_is_sharpe_min_ratio"],
        ),
    ]
    return {
        "verdict": "PASS" if all(g["passed"] for g in results) else "FAIL",
        "gates": results,
        "bootstrap_daily_mean_ci95": block_ci,
        "legacy": {
            "verdict": "PASS" if all(g["passed"] for g in common + legacy_gates) else "FAIL",
            "gates": legacy_gates,
            "bootstrap_mean_trade_ci95": trade_ci,
        },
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
        *([f"- **Source run (frozen strategy):** {rec['source_run']}"] if rec.get("source_run") else []),
        f"- **Market:** {rec['data'].get('market', 'spot')}",
        f"- **Pairs / timeframe:** {', '.join(rec['data']['pairs'])} / {rec['data']['timeframe']}",
        f"- **Costs:** fee {rec['costs']['fee']} per side; stress fee {rec['costs']['stress_fee']}. "
        + rec["costs"]["note"],
        "",
        "## Stages",
        "",
        "| Stage | Timerange | Actual period | Trades | Profit | PF | Max DD | Sharpe (daily) "
        "| Sharpe (Freqtrade) | Market |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for stage, m in rec["stages"].items():
        lines.append(
            f"| {stage} | {m.get('timerange')} | {m.get('backtest_start')} → {m.get('backtest_end')} "
            f"| {m.get('total_trades')} | {_pct(m.get('profit_total'))} | {_num(m.get('profit_factor'))} "
            f"| {_pct(m.get('max_drawdown_account'))} | {_num(m.get('sharpe_daily'))} "
            f"| {_num(m.get('sharpe'))} "
            f"| {_pct(m.get('market_change'))} |"
        )
    yearly = {stage: m["yearly_returns"] for stage, m in rec["stages"].items() if m.get("yearly_returns")}
    if yearly:
        lines += ["", "## Returns by calendar year (report only, not a gate)", ""]
        for stage, years in yearly.items():
            lines.append(f"- {stage}: " + ", ".join(f"{y} {_pct(v)}" for y, v in years.items()))
    if rec.get("validation"):
        lines += ["", "## Validation gates", "", "| Gate | Value | Rule | Result |", "|---|---|---|---|"]
        for g in rec["validation"]["gates"]:
            val = _num(g["value"]) if isinstance(g["value"], float) else g["value"]
            lines.append(
                f"| {g['gate']} | {val} | {g['op']} {g['threshold']} | {'PASS' if g['passed'] else 'FAIL'} |"
            )
        legacy = rec["validation"].get("legacy")
        if legacy:
            lines += ["", f"Legacy gates (comparison only, not in the verdict): {legacy['verdict']}", ""]
            lines += [
                f"- {g['gate']}: {_num(g['value'])} {g['op']} {g['threshold']}" for g in legacy["gates"]
            ]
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
        stages = rec.get("stages", {})
        oos = stages.get("oos") or stages.get("holdout", {})  # holdout runs fill the OOS columns
        stress = stages.get("oos_stress") or stages.get("holdout_stress", {})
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
        f"- Data: IS {splits.get('in_sample')}, OOS {splits.get('out_of_sample')}"
        + (
            f", holdout {splits['holdout']} (source run {rec.get('source_run')})"
            if "holdout" in splits
            else ""
        ),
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


MARKETS = ("spot", "futures")


def strategy_market(settings: Settings, strategy: str) -> str:
    """Strategies that can short run on USDT-M futures (1x, isolated); all others on spot."""
    validate_strategy_name(strategy)
    path = settings.path(settings.strategy_path) / f"{strategy}.py"
    if not path.is_file():
        return "spot"
    source = path.read_text(encoding="utf-8")
    return "futures" if re.search(r"^\s+can_short\s*=\s*True\b", source, re.MULTILINE) else "spot"


def market_splits(splits_cfg: Dict[str, Any], market: str) -> Dict[str, Any]:
    """splits.json with the pairs/costs of one market (futures overrides the spot defaults)."""
    if market not in MARKETS:
        raise ValueError(f"unknown market {market!r}")
    cfg = {k: v for k, v in splits_cfg.items() if k not in MARKETS}
    if market == "futures":
        cfg.update(splits_cfg["futures"])
    cfg["market"] = market
    return cfg


def new_record(settings: Settings, strategy: str, run_type: str, hypothesis: Optional[str]) -> tuple:
    validate_strategy_name(strategy)
    splits_cfg = market_splits(load_json(settings.splits_file), strategy_market(settings, strategy))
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
            "market": splits_cfg["market"],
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
    freqai = uses_freqai(settings, strategy)
    rec["environment"]["freqtrade_version"] = freqtrade_version(settings, freqai)
    if freqai:
        rec["freqai"] = reset_freqai_models(settings, strategy)
    tf = _strategy_timeframe(settings, strategy)
    rec["data"]["timeframe"] = tf
    rec["data"]["files"] = data_fingerprint(
        settings, splits_cfg["exchange"], splits_cfg["pairs"], tf, splits_cfg["market"]
    )


# --------------------------------------------------------------------------- commands


def cmd_download(settings: Settings, args: argparse.Namespace) -> int:
    splits_cfg = load_json(settings.splits_file)
    markets = MARKETS if args.market == "all" else (args.market,)
    for market in markets:
        cfg = market_splits(splits_cfg, market)
        config = settings.config_for(market)
        # Futures also fetch mark-price candles and funding rates (freqtrade default for
        # --trading-mode futures); backtesting needs both to charge funding.
        freqtrade(
            settings,
            [
                "download-data",
                "--config",
                config,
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
                market,
            ],
        )
        freqtrade(
            settings,
            ["list-data", "--config", config, "--userdir", settings.userdir, "--show-timerange"],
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
        trades: List[Dict[str, Any]] = []

        def stage(name: str, timerange: str, fee: float) -> Dict[str, Any]:
            set_params(settings, s, params_file)
            zip_path = run_backtest(settings, s, timerange, fee, f"{bt_root}/{name}", cfg["market"])
            stats = load_backtest_stats(zip_path, s)
            m = summarize_stats(stats, zip_path)
            m.update({"timerange": timerange, "fee": fee})
            stages[name] = m
            rec["stages"] = stages
            trades.extend(trade_rows(name, stats))
            write_trades_csv(run_dir / "trades.csv", trades)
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
                cfg["market"],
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
            gates,
            stages[is_name],
            stages["oos"],
            stages["oos_stress"],
            trade_profits(oos_stats),
            stage_daily_returns(oos_stats),
        )
        rec["validation"] = {
            "gates": validation["gates"],
            "bootstrap_daily_mean_ci95": validation["bootstrap_daily_mean_ci95"],
            "legacy": validation["legacy"],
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
    if args.split == "holdout" and _holdout_used(settings):
        print(f"Holdout already used by {', '.join(_holdout_used(settings))}.", file=sys.stderr)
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
            cfg["market"],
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


HOLDOUT_RUN_TYPE = "holdout"


def _run_dirs(settings: Settings) -> List[Path]:
    """Run directories in the active research dir and in the repo's records (EC2 keeps them apart)."""
    roots = {settings.research_dir / "runs", REPO_ROOT / "research" / "runs"}
    return sorted({p.parent.resolve() for root in roots for p in root.glob("*/run.json")})


def _holdout_used(settings: Settings) -> List[str]:
    """Run ids that have already looked at holdout data (a backtest result exists)."""
    used = []
    for d in _run_dirs(settings):
        rec = load_json(d / "run.json")
        is_holdout = rec.get("run_type") in (HOLDOUT_RUN_TYPE, "backtest-holdout")
        if is_holdout and any(m.get("result_file") for m in rec.get("stages", {}).values()):
            used.append(rec["run_id"])
    return used


def cmd_holdout(settings: Settings, args: argparse.Namespace) -> int:
    """Score one recorded run's frozen strategy on the holdout split, once.

    Same gates as the pipeline: holdout at the base fee stands in for OOS,
    holdout at the stress fee for oos_stress, and the degradation gate compares
    the holdout daily Sharpe with the source run's IS daily Sharpe. The strategy
    file must hash to the source run's sha256 and the pairs/costs must match,
    so the only thing that changes is the data period.
    """
    if not args.confirm_holdout:
        print(
            "Holdout is reserved (CLAUDE.md rule 9). Re-run with --confirm-holdout after a "
            "pre-registration is merged and log the use in research/MEMORY.md.",
            file=sys.stderr,
        )
        return 2
    if not re.fullmatch(r"\d{8}-\d{6}_[A-Za-z][A-Za-z0-9_]{2,63}", args.source_run):
        raise ValueError(f"bad run id {args.source_run!r}")
    used = _holdout_used(settings)
    if used:
        print(f"Holdout already used by {', '.join(used)}; it can be looked at only once.", file=sys.stderr)
        return 2
    src_dir = next((d for d in _run_dirs(settings) if d.name == args.source_run), None)
    if src_dir is None:
        raise FileNotFoundError(f"source run {args.source_run} not found")
    src = load_json(src_dir / "run.json")
    if not (src.get("validation") or {}).get("gates"):
        raise ValueError(f"{args.source_run} has no validation gates (not a pipeline run)")
    strategy = src["strategy"]["name"]

    gates = load_json(settings.gates_file)
    rec, run_dir, cfg = new_record(settings, strategy, HOLDOUT_RUN_TYPE, args.hypothesis)
    timerange = cfg["splits"]["holdout"]
    rec["data"]["splits"] = {"holdout": timerange}
    rec["source_run"] = args.source_run
    bt_root = f"{settings.userdir}/backtest_results/{rec['run_id']}"
    try:
        _prepare(settings, rec, strategy, cfg)
        if rec["strategy"]["sha256"] != src["strategy"]["sha256"]:
            raise ValueError(
                f"{strategy}.py sha256 {rec['strategy']['sha256'][:12]} != source run "
                f"{src['strategy']['sha256'][:12]} (not the frozen version)"
            )
        for key in ("market", "pairs", "timeframe"):
            if rec["data"].get(key) != src["data"].get(key, "spot" if key == "market" else None):
                raise ValueError(f"data.{key} differs from the source run")
        if rec["costs"] != src["costs"]:
            raise ValueError("costs differ from the source run")
        params_file: Optional[Path] = None
        if src.get("params"):
            params_file = run_dir / "params.json"
            shutil.copyfile(src_dir / "params.json", params_file)
            rec["params"] = load_json(params_file)
        end = timerange.split("-")[1]
        expected_end = date(int(end[:4]), int(end[4:6]), int(end[6:8])) if end else None

        stages: Dict[str, Any] = {}
        trades: List[Dict[str, Any]] = []

        def stage(name: str, fee: float) -> Dict[str, Any]:
            set_params(settings, strategy, params_file)
            zip_path = run_backtest(settings, strategy, timerange, fee, f"{bt_root}/{name}", cfg["market"])
            stats = load_backtest_stats(zip_path, strategy)
            m = summarize_stats(stats, zip_path)
            m.update({"timerange": timerange, "fee": fee})
            stages[name] = m
            rec["stages"] = stages
            trades.extend(trade_rows(name, stats))
            write_trades_csv(run_dir / "trades.csv", trades)
            # Data must reach the end of the split, or the test silently covers less.
            last = date.fromisoformat(str(stats["backtest_end"])[:10])
            if expected_end and last < expected_end - timedelta(days=1):
                raise ValueError(f"data ends {last}, holdout runs to {expected_end}: download first")
            return stats

        hold = stage("holdout", rec["costs"]["fee"])
        stage("holdout_stress", rec["costs"]["stress_fee"])
        set_params(settings, strategy, None)

        is_name = "is_optimized" if "is_optimized" in src["stages"] else "is"
        hold_daily = stage_daily_returns(hold)
        validation = evaluate_gates(
            gates,
            src["stages"][is_name],
            stages["holdout"],
            stages["holdout_stress"],
            trade_profits(hold),
            hold_daily,
        )
        sensitivity = {}
        for block in RESCORE_BLOCK_SENSITIVITY:
            ci = block_bootstrap_mean_ci(
                hold_daily, RESCORE_SENSITIVITY_SAMPLES, gates["bootstrap_seed"], block
            )
            sensitivity[str(block)] = ci[0] if ci else None
        rec["validation"] = {
            "applies_to": "gates named oos_* are evaluated on the holdout stages; IS daily Sharpe "
            f"comes from {args.source_run} stage {is_name}",
            "gates": validation["gates"],
            "bootstrap_daily_mean_ci95": validation["bootstrap_daily_mean_ci95"],
            "legacy": validation["legacy"],
            "gates_config": gates,
            "holdout_days": len(hold_daily),
            "days_with_pnl": sum(1 for r in hold_daily if r != 0),
            "mean_daily_return": statistics.fmean(hold_daily) if hold_daily else None,
            "block_ci_lower_sensitivity": {
                "samples": RESCORE_SENSITIVITY_SAMPLES,
                "by_mean_block_days": sensitivity,
            },
        }
        rec["verdict"] = validation["verdict"]
        rec["failure_reasons"] = validation["failure_reasons"]
    except Exception as e:  # noqa: BLE001 - every failure must be recorded
        set_params(settings, strategy, None)
        rec["verdict"] = "NOT VERIFIED"
        rec["failure_reasons"] = [f"{type(e).__name__}: {e}"]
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


RESCORE_BLOCK_SENSITIVITY = [1, 5, 20]
RESCORE_SENSITIVITY_SAMPLES = 2000


def _stage_trades(settings: Settings, rec: Dict[str, Any], stage: str, run_dir: Path) -> tuple:
    """(trades, metrics-with-starting_balance, source) for one stage of a recorded run.

    Prefers the original Freqtrade result zip (sha256 must match the record);
    falls back to the trades.csv archived next to run.json.
    """
    m = dict(rec["stages"][stage])
    zip_path = settings.path(settings.userdir) / "backtest_results" / rec["run_id"] / stage / m["result_file"]
    if zip_path.is_file():
        digest = sha256_file(zip_path)
        if digest != m.get("result_sha256"):
            raise ValueError(f"{zip_path.name}: sha256 {digest[:12]} does not match the run record")
        stats = load_backtest_stats(zip_path, rec["strategy"]["name"])
        m["starting_balance"] = stats["starting_balance"]
        return stats.get("trades", []), m, "result zip (sha256 verified)"
    csv_path = run_dir / "trades.csv"
    if csv_path.is_file() and m.get("starting_balance") is not None:
        return read_trades_csv(csv_path, stage), m, "trades.csv"
    raise FileNotFoundError(f"no trades for stage {stage}: {zip_path} missing and no trades.csv")


def rescore_run(settings: Settings, run_dir: Path, gates: Dict[str, Any]) -> Dict[str, Any]:
    rec = load_json(run_dir / "run.json")
    old_val = rec["validation"]
    out: Dict[str, Any] = {
        "run_id": rec["run_id"],
        "strategy": rec["strategy"]["name"],
        "rescored_at_utc": utc_now().isoformat(timespec="seconds"),
        "git_commit": git_info()["commit"],
        "original": {
            "verdict": rec["verdict"],
            "failure_reasons": rec["failure_reasons"],
            "bootstrap_mean_trade_ci95": old_val.get("bootstrap_mean_trade_ci95"),
        },
        "gates_config": gates,
    }
    try:
        is_name = "is_optimized" if "is_optimized" in rec["stages"] else "is"
        stage_m, sources, rows = {}, {}, []
        for stage in (is_name, "oos", "oos_stress"):
            trades, m, sources[stage] = _stage_trades(settings, rec, stage, run_dir)
            rows += trade_rows(stage, {"trades": trades})
            daily = daily_returns(trades, m["backtest_start"], m["backtest_end"], m["starting_balance"])
            m["sharpe_daily"] = daily_sharpe(daily)
            stage_m[stage] = (m, trades, daily)
        is_m, oos_m, stress_m = (stage_m[k][0] for k in (is_name, "oos", "oos_stress"))
        oos_trades, oos_daily = stage_m["oos"][1], stage_m["oos"][2]
        v = evaluate_gates(
            gates, is_m, oos_m, stress_m, [float(t["profit_ratio"]) for t in oos_trades], oos_daily
        )
        if not (run_dir / "trades.csv").is_file():
            write_trades_csv(run_dir / "trades.csv", rows)
        sensitivity = {}
        for block in RESCORE_BLOCK_SENSITIVITY:
            seed = gates["bootstrap_seed"]
            ci = block_bootstrap_mean_ci(oos_daily, RESCORE_SENSITIVITY_SAMPLES, seed, block)
            sensitivity[str(block)] = ci[0] if ci else None
        out.update(
            {
                "status": "OK",
                "sources": sources,
                "verdict": v["verdict"],
                "failure_reasons": v["failure_reasons"],
                "gates": v["gates"],
                "bootstrap_daily_mean_ci95": v["bootstrap_daily_mean_ci95"],
                "legacy": v["legacy"],
                # Sanity check that the same trades were scored: runs recorded before the
                # daily gates must reproduce their verdict under the legacy gates.
                "reproduces_original_verdict": (v["legacy"] if "legacy" not in old_val else v)["verdict"]
                == rec["verdict"],
                "sharpe": {
                    "is_freqtrade": is_m.get("sharpe"),
                    "oos_freqtrade": oos_m.get("sharpe"),
                    "is_daily": is_m["sharpe_daily"],
                    "oos_daily": oos_m["sharpe_daily"],
                },
                "oos_days": len(oos_daily),
                "block_ci_lower_sensitivity": {
                    "samples": RESCORE_SENSITIVITY_SAMPLES,
                    "by_mean_block_days": sensitivity,
                },
            }
        )
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        out.update({"status": "NOT VERIFIED", "verdict": "NOT VERIFIED", "error": f"{type(e).__name__}: {e}"})
    write_json(run_dir / "rescore.json", out)
    return out


def _rank(rows: List[Dict[str, Any]], key: str) -> Dict[str, int]:
    scored = sorted((r for r in rows if r.get(key) is not None), key=lambda r: -r[key])
    return {r["run_id"]: i + 1 for i, r in enumerate(scored)}


def _bp(v: Any) -> str:
    return f"{v * 1e4:+.2f} bp" if isinstance(v, (int, float)) else "n/a"


def render_rescore(research_dir: Path) -> Path:
    rows = []
    for path in sorted((research_dir / "runs").glob("*/rescore.json")):
        r = load_json(path)
        sh = r.get("sharpe", {})
        is_ft, oos_ft = sh.get("is_freqtrade"), sh.get("oos_freqtrade")
        is_d, oos_d = sh.get("is_daily"), sh.get("oos_daily")
        rows.append(
            {
                **r,
                "old_lower": (r["original"].get("bootstrap_mean_trade_ci95") or [None])[0],
                "new_lower": (r.get("bootstrap_daily_mean_ci95") or [None])[0],
                "old_sharpe": oos_ft,
                "new_sharpe": oos_d,
                "old_ratio": _ratio(oos_ft, is_ft),
                "new_ratio": _ratio(oos_d, is_d),
            }
        )
    old_rank, new_rank = _rank(rows, "old_sharpe"), _rank(rows, "new_sharpe")
    lines = [
        "# Re-scoring with the daily-equity-curve gates",
        "",
        "Generated by `python3 scripts/research.py rescore` / `import-rescore` — do not edit by hand.",
        "Old = per-trade iid bootstrap of `profit_ratio` and Freqtrade's `sharpe`. "
        "New = stationary block bootstrap of daily returns of the realized equity curve and "
        "annualized daily Sharpe (see research/MEMORY.md, 2026-10-20). Other gates are unchanged. "
        "Rank = by OOS Sharpe (old / new definition).",
        "",
        "| Run | Strategy | Old verdict | New verdict | Old CI lower (per trade) "
        "| New CI lower (per day) | Old OOS Sharpe | New OOS Sharpe | Old OOS/IS | New OOS/IS "
        "| Rank old → new | Old verdict reproduced | New failure reasons |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        rid = r["run_id"]
        reasons = "; ".join(g.split(":")[0] for g in r.get("failure_reasons", [])) or r.get("error", "")
        lines.append(
            f"| {rid} | {r['strategy']} | {r['original']['verdict']} | **{r['verdict']}** "
            f"| {_pct(r['old_lower'])} | {_bp(r['new_lower'])} | {_num(r['old_sharpe'])} "
            f"| {_num(r['new_sharpe'])} | {_num(r['old_ratio'])} | {_num(r['new_ratio'])} "
            f"| {old_rank.get(rid, 'n/a')} → {new_rank.get(rid, 'n/a')} "
            f"| {'yes' if r.get('reproduces_original_verdict') else 'NO'} | {reasons} |"
        )
    out = research_dir / "RESCORE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def cmd_rescore(settings: Settings, args: argparse.Namespace) -> int:
    """Re-score recorded pipeline runs with the current gates (no new backtests)."""
    gates = load_json(settings.gates_file)
    run_dirs = sorted(p.parent for p in (settings.research_dir / "runs").glob("*/run.json"))
    if args.run_ids:
        run_dirs = [d for d in run_dirs if d.name in set(args.run_ids)]
    worst = 0
    for run_dir in run_dirs:
        rec = load_json(run_dir / "run.json")
        if not (rec.get("validation") or {}).get("gates") or rec.get("run_type") == HOLDOUT_RUN_TYPE:
            continue  # single backtests, holdout checks and NOT VERIFIED runs have nothing to re-score
        r = rescore_run(settings, run_dir, gates)
        print(f"{r['run_id']}: {r['original']['verdict']} -> {r['verdict']} {r.get('error', '')}".rstrip())
        worst = max(worst, VERDICT_EXIT[r["verdict"]])
    print(render_rescore(settings.research_dir))
    return 2 if worst == 2 else 0


RESCORE_FILES = ("rescore.json", "trades.csv")


def cmd_import_rescore(settings: Settings, args: argparse.Namespace) -> int:
    """Copy rescore.json / trades.csv produced on EC2 into runs already in the repo."""
    src = Path(args.rescore_dir).resolve()
    imported = 0
    for run_src in sorted(p for p in (src / "runs").iterdir() if p.is_dir()):
        dest = settings.research_dir / "runs" / run_src.name
        if not (dest / "run.json").is_file():
            print(f"skip {run_src.name}: not a run recorded in this repo")
            continue
        rescore = load_json(run_src / "rescore.json")
        if rescore.get("run_id") != run_src.name:
            raise ValueError(f"{run_src}/rescore.json belongs to {rescore.get('run_id')!r}")
        for name in RESCORE_FILES:
            if (run_src / name).is_file():
                shutil.copyfile(run_src / name, dest / name)
        imported += 1
    print(f"imported {imported} re-scored runs")
    print(render_rescore(settings.research_dir))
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
    p.add_argument("--market", choices=["all", *MARKETS], default="all")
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

    p = sub.add_parser("holdout", help="score a recorded run's frozen strategy on the holdout, once")
    p.add_argument("source_run", help="run id whose strategy file (sha256), pairs and params are tested")
    p.add_argument("--hypothesis", help="what this check is testing (recorded)")
    p.add_argument("--confirm-holdout", action="store_true")
    p.set_defaults(func=cmd_holdout)

    p = sub.add_parser("import-run", help="import a run directory produced on EC2")
    p.add_argument("run_dir")
    p.set_defaults(func=cmd_import_run)

    p = sub.add_parser("rescore", help="re-score recorded runs with the current gates (no backtests)")
    p.add_argument("run_ids", nargs="*", help="default: every pipeline run")
    p.set_defaults(func=cmd_rescore)

    p = sub.add_parser("import-rescore", help="import rescore results produced on EC2")
    p.add_argument("rescore_dir")
    p.set_defaults(func=cmd_import_rescore)

    p = sub.add_parser("index", help="rebuild research/RUNS.md")
    p.set_defaults(func=cmd_index)

    args = parser.parse_args(argv)
    return args.func(Settings(), args)


if __name__ == "__main__":
    sys.exit(main())
