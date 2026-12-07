#!/usr/bin/env python3
"""Forward-test (dry-run) progress report and P -> L1 promotion gates.

Standard library only (Python >= 3.9) so it runs on the EC2 host next to the
forward-test bot (docker-compose.forward.yml). Reads the bot's sqlite trade
database and log files, compares them with the source research run named in
forward/FORWARD_LOCK.json, and checks every gate in live/live_gates.json
("paper_to_l1"), plus the small-money experiment track ("experiment_l1") as a
separate verdict that never changes the research verdict.

    python3 scripts/live_readiness.py                       # repo defaults
    python3 scripts/live_readiness.py --out /tmp/report     # also writes report.json / report.md

Gate results: PASS / FAIL / NOT VERIFIED (not enough data to compare, or an
input is missing). Overall: FAIL if any gate fails, else NOT VERIFIED if any
gate is not verified, else PASS. Exit codes: 0 = PASS, 1 = FAIL, 2 = NOT VERIFIED.

The report never enables anything: promotion to live stays a human decision
(plans/live-trading-roadmap.md). Dry-run fills are simulated, so even a PASS is
evidence about signals and drawdown, not about live execution.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research import VERDICT_EXIT, daily_returns, read_trades_csv  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
LOG_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\S* - (\S+) - (\w+) - (.*)$")
# Bots log a heartbeat every 300 s (internals.heartbeat_interval). A longer silence than this
# counts as the bot not running; same limit as live_heartbeat.py and bot_dashboard.py.
HEARTBEAT_GAP = timedelta(minutes=16)
TIMEFRAME = re.compile(r"^\s*timeframe\s*=\s*[\"'](\d+)([mhd])[\"']", re.MULTILINE)


def utc(ts: Any) -> datetime:
    """Parse freqtrade/ISO timestamps; naive values are UTC (freqtrade stores UTC)."""
    text = str(ts).strip().replace("T", " ").replace("Z", "+00:00")
    dt = datetime.fromisoformat(text[:26] if "+" not in text[19:] else text)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values: List[float], pct: float) -> float:
    s = sorted(values)
    k = (len(s) - 1) * pct / 100.0
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


# --------------------------------------------------------------------------- inputs


def load_bot_trades(db: Path) -> Dict[str, Any]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT pair, open_date, close_date, close_profit, close_profit_abs, exit_reason "
            "FROM trades WHERE is_open = 0 ORDER BY close_date"
        ).fetchall()
        open_trades = con.execute("SELECT COUNT(*) FROM trades WHERE is_open = 1").fetchone()[0]
        try:
            orders = con.execute("SELECT order_date FROM orders WHERE ft_is_open = 1").fetchall()
        except sqlite3.OperationalError:
            orders = None
    finally:
        con.close()
    closed = [
        {
            "pair": r[0],
            "open_date": str(r[1]),
            "close_date": str(r[2]),
            "profit_ratio": float(r[3] or 0.0),
            "profit_abs": float(r[4] or 0.0),
            "exit_reason": r[5],
        }
        for r in rows
    ]
    return {
        "closed": closed,
        "open_trades": open_trades,
        "open_order_dates": None if orders is None else [str(o[0]) for o in orders if o[0]],
    }


def scan_logs(log_dir: Path, since: datetime) -> Dict[str, Any]:
    files = sorted(log_dir.glob("freqtrade.log*")) if log_dir.is_dir() else []
    errors: List[str] = []
    heartbeats: List[datetime] = []
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = LOG_LINE.match(line.rstrip("\n"))
                if not m:
                    continue
                ts = utc(m.group(1))
                if ts < since:
                    continue
                if m.group(3) in ("ERROR", "CRITICAL"):
                    errors.append(f"{m.group(1)} {m.group(3)} {m.group(2)}: {m.group(4)[:200]}")
                elif "heartbeat" in m.group(4).lower():
                    heartbeats.append(ts)
    errors.sort()
    heartbeats.sort()
    return {
        "files": len(files),
        "errors": errors,
        "heartbeats": heartbeats,
        "last_heartbeat": heartbeats[-1] if heartbeats else None,
    }


def strategy_timeframe(path: Path) -> Optional[timedelta]:
    """Candle length a strategy declares (timeframe = "4h"), or None when it cannot be read."""
    m = TIMEFRAME.search(path.read_text(encoding="utf-8")) if path.is_file() else None
    if not m:
        return None
    return timedelta(minutes=int(m.group(1)) * {"m": 1, "h": 60, "d": 1440}[m.group(2)])


def coverage(
    heartbeats: List[datetime], started: datetime, now: datetime, timeframe: Optional[timedelta]
) -> Dict[str, Any]:
    """How much of the forward period the bot was observed running (information, not a gate).

    "days" in the report are calendar days since started_at; on a laptop the bot is down
    whenever the machine sleeps or is off. Heartbeats closer together than HEARTBEAT_GAP are
    joined into running spans, everything else is a gap. For each candle close since the start:
    was the bot running at that moment (if not, it saw that candle late, at another price), and
    was it still down when the next candle closed (it never saw that candle as the latest one).
    """
    spans: List[List[datetime]] = []
    for ts in heartbeats:
        if spans and ts - spans[-1][1] <= HEARTBEAT_GAP:
            spans[-1][1] = ts
        else:
            spans.append([ts, ts])
    edges = [started] + [t for span in spans for t in span] + [now]
    gaps = [(edges[i], edges[i + 1]) for i in range(0, len(edges), 2)]
    gaps = [(a, b) for a, b in gaps if b - a > HEARTBEAT_GAP]
    total = (now - started).total_seconds() / 3600
    down = sum((b - a).total_seconds() for a, b in gaps) / 3600
    out: Dict[str, Any] = {
        "hours_since_start": round(total, 1),
        "hours_running": round(total - down, 1),
        "running_ratio": round((total - down) / total, 4) if total > 0 else None,
        "gaps": len(gaps),
        "hours_down": round(down, 1),
        "longest_gaps": [
            {
                "from": a.strftime("%Y-%m-%dT%H:%MZ"),
                "to": b.strftime("%Y-%m-%dT%H:%MZ"),
                "hours": round((b - a).total_seconds() / 3600, 1),
            }
            for a, b in sorted(gaps, key=lambda g: g[0] - g[1])[:10]
        ],
        "candles": None,
    }
    if timeframe:
        epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
        close = epoch + timeframe * ((started - epoch) // timeframe + 1)
        closes = down_at_close = missed = 0
        # a gap that ends with a heartbeat is over at that moment; one that runs up to now is not
        still_down = bool(gaps) and gaps[-1][1] == now and (not heartbeats or heartbeats[-1] < now)
        last = len(gaps) - 1 if still_down else len(gaps)
        i = 0
        while close <= now:
            closes += 1
            while i < last and gaps[i][1] <= close:
                i += 1
            if i < len(gaps) and gaps[i][0] < close:
                down_at_close += 1
                missed += gaps[i][1] >= close + timeframe
            close += timeframe
        out["candles"] = {
            "timeframe_minutes": int(timeframe.total_seconds() // 60),
            "closes": closes,
            "running_at_close": closes - down_at_close,
            "down_at_close": down_at_close,
            "down_until_next_close": missed,
        }
    return out


# --------------------------------------------------------------------------- metrics


def max_drawdown(trades: List[Dict[str, Any]], starting_balance: float) -> float:
    """Peak-to-trough drop of the realized (closed-trade) equity, relative to the peak."""
    equity = peak = float(starting_balance)
    worst = 0.0
    for t in trades:
        equity += t["profit_abs"]
        peak = max(peak, equity)
        worst = max(worst, (peak - equity) / peak)
    return worst


def window_band(values: List[float], size: int, pcts: List[float], compound: bool) -> Optional[List[float]]:
    """Percentile band of every contiguous `size`-long window (compounded return or mean)."""
    if size < 1 or size > len(values):
        return None
    stats = []
    for i in range(len(values) - size + 1):
        w = values[i : i + size]
        if compound:
            growth = 1.0
            for r in w:
                growth *= 1.0 + r
            stats.append(growth - 1.0)
        else:
            stats.append(statistics.fmean(w))
    return [percentile(stats, pcts[0]), percentile(stats, pcts[1])]


def gate(name: str, result: str, value: Any, rule: str) -> Dict[str, Any]:
    return {"gate": name, "result": result, "value": value, "rule": rule}


def in_band(value: float, band: Optional[List[float]]) -> str:
    if band is None:
        return "NOT VERIFIED"
    return "PASS" if band[0] <= value <= band[1] else "FAIL"


def evaluate(
    repo: Path,
    lock_path: Path,
    gates_path: Path,
    db: Path,
    log_dir: Path,
    started_file: Path,
    now: datetime,
) -> Dict[str, Any]:
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    all_gates = json.loads(gates_path.read_text(encoding="utf-8"))
    g = all_gates["paper_to_l1"]
    run_dir = repo / "research" / "runs" / lock["source_run_id"]
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    config = json.loads((repo / lock["config"]).read_text(encoding="utf-8"))
    start_balance = float(config["dry_run_wallet"])
    oos = run["stages"]["oos"]
    pcts = g["return_band_percentiles"]

    started = utc(started_file.read_text().strip()) if started_file.is_file() else None
    bot = load_bot_trades(db) if db.is_file() else None
    logs = scan_logs(log_dir, started) if started else None
    closed = bot["closed"] if bot else []
    days = (now - started).total_seconds() / 86400 if started else 0.0
    n = len(closed)
    out: List[Dict[str, Any]] = []

    integrity = [
        (lock["strategy_file"], lock["sha256"]),
        (lock["config"], lock["config_sha256"]),
    ]
    bad = [p for p, h in integrity if not (repo / p).is_file() or sha256_file(repo / p) != h]
    out.append(gate("frozen_files_match_lock", "FAIL" if bad else "PASS", bad or "ok", "sha256 == lock"))
    out.append(
        gate(
            "research_verdict",
            "PASS" if run["verdict"] == g["research_verdict"] else "FAIL",
            f"{run['verdict']} ({lock['source_run_id']})",
            f"== {g['research_verdict']}",
        )
    )
    if started is None:
        out.append(gate("bot_started", "NOT VERIFIED", None, "<runtime>/started_at exists"))
    out.append(
        gate("min_days", "PASS" if days >= g["min_days"] else "FAIL", round(days, 1), f">= {g['min_days']}")
    )
    out.append(
        gate(
            "min_closed_trades",
            "PASS" if n >= g["min_closed_trades"] else "FAIL",
            n,
            f">= {g['min_closed_trades']}",
        )
    )

    enough = n >= g["min_closed_trades"]
    paper_return = sum(t["profit_abs"] for t in closed) / start_balance
    bt_trades = sorted(read_trades_csv(run_dir / "trades.csv", "oos"), key=lambda t: t["close_date"])
    bt_daily = daily_returns(bt_trades, oos["backtest_start"], oos["backtest_end"], oos["starting_balance"])
    day_band = window_band(bt_daily, int(round(days)), pcts, compound=True) if started else None
    out.append(
        gate(
            "return_in_backtest_band",
            in_band(paper_return, day_band) if enough else "NOT VERIFIED",
            {"paper": round(paper_return, 4), "band": day_band and [round(b, 4) for b in day_band]},
            f"total return within OOS {int(round(days))}-day windows p{pcts[0]}..p{pcts[1]}",
        )
    )
    paper_mean = statistics.fmean(t["profit_ratio"] for t in closed) if closed else 0.0
    trade_band = window_band([t["profit_ratio"] for t in bt_trades], n, pcts, compound=False)
    out.append(
        gate(
            "mean_trade_in_backtest_band",
            in_band(paper_mean, trade_band) if enough else "NOT VERIFIED",
            {
                "paper": round(paper_mean, 5),
                "backtest_mean": round(statistics.fmean(t["profit_ratio"] for t in bt_trades), 5),
                "band": trade_band and [round(b, 5) for b in trade_band],
            },
            f"mean profit/trade within OOS {n}-trade windows p{pcts[0]}..p{pcts[1]}",
        )
    )
    dd = max_drawdown(closed, start_balance)
    dd_cap = oos["max_drawdown_account"] * g["max_drawdown_vs_oos_multiple"]
    out.append(
        gate(
            "max_drawdown",
            "PASS" if dd <= dd_cap else "FAIL",
            round(dd, 4),
            f"<= OOS {oos['max_drawdown_account']:.4f} x {g['max_drawdown_vs_oos_multiple']} = {dd_cap:.4f}",
        )
    )

    if logs is None or logs["files"] == 0:
        out.append(gate("bot_errors", "NOT VERIFIED", None, f"<= {g['max_bot_errors']} ERROR/CRITICAL lines"))
        out.append(gate("heartbeat", "NOT VERIFIED", None, f"<= {g['max_heartbeat_age_minutes']} min old"))
    else:
        ne = len(logs["errors"])
        out.append(
            gate(
                "bot_errors",
                "PASS" if ne <= g["max_bot_errors"] else "FAIL",
                {"count": ne, "last": logs["errors"][-5:]},
                f"<= {g['max_bot_errors']} ERROR/CRITICAL lines since start",
            )
        )
        hb = logs["last_heartbeat"]
        age = (now - hb).total_seconds() / 60 if hb else None
        out.append(
            gate(
                "heartbeat",
                "NOT VERIFIED"
                if age is None
                else ("PASS" if age <= g["max_heartbeat_age_minutes"] else "FAIL"),
                None if age is None else round(age, 1),
                f"last heartbeat <= {g['max_heartbeat_age_minutes']} min old",
            )
        )
    order_dates = bot["open_order_dates"] if bot else None
    if order_dates is None:
        out.append(gate("stale_open_orders", "NOT VERIFIED", None, f"<= {g['max_stale_open_orders']}"))
    else:
        cutoff = now - timedelta(hours=g["stale_order_hours"])
        stale = sum(1 for d in order_dates if utc(d) < cutoff)
        out.append(
            gate(
                "stale_open_orders",
                "PASS" if stale <= g["max_stale_open_orders"] else "FAIL",
                stale,
                f"<= {g['max_stale_open_orders']} open orders older than {g['stale_order_hours']} h",
            )
        )

    verdict = overall([x["result"] for x in out])
    seen = None
    if started and logs and logs["files"]:
        seen = coverage(logs["heartbeats"], started, now, strategy_timeframe(repo / lock["strategy_file"]))
    experiment = experiment_gates(all_gates.get("experiment_l1"), lock, run, out, days, n)
    return {
        "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "strategy": f"{lock['strategy']} v{lock['version']}",
        "source_run_id": lock["source_run_id"],
        "started_at_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ") if started else None,
        "days": round(days, 1),
        "coverage": seen,
        "closed_trades": n,
        "open_trades": bot["open_trades"] if bot else None,
        "paper_return": round(paper_return, 4),
        "paper_max_drawdown": round(dd, 4),
        "promotion_eligible": bool(lock.get("promotion_eligible")),
        "verdict": verdict,
        "gates": out,
        "experiment": experiment,
        "recent_trades": closed[-10:],
    }


def experiment_gates(
    e: Optional[Dict[str, Any]],
    lock: Dict[str, Any],
    run: Dict[str, Any],
    base: List[Dict[str, Any]],
    days: float,
    n: int,
) -> Optional[Dict[str, Any]]:
    """Small-money experiment track (live_gates.json "experiment_l1").

    Same evidence as paper_to_l1, except that research gates listed in
    research_gates_waived may fail and the run length comes from the selected
    sim_check option. The research verdict itself is reported unchanged.
    """
    if not e:
        return None
    sim = e["sim_check"]
    opt = sim["options"][sim["selected"]]
    waived = set(e["research_gates_waived"])
    research = run["validation"]["gates"]
    failing = [x["gate"] for x in research if not x["passed"] and x["gate"] not in waived]
    out = [
        gate(
            "candidate",
            "PASS" if lock["strategy"] in e["candidates"] else "FAIL",
            lock["strategy"],
            f"in {e['candidates']}",
        ),
        gate(
            "research_gates_except_waived",
            "FAIL" if failing else "PASS",
            failing or f"research verdict {run['verdict']} (waived: {sorted(waived)})",
            "every research gate passes except the waived ones",
        ),
        gate(
            "min_days",
            "PASS" if days >= opt["min_days"] else "FAIL",
            round(days, 1),
            f">= {opt['min_days']}",
        ),
        gate(
            "min_closed_trades",
            "PASS" if n >= opt["min_closed_trades"] else "FAIL",
            n,
            f">= {opt['min_closed_trades']}",
        ),
    ]
    skip = {"research_verdict", "min_days", "min_closed_trades"}
    out += [x for x in base if x["gate"] not in skip]
    return {"sim_check": sim["selected"], "verdict": overall([x["result"] for x in out]), "gates": out}


def overall(verdicts: List[str]) -> str:
    results = set(verdicts)
    return "FAIL" if "FAIL" in results else "NOT VERIFIED" if "NOT VERIFIED" in results else "PASS"


def bot_label(rep: Dict[str, Any]) -> str:
    """Registry key plus strategy when they differ (e.g. the Bitget copy of a strategy)."""
    bot = rep.get("bot")
    if not bot or rep["strategy"].split()[0] == bot:
        return rep["strategy"]
    return f"{bot} ({rep['strategy']})"


def gate_row(x: Dict[str, Any]) -> str:
    value = json.dumps(x["value"], ensure_ascii=False) if not isinstance(x["value"], str) else x["value"]
    return f"| {x['gate']} | {x['result']} | {value} | {x['rule']} |"


def running_share(seen: Optional[Dict[str, Any]]) -> str:
    return "-" if not seen or seen["running_ratio"] is None else f"{seen['running_ratio'] * 100:.1f}%"


def render_coverage(seen: Optional[Dict[str, Any]]) -> List[str]:
    if not seen:
        return ["- **Observed running:** NOT VERIFIED (no log files)"]
    lines = [
        f"- **Observed running:** {seen['hours_running']} h of {seen['hours_since_start']} h since the start"
        f" ({running_share(seen)}) · silences over {int(HEARTBEAT_GAP.total_seconds() // 60)} min:"
        f" {seen['gaps']}, {seen['hours_down']} h in total"
    ]
    c = seen["candles"]
    if c:
        lines.append(
            f"- **Candle closes ({c['timeframe_minutes']} min):** {c['closes']} · running at the close:"
            f" {c['running_at_close']} · down at the close: {c['down_at_close']}"
            f" · of those, still down at the next close: {c['down_until_next_close']}"
        )
    return lines


def render_bot(rep: Dict[str, Any]) -> List[str]:
    lines = [
        f"## {bot_label(rep)}",
        "",
        f"- **Frozen from:** `{rep['source_run_id']}`",
        f"- **Started:** {rep['started_at_utc'] or 'not started'} · **days:** {rep['days']}",
        *(render_coverage(rep.get("coverage")) if rep["started_at_utc"] else []),
        f"- **Closed trades:** {rep['closed_trades']} · **open:** {rep['open_trades']}",
        f"- **Dry-run return:** {rep['paper_return'] * 100:.2f}%"
        f" · **max DD:** {rep['paper_max_drawdown'] * 100:.2f}%",
        f"- **P -> L1 verdict:** {rep['verdict']}"
        + ("" if rep["promotion_eligible"] else " (not a promotion candidate: research verdict is not PASS)"),
        "",
        "| Gate | Result | Value | Rule |",
        "|---|---|---|---|",
    ]
    for x in rep["gates"]:
        lines.append(gate_row(x))
    exp = rep.get("experiment")
    if exp:
        lines += [
            "",
            f"### Small-money experiment track (sim check {exp['sim_check']}): {exp['verdict']}",
            "",
            "Buying data, not a proven strategy: the research verdict above is unchanged.",
            "",
            "| Gate | Result | Value | Rule |",
            "|---|---|---|---|",
        ]
        lines += [gate_row(x) for x in exp["gates"]]
    seen = rep.get("coverage")
    if seen and seen["longest_gaps"]:
        lines += [
            "",
            "### Longest silences (no heartbeat)",
            "",
            "| From (UTC) | To (UTC) | Hours |",
            "|---|---|---|",
        ]
        lines += [f"| {x['from']} | {x['to']} | {x['hours']} |" for x in seen["longest_gaps"]]
    if rep["recent_trades"]:
        lines += [
            "",
            "### Last closed trades",
            "",
            "| Pair | Open | Close | Profit | Exit |",
            "|---|---|---|---|---|",
        ]
        for t in rep["recent_trades"]:
            lines.append(
                f"| {t['pair']} | {t['open_date'][:16]} | {t['close_date'][:16]} | "
                f"{t['profit_ratio'] * 100:.2f}% | {t['exit_reason']} |"
            )
    return lines + [""]


def render(report: Dict[str, Any]) -> str:
    lines = [
        f"# Forward test report {report['generated_at_utc'][:10]}",
        "",
        "All forward bots side by side, judged on the same pre-registered gates. Dry-run fills are",
        "simulated; this is evidence about signals and drawdown, not live execution.",
        "Days are calendar days since the start; Running is the share of that time with heartbeats.",
        "",
        "| Bot | Started | Days | Running | Closed | Open | Return | Max DD | Verdict | Experiment |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for rep in report["bots"]:
        lines.append(
            f"| {bot_label(rep)} | {(rep['started_at_utc'] or 'not started')[:16]} | {rep['days']} | "
            f"{running_share(rep.get('coverage'))} | {rep['closed_trades']} | {rep['open_trades']} | "
            f"{rep['paper_return'] * 100:.2f}% | "
            f"{rep['paper_max_drawdown'] * 100:.2f}% | {rep['verdict']} | "
            f"{rep['experiment']['verdict'] if rep.get('experiment') else '-'} |"
        )
    lines.append("")
    for rep in report["bots"]:
        lines += render_bot(rep)
    return "\n".join(lines)


def load_bots(repo: Path, only: Optional[str]) -> Dict[str, Dict[str, str]]:
    registry = repo / "forward" / "BOTS.json"
    if registry.is_file():
        bots = json.loads(registry.read_text(encoding="utf-8"))
    else:
        bots = {"default": {"lock": "forward/FORWARD_LOCK.json", "runtime": "forward/runtime"}}
    if only:
        if only not in bots:
            raise SystemExit(f"unknown forward bot {only!r}; known: {', '.join(bots)}")
        bots = {only: bots[only]}
    return bots


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=str(REPO_ROOT))
    p.add_argument("--bot", help="strategy name from forward/BOTS.json (default: every bot)")
    p.add_argument("--gates", default="live/live_gates.json")
    p.add_argument("--now", help="ISO timestamp (tests); default: current UTC time")
    p.add_argument("--out", help="directory for report.json and report.md")
    args = p.parse_args(argv)
    repo = Path(args.repo)
    now = utc(args.now) if args.now else datetime.now(timezone.utc)
    reps = []
    for name, bot in load_bots(repo, args.bot).items():
        lock_path = repo / bot["lock"]
        runtime = repo / bot["runtime"]
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        rep = evaluate(
            repo,
            lock_path,
            repo / args.gates,
            runtime / lock["db_file"],
            runtime / "logs",
            runtime / "started_at",
            now,
        )
        rep["bot"] = name
        reps.append(rep)
    report = {
        "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": overall([r["verdict"] for r in reps]),
        "bots": reps,
    }
    md = render(report)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (out / "report.md").write_text(md, encoding="utf-8")
    print(md)
    return VERDICT_EXIT[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
