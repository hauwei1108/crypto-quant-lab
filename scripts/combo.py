#!/usr/bin/env python3
"""Score a pre-registered fixed-weight combination of recorded runs.

Reads each member's run.json + trades.csv (no backtest, no exchange access),
builds every member's daily equity-curve returns per stage with the same
`daily_returns()` the pipeline uses, averages them with fixed weights
(daily rebalance) and applies the unchanged `validation_gates.json`.

Usage:
    python3 scripts/combo.py --name H30 --out research/combos/H30 RUN_ID [RUN_ID ...]
    python3 scripts/combo.py --name H30-spot --out research/combos/H30-spot RUN_ID RUN_ID

Exit code: 0 = PASS, 1 = FAIL (same convention as research.py).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research import (  # noqa: E402
    block_bootstrap_mean_ci,
    daily_returns,
    daily_sharpe,
    evaluate_gates,
    read_trades_csv,
)

REPO = Path(__file__).resolve().parent.parent
STAGES = ("is", "oos", "oos_stress")


def dated_returns(trades: List[Dict[str, Any]], m: Dict[str, Any]) -> Dict[date, float]:
    rets = daily_returns(trades, m["backtest_start"], m["backtest_end"], m["starting_balance"])
    first = date.fromisoformat(str(m["backtest_start"])[:10])
    return {first + timedelta(days=i): r for i, r in enumerate(rets)}


def max_drawdown(rets: List[float]) -> float:
    equity, peak, worst = 1.0, 1.0, 0.0
    for r in rets:
        equity *= 1.0 + r
        peak = max(peak, equity)
        worst = max(worst, 1.0 - equity / peak)
    return worst


def combine(members: List[Dict[str, Any]], weights: List[float]) -> Dict[str, Any]:
    """members: [{"run_id", "stages": {stage: {"metrics", "trades"}}}] -> per-stage combo metrics."""
    out: Dict[str, Any] = {}
    for stage in STAGES:
        series = [
            dated_returns(mb["stages"][stage]["trades"], mb["stages"][stage]["metrics"]) for mb in members
        ]
        days = sorted(set().union(*series))
        combo = [sum(w * s.get(d, 0.0) for w, s in zip(weights, series)) for d in days]
        # Trade contributions in combo-return units: profit_abs / member starting balance * weight.
        contrib = [
            w * float(t["profit_abs"]) / float(mb["stages"][stage]["metrics"]["starting_balance"])
            for w, mb in zip(weights, members)
            for t in mb["stages"][stage]["trades"]
        ]
        gains = sum(c for c in contrib if c > 0)
        losses = -sum(c for c in contrib if c < 0)
        total = 1.0
        for r in combo:
            total *= 1.0 + r
        out[stage] = {
            "first_day": days[0].isoformat(),
            "last_day": days[-1].isoformat(),
            "days": len(days),
            "total_trades": len(contrib),
            "profit_total": total - 1.0,
            "profit_factor": gains / losses if losses > 0 else None,
            "max_drawdown_account": max_drawdown(combo),
            "sharpe_daily": daily_sharpe(combo),
            "daily": combo,
        }
    return out


def correlation(a: List[float], b: List[float]) -> float | None:
    try:
        return statistics.correlation(a, b)
    except statistics.StatisticsError:
        return None


def load_member(runs_dir: Path, run_id: str) -> Dict[str, Any]:
    rec = json.loads((runs_dir / run_id / "run.json").read_text(encoding="utf-8"))
    stages = {}
    for stage in STAGES:
        stages[stage] = {
            "metrics": rec["stages"][stage],
            "trades": read_trades_csv(runs_dir / run_id / "trades.csv", stage),
        }
    return {"run_id": run_id, "strategy": rec["strategy"], "verdict": rec["verdict"], "stages": stages}


def score(members: List[Dict[str, Any]], gates: Dict[str, Any]) -> Dict[str, Any]:
    weights = [1.0 / len(members)] * len(members)
    c = combine(members, weights)
    v = evaluate_gates(gates, c["is"], c["oos"], c["oos_stress"], [], c["oos"]["daily"])
    oos_series = [
        dated_returns(mb["stages"]["oos"]["trades"], mb["stages"]["oos"]["metrics"]) for mb in members
    ]
    days = sorted(set().union(*oos_series))
    aligned = [[s.get(d, 0.0) for d in days] for s in oos_series]
    corr = {
        f"{members[i]['run_id']}~{members[j]['run_id']}": correlation(aligned[i], aligned[j])
        for i in range(len(members))
        for j in range(i + 1, len(members))
    }
    sens = {
        str(b): (block_bootstrap_mean_ci(c["oos"]["daily"], 2000, gates["bootstrap_seed"], b) or [None])[0]
        for b in (1, 5, 20)
    }
    return {
        "verdict": v["verdict"],
        "failure_reasons": v["failure_reasons"],
        "gates": v["gates"],
        "bootstrap_daily_mean_ci95": v["bootstrap_daily_mean_ci95"],
        "ci_lower_block_sensitivity": sens,
        "weights": dict(zip([m["run_id"] for m in members], weights)),
        "oos_daily_correlation": corr,
        "stages": {k: {kk: vv for kk, vv in s.items() if kk != "daily"} for k, s in c.items()},
        "members": [
            {"run_id": m["run_id"], "strategy": m["strategy"], "verdict": m["verdict"]} for m in members
        ],
        "gates_config": gates,
    }


def render(name: str, res: Dict[str, Any]) -> str:
    def pct(x):
        return f"{x * 100:.2f}%" if isinstance(x, (int, float)) else "n/a"

    def num(x):
        return f"{x:.3f}" if isinstance(x, (int, float)) else "n/a"

    lines = [
        f"# {name}",
        "",
        f"- **Verdict:** {res['verdict']}",
        "- **Members (equal weight, daily rebalance):**",
    ]
    lines += [
        f"  - `{m['run_id']}` ({m['strategy']['name']}, original verdict {m['verdict']})"
        for m in res["members"]
    ]
    lines += [
        "",
        "## Stages",
        "",
        "| Stage | Trades | Profit | PF | Max DD | Daily Sharpe |",
        "|---|---|---|---|---|---|",
    ]
    for k, s in res["stages"].items():
        lines.append(
            f"| {k} | {s['total_trades']} | {pct(s['profit_total'])} | {num(s['profit_factor'])} "
            f"| {pct(s['max_drawdown_account'])} | {num(s['sharpe_daily'])} |"
        )
    lines += ["", "## Gates", "", "| Gate | Value | Rule | Result |", "|---|---|---|---|"]
    for g in res["gates"]:
        result = "PASS" if g["passed"] else "FAIL"
        lines.append(f"| {g['gate']} | {g['value']!r} | {g['op']} {g['threshold']} | {result} |")
    ci = res["bootstrap_daily_mean_ci95"]
    lines += ["", f"OOS daily mean 95% CI (block bootstrap): {ci}", ""]
    lines += [
        f"CI lower bound, mean block {b} days: {v!r}" for b, v in res["ci_lower_block_sensitivity"].items()
    ]
    lines += ["", "## OOS daily return correlation", ""]
    lines += [f"- {k}: {num(v)}" for k, v in res["oos_daily_correlation"].items()]
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_ids", nargs="+")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--runs-dir", type=Path, default=REPO / "research" / "runs")
    ap.add_argument("--gates", type=Path, default=REPO / "research" / "validation_gates.json")
    args = ap.parse_args(argv)
    if len(args.run_ids) < 2:
        ap.error("a combination needs at least two runs")
    gates = json.loads(args.gates.read_text(encoding="utf-8"))
    members = [load_member(args.runs_dir, r) for r in args.run_ids]
    res = score(members, gates)
    res["name"] = args.name
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (args.out / "summary.md").write_text(render(args.name, res), encoding="utf-8")
    print(render(args.name, res))
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
