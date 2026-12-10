#!/usr/bin/env python3
"""Mark-to-market re-scoring of the recorded runs and of the H30 combinations.

Pre-registered in research/proposals/2026-12-10-mtm-rescore.md. Information
only: no run record, verdict or gate is changed, and no new hypothesis is
tested (same trades, another yardstick).

The pipeline's daily equity curve books a trade's P&L on its close day. Here
open positions are also valued once a day (00:00 UTC) from 1h klines of the
official Binance archive (data.binance.vision), cached under user_data/data/mtm/.
Only months inside the in-sample and out-of-sample periods are downloaded.

    python scripts/mtm_rescore.py            # all runs with trades.csv + the combos

Standard library only. Exit code 0 = written, 2 = NOT VERIFIED (data problem).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import statistics
import sys
import time
import urllib.error
import urllib.request
import zipfile
from array import array
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research import block_bootstrap_mean_ci, daily_returns, daily_sharpe, read_trades_csv  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "user_data" / "data" / "mtm"
UA = {"User-Agent": "crypto-quant-lab-research/1.0"}
ARCHIVE = "https://data.binance.vision/"
KLINES = {"spot": "data/spot/monthly/klines", "futures": "data/futures/um/monthly/klines"}
PROPOSAL = "research/proposals/2026-12-10-mtm-rescore.md"
STAGES = ("is", "oos", "oos_stress")
HOUR, DAY = 3600, 86400
MAX_BACK_HOURS = 24
MIN_RATIO = 1e-9
SENSITIVITY_BLOCKS = (1, 5, 20)
SENSITIVITY_SAMPLES = 2000
COMBOS = {
    "H30": [
        "20261020-074142_TsMomentumV3",
        "20261020-074339_TurtleRegimeV2",
        "20261021-135032_IdioJumpFadeV1",
    ],
    "H30-spot": ["20261020-074142_TsMomentumV3", "20261020-074339_TurtleRegimeV2"],
}

Key = Tuple[str, str]  # (market, archive symbol)


# ---- prices -----------------------------------------------------------------
def pair_key(pair: str) -> Key:
    """'BTC/USDT' -> ('spot', 'BTCUSDT'); 'BTC/USDT:USDT' -> ('futures', 'BTCUSDT')."""
    market = "futures" if ":" in pair else "spot"
    base, quote = pair.split(":")[0].split("/")
    return market, base + quote


def _get(url: str, retries: int = 5) -> Optional[bytes]:
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if k == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == retries - 1:
                raise
        time.sleep(2 ** (k + 1))
    return None


def _sec(ts: int) -> int:
    return ts // 1000 if ts < 10**14 else ts // 1_000_000


def month_opens(key: Key, month: str) -> List[Tuple[int, float]]:
    """[(candle open time in s, open price)] of one 1h month file; cached as 'ts,open' lines."""
    market, sym = key
    path = CACHE / market / sym / f"{sym}-1h-{month}.csv"
    if not path.exists():
        raw = _get(f"{ARCHIVE}{KLINES[market]}/{sym}/1h/{sym}-1h-{month}.zip")
        rows: List[str] = []
        if raw is not None:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                text = z.read(z.namelist()[0]).decode()
            for r in csv.reader(io.StringIO(text)):
                if r and r[0].isdigit():
                    rows.append(f"{_sec(int(r[0]))},{r[1]}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(rows))
    out = []
    for line in path.read_text().splitlines():
        ts, px = line.split(",")
        out.append((int(ts), float(px)))
    return out


def month_range(first: date, last: date) -> List[str]:
    y, m = first.year, first.month
    out = []
    while (y, m) <= (last.year, last.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


class Prices:
    """Hourly opens per (market, symbol) between t0 (inclusive) and t1 (exclusive)."""

    def __init__(self, t0: int, t1: int):
        self.t0, self.n = t0, (t1 - t0) // HOUR
        self.series: Dict[Key, array] = {}

    def put(self, key: Key, rows: List[Tuple[int, float]]) -> None:
        arr = self.series.setdefault(key, array("d", [math.nan]) * self.n)
        for ts, px in rows:
            i, rem = divmod(ts - self.t0, HOUR)
            if rem == 0 and 0 <= i < self.n and px > 0:
                arr[i] = px

    def at(self, key: Key, ts: int, back_hours: int = 0) -> Optional[float]:
        """Open of the candle starting at ts, or of the latest one up to back_hours earlier."""
        arr = self.series.get(key)
        i, rem = divmod(ts - self.t0, HOUR)
        if arr is None or rem != 0:
            return None
        for j in range(i, i - back_hours - 1, -1):
            if 0 <= j < self.n and not math.isnan(arr[j]):
                return arr[j]
        return None


# ---- mark-to-market equity curve (proposal section 2) ------------------------
def _ts(s: Any) -> int:
    return int(datetime.fromisoformat(str(s)).astimezone(timezone.utc).timestamp())


def trade_marks(t: Dict[str, Any], prices: Prices) -> Optional[Dict[int, float]]:
    """{epoch day d: unrealized P&L at the end of day d} while the trade is open, or None (fallback)."""
    ratio, profit = float(t["profit_ratio"]), float(t["profit_abs"])
    if abs(ratio) < MIN_RATIO:
        return None
    notional = profit / ratio
    key = pair_key(t["pair"])
    t_open, t_close = _ts(t["open_date"]), _ts(t["close_date"])
    p0 = prices.at(key, t_open)
    if p0 is None or notional <= 0 or t_close <= t_open:
        return None
    side = -1.0 if str(t.get("is_short")) == "True" else 1.0
    funding = float(t.get("funding_fees") or 0.0)
    out: Dict[int, float] = {}
    for d in range(t_open // DAY, t_close // DAY):
        mark_ts = (d + 1) * DAY
        p = prices.at(key, mark_ts, MAX_BACK_HOURS)
        if p is None:
            return None
        out[d] = side * notional * (p / p0 - 1.0) + funding * (mark_ts - t_open) / (t_close - t_open)
    return out


def mtm_daily(trades: List[Dict[str, Any]], start: Any, end: Any, balance: float, prices: Prices) -> dict:
    """Daily returns of the marked-to-market equity curve; same day range as research.daily_returns."""
    first = date.fromisoformat(str(start)[:10])
    end_s = str(end)
    last = date.fromisoformat(end_s[:10])
    if end_s[11:19] in ("", "00:00:00"):
        last -= timedelta(days=1)
    epoch = date(1970, 1, 1)
    realized: Dict[int, float] = {}
    unreal: Dict[int, float] = {}
    fallback = spanning = 0
    for t in trades:
        cd = _ts(t["close_date"]) // DAY
        realized[cd] = realized.get(cd, 0.0) + float(t["profit_abs"])
        marks = trade_marks(t, prices)
        if marks is None:
            fallback += 1
            # only these differ from a marked trade: one that never crosses 00:00 has no mark anyway
            spanning += cd > _ts(t["open_date"]) // DAY
            continue
        for d, u in marks.items():
            unreal[d] = unreal.get(d, 0.0) + u
    d0 = (first - epoch).days
    d1 = max([(last - epoch).days, *realized])
    equity_prev, cum = float(balance), 0.0
    returns, curve = [], []
    for d in range(d0, d1 + 1):
        cum += realized.get(d, 0.0)
        equity = float(balance) + cum + unreal.get(d, 0.0)
        if equity_prev <= 0:
            raise ValueError(f"equity curve hit {equity_prev} before {epoch + timedelta(days=d)}")
        returns.append(equity / equity_prev - 1.0)
        curve.append(equity)
        equity_prev = equity
    total = float(balance) + sum(float(t["profit_abs"]) for t in trades)
    return {
        "first_day": first,
        "returns": returns,
        "fallback_trades": fallback,
        "fallback_spanning_midnight": spanning,
        "final_equity_matches": bool(curve) and abs(curve[-1] - total) < 0.01,
    }


def max_drawdown(returns: List[float]) -> float:
    equity, peak, worst = 1.0, 1.0, 0.0
    for r in returns:
        equity *= 1.0 + r
        peak = max(peak, equity)
        worst = max(worst, 1.0 - equity / peak)
    return worst


def monthly(first: date, returns: List[float]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for i, r in enumerate(returns):
        k = (first + timedelta(days=i)).strftime("%Y-%m")
        out[k] = (1.0 + out.get(k, 0.0)) * (1.0 + r) - 1.0
    return out


def corr(a: List[float], b: List[float]) -> Optional[float]:
    try:
        return statistics.correlation(a, b)
    except statistics.StatisticsError:
        return None


def _ratio(num: Optional[float], den: Optional[float]) -> Optional[float]:
    return num / den if num is not None and den is not None and den > 0 else None


def series_stats(returns: List[float]) -> dict:
    return {
        "days": len(returns),
        "nonzero_days": sum(abs(r) > 1e-12 for r in returns),
        "sharpe_daily": daily_sharpe(returns),
        "max_drawdown": max_drawdown(returns),
        "mean_daily": statistics.fmean(returns) if returns else None,
    }


def ci_block(returns: List[float], gates: dict) -> dict:
    _ci = block_bootstrap_mean_ci
    ci = _ci(returns, gates["bootstrap_samples"], gates["bootstrap_seed"], gates["bootstrap_mean_block_days"])
    sens = {
        str(b): (_ci(returns, SENSITIVITY_SAMPLES, gates["bootstrap_seed"], b) or [None])[0]
        for b in SENSITIVITY_BLOCKS
    }
    return {"ci95": ci, "lower": ci[0] if ci else None, "lower_by_block": sens}


def reading(gates: dict, oos_m: dict, stress_profit: Any, dd: float, ci_lower: Any, ratio: Any) -> dict:
    """The seven gates with the three curve-based ones taken from a daily series. Not a verdict."""
    checks = {
        "oos_min_trades": (oos_m.get("total_trades") or 0) >= gates["oos_min_trades"],
        "oos_profit_total": (oos_m.get("profit_total") or 0.0) > gates["oos_min_profit_total"],
        "oos_profit_factor": (oos_m.get("profit_factor") or 0.0) >= gates["oos_min_profit_factor"],
        "oos_stress_fee_profit_total": (stress_profit or 0.0) > gates["oos_stress_min_profit_total"],
        "oos_max_drawdown_account": dd <= gates["oos_max_drawdown_account"],
        "oos_bootstrap_daily_mean_ci_lower": (
            ci_lower is not None and ci_lower > gates["oos_bootstrap_mean_ci_lower"]
        ),
        "oos_to_is_daily_sharpe_ratio": ratio is not None and ratio >= gates["oos_to_is_sharpe_min_ratio"],
    }
    failed = [k for k, v in checks.items() if not v]
    return {"reading": "FAIL" if failed else "PASS", "failed": failed}


# ---- runs -------------------------------------------------------------------
def load_run(run_dir: Path) -> Optional[dict]:
    rec_path, trades_path = run_dir / "run.json", run_dir / "trades.csv"
    if not rec_path.exists() or not trades_path.exists():
        return None
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    recorded = rec.get("stages") or {}
    # hyperopt runs record the tuned in-sample backtest as "is_optimized" (as research.py rescore_run)
    is_name = "is_optimized" if "is_optimized" in recorded else "is"
    sources = {"is": is_name, "oos": "oos", "oos_stress": "oos_stress"}
    stages = {}
    for s, src in sources.items():
        m = dict(recorded.get(src) or {})
        if not m.get("backtest_start"):
            return None
        if m.get("starting_balance") is None:
            # runs before 2026-10-20 did not record it; it follows from the two recorded profit figures
            if not m.get("profit_total") or m.get("profit_total_abs") is None:
                return None
            m["starting_balance"] = round(m["profit_total_abs"] / m["profit_total"], 2)
        stages[s] = {"metrics": m, "trades": read_trades_csv(trades_path, src)}
    name = rec["strategy"]["name"]
    return {"run_id": rec["run_id"], "strategy": name, "verdict": rec["verdict"], "stages": stages}


def needed_months(runs: List[dict], last_month: str) -> Dict[Key, List[str]]:
    span: Dict[Key, List[date]] = {}
    for run in runs:
        for s in STAGES:
            for t in run["stages"][s]["trades"]:
                a = date.fromisoformat(str(t["open_date"])[:10])
                b = date.fromisoformat(str(t["close_date"])[:10])
                lo, hi = span.setdefault(pair_key(t["pair"]), [a, b])
                span[pair_key(t["pair"])] = [min(lo, a), max(hi, b)]
    return {k: [m for m in month_range(a, b) if m <= last_month] for k, (a, b) in span.items()}


def build_run(run: dict, prices: Prices) -> dict:
    """Both daily series and their plain statistics for every stage (no bootstrap yet)."""
    out: Dict[str, Any] = {
        "run_id": run["run_id"],
        "strategy": run["strategy"],
        "official_verdict": run["verdict"],
    }
    series = {}
    for s in STAGES:
        m, trades = run["stages"][s]["metrics"], run["stages"][s]["trades"]
        old = daily_returns(trades, m["backtest_start"], m["backtest_end"], m["starting_balance"])
        new = mtm_daily(trades, m["backtest_start"], m["backtest_end"], m["starting_balance"], prices)
        series[s] = {"old": old, "mtm": new["returns"], "first_day": new["first_day"]}
        out[s] = {
            "trades": len(trades),
            "fallback_trades": new["fallback_trades"],
            "fallback_spanning_midnight": new["fallback_spanning_midnight"],
            "final_equity_matches": new["final_equity_matches"],
            "recorded_max_drawdown": m.get("max_drawdown_account"),
            "old": series_stats(old),
            "mtm": series_stats(new["returns"]),
        }
    out["checked"] = all(out[s]["final_equity_matches"] for s in STAGES)
    out["_series"] = series
    return out


def finish_run(out: dict, run: dict, gates: dict, cis: Dict[str, dict]) -> dict:
    """Add the bootstrap results (cis: {"old": ci_block(...), "mtm": ci_block(...)}) and the readings."""
    for kind in ("old", "mtm"):
        ci = cis[kind]
        ratio = _ratio(out["oos"][kind]["sharpe_daily"], out["is"][kind]["sharpe_daily"])
        dd = out["oos"]["recorded_max_drawdown"] if kind == "old" else out["oos"]["mtm"]["max_drawdown"]
        out[f"oos_{kind}"] = {
            "ci": ci,
            "oos_to_is_sharpe": ratio,
            **reading(
                gates,
                run["stages"]["oos"]["metrics"],
                run["stages"]["oos_stress"]["metrics"].get("profit_total"),
                dd if dd is not None else 1.0,
                ci["lower"],
                ratio,
            ),
        }
    return out


def score_run(run: dict, prices: Prices, gates: dict) -> dict:
    out = build_run(run, prices)
    cis = {kind: ci_block(out["_series"]["oos"][kind], gates) for kind in ("old", "mtm")}
    return finish_run(out, run, gates, cis)


def score_combo(name: str, members: List[dict], gates: dict) -> dict:
    """Equal-weight daily-rebalanced combination of member series (as scripts/combo.py), old and MTM."""
    res: Dict[str, Any] = {"name": name, "members": [m["run_id"] for m in members]}
    for kind in ("old", "mtm"):
        stage_stats, combo_series = {}, {}
        for s in STAGES:
            dated = []
            for m in members:
                ser = m["_series"][s]
                dated.append({ser["first_day"] + timedelta(days=i): r for i, r in enumerate(ser[kind])})
            days = sorted(set().union(*dated))
            combo = [statistics.fmean(d.get(day, 0.0) for d in dated) for day in days]
            combo_series[s] = (days, dated, combo)
            total = 1.0
            for r in combo:
                total *= 1.0 + r
            stage_stats[s] = {**series_stats(combo), "profit_total": total - 1.0}
        contrib = []
        for m in members:
            oos = m["_run"]["stages"]["oos"]
            scale = float(oos["metrics"]["starting_balance"]) * len(members)
            contrib += [float(t["profit_abs"]) / scale for t in oos["trades"]]
        gains, losses = sum(c for c in contrib if c > 0), -sum(c for c in contrib if c < 0)
        oos_m = {
            "total_trades": len(contrib),
            "profit_total": stage_stats["oos"]["profit_total"],
            "profit_factor": gains / losses if losses > 0 else None,
        }
        days, dated, combo = combo_series["oos"]
        ci = ci_block(combo, gates)
        ratio = _ratio(stage_stats["oos"]["sharpe_daily"], stage_stats["is"]["sharpe_daily"])
        aligned = [[d.get(day, 0.0) for day in days] for d in dated]
        months = [monthly(days[0], a) for a in aligned]
        keys = sorted(months[0])
        pairs = [(i, j) for i in range(len(members)) for j in range(i + 1, len(members))]
        names = [m["strategy"] for m in members]
        res[kind] = {
            "stages": stage_stats,
            "ci": ci,
            "oos_to_is_sharpe": ratio,
            "oos_daily_correlation": {
                f"{names[i]}~{names[j]}": corr(aligned[i], aligned[j]) for i, j in pairs
            },
            "oos_monthly_correlation": {
                f"{names[i]}~{names[j]}": corr([months[i][k] for k in keys], [months[j][k] for k in keys])
                for i, j in pairs
            },
            **reading(
                gates,
                oos_m,
                stage_stats["oos_stress"]["profit_total"],
                stage_stats["oos"]["max_drawdown"],
                ci["lower"],
                ratio,
            ),
        }
    return res


# ---- output -----------------------------------------------------------------
def _f(x: Any, digits: int = 2) -> str:
    return "n/a" if x is None else f"{x:.{digits}f}"


def _bp(x: Any) -> str:
    return "n/a" if x is None else f"{x * 1e4:+.2f}"


def _pct(x: Any) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def render(rows: List[dict], combos: List[dict], skipped: List[str]) -> str:
    lines = [
        "# 逐日盯市重新打分",
        "",
        "由 `python scripts/mtm_rescore.py` 產生，不要手改。事先登記：`" + PROPOSAL + "`。",
        "",
        "**這是資訊，不是判定。** 各 run 的 verdict、`validation_gates.json` 都沒有變。"
        "「舊」= 損益記在平倉日（現行量尺）；"
        "「盯市」= 持倉每天 00:00 UTC 用 Binance 封存站 1h K 線開盤價估值。",
        "「盯市讀數」= 把日均 CI 下界、OOS/IS 日 Sharpe 比、最大回撤三關換成盯市值，"
        "其餘四關照 `run.json`。",
        "",
        "| Run | 正式判定 | OOS 日 Sharpe 舊 → 盯市 | IS 日 Sharpe 舊 → 盯市 | OOS/IS 舊 → 盯市 "
        "| 日均 CI 下界 bp 舊 → 盯市 | OOS 最大回撤 紀錄 → 盯市 | OOS 有損益天數 舊 → 盯市 "
        "| 沒盯到的跨午夜交易 / 全部交易 | 盯市讀數 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        o, i = r["oos"], r["is"]
        fb = sum(r[s]["fallback_spanning_midnight"] for s in ("is", "oos"))
        n = sum(r[s]["trades"] for s in ("is", "oos"))
        read = r["oos_mtm"]["reading"] if r["checked"] else "NOT VERIFIED"
        failed = "；".join(r["oos_mtm"]["failed"]) if r["checked"] and r["oos_mtm"]["failed"] else ""
        lines.append(
            f"| {r['run_id']} | {r['official_verdict']} "
            f"| {_f(o['old']['sharpe_daily'])} → {_f(o['mtm']['sharpe_daily'])} "
            f"| {_f(i['old']['sharpe_daily'])} → {_f(i['mtm']['sharpe_daily'])} "
            f"| {_f(r['oos_old']['oos_to_is_sharpe'])} → {_f(r['oos_mtm']['oos_to_is_sharpe'])} "
            f"| {_bp(r['oos_old']['ci']['lower'])} → {_bp(r['oos_mtm']['ci']['lower'])} "
            f"| {_pct(o['recorded_max_drawdown'])} → {_pct(o['mtm']['max_drawdown'])} "
            f"| {o['old']['nonzero_days']} → {o['mtm']['nonzero_days']} | {fb} / {n} "
            f"| {read}{'（' + failed + '）' if failed else ''} |"
        )
    lines += [
        "",
        "「沒盯到的跨午夜交易」= 持倉跨過至少一個 00:00 UTC、"
        "卻因為找不到進場價或某個午夜的價格而退回平倉日記帳的筆數（IS 加 OOS）。"
        "同一根 K 線內開倉又平倉的交易沒有午夜可盯，兩種記法相同，不計入。",
        "",
        "盯市日均 CI 下界對區塊長度的敏感度（bp/天，2,000 次）：",
        "",
    ]
    lines += ["| Run | 區塊 1 天 | 5 天 | 10 天（判讀用） | 20 天 |", "|---|---|---|---|---|"]
    for r in rows:
        b = r["oos_mtm"]["ci"]["lower_by_block"]
        ten = _bp(r["oos_mtm"]["ci"]["lower"])
        lines.append(f"| {r['run_id']} | {_bp(b['1'])} | {_bp(b['5'])} | {ten} | {_bp(b['20'])} |")
    for c in combos:
        lines += ["", f"## 組合 {c['name']}（等權重、每天再平衡）", ""]
        lines += ["成員：" + "、".join(f"`{m}`" for m in c["members"]), ""]
        lines += [
            "| 量尺 | OOS 報酬 | OOS 日 Sharpe | IS 日 Sharpe | OOS/IS | 日均 CI 下界 bp "
            "| OOS 最大回撤 | 讀數 |"
        ]
        lines += ["|---|---|---|---|---|---|---|---|"]
        for kind, label in (("old", "舊"), ("mtm", "盯市")):
            k = c[kind]
            failed = "（" + "；".join(k["failed"]) + "）" if k["failed"] else ""
            st = k["stages"]
            lines.append(
                f"| {label} | {_pct(st['oos']['profit_total'])} | {_f(st['oos']['sharpe_daily'])} "
                f"| {_f(st['is']['sharpe_daily'])} | {_f(k['oos_to_is_sharpe'])} | {_bp(k['ci']['lower'])} "
                f"| {_pct(st['oos']['max_drawdown'])} | {k['reading']}{failed} |"
            )
        b = c["mtm"]["ci"]["lower_by_block"]
        lines += [
            "",
            f"盯市 CI 下界（bp/天）：區塊 1 天 {_bp(b['1'])}、5 天 {_bp(b['5'])}、20 天 {_bp(b['20'])}。",
            "",
        ]
        lines += ["| 成員對 | 日相關 舊 → 盯市 | 月相關 舊 → 盯市 |", "|---|---|---|"]
        for pair in c["old"]["oos_daily_correlation"]:
            lines.append(
                f"| {pair} | {_f(c['old']['oos_daily_correlation'][pair], 3)} → "
                f"{_f(c['mtm']['oos_daily_correlation'][pair], 3)} "
                f"| {_f(c['old']['oos_monthly_correlation'][pair], 3)} → "
                f"{_f(c['mtm']['oos_monthly_correlation'][pair], 3)} |"
            )
    if skipped:
        lines += ["", "沒有處理的 run（缺 `trades.csv` 或階段資料）：" + "、".join(skipped)]
    return "\n".join(lines) + "\n"


def _strip(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", type=Path, default=REPO / "research" / "runs")
    ap.add_argument("--out", type=Path, default=REPO / "research")
    args = ap.parse_args(argv)
    gates = json.loads((REPO / "research" / "validation_gates.json").read_text(encoding="utf-8"))
    splits = json.loads((REPO / "research" / "splits.json").read_text(encoding="utf-8"))["splits"]
    t0 = datetime.strptime(splits["in_sample"].split("-")[0], "%Y%m%d").replace(tzinfo=timezone.utc)
    t1 = datetime.strptime(splits["out_of_sample"].split("-")[1], "%Y%m%d").replace(tzinfo=timezone.utc)
    last_month = (t1 - timedelta(days=1)).strftime("%Y-%m")  # no holdout month is downloaded

    runs, skipped = [], []
    for d in sorted(p for p in args.runs_dir.iterdir() if p.is_dir()):
        run = load_run(d)
        (runs.append(run) if run else skipped.append(d.name))
    prices = Prices(int(t0.timestamp()), int(t1.timestamp()))
    jobs = [(k, m) for k, months in needed_months(runs, last_month).items() for m in months]
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for (key, _), rows in zip(jobs, pool.map(lambda j: month_opens(*j), jobs)):
                prices.put(key, rows)
    except Exception as e:
        print(f"NOT VERIFIED: price download failed: {e}")
        return 2

    scored = {run["run_id"]: build_run(run, prices) for run in runs}
    # the bootstrap is the slow part (pure Python): one process per series, same seeds as in-line
    jobs = [(rid, kind) for rid in scored for kind in ("old", "mtm")]
    with ProcessPoolExecutor() as pool:
        series = [scored[rid]["_series"]["oos"][kind] for rid, kind in jobs]
        results = list(pool.map(ci_block, series, [gates] * len(jobs)))
    cis: Dict[str, Dict[str, dict]] = {}
    for (rid, kind), ci in zip(jobs, results):
        cis.setdefault(rid, {})[kind] = ci
    for run in runs:
        res = finish_run(scored[run["run_id"]], run, gates, cis[run["run_id"]])
        res["_run"] = run
        state = res["oos_mtm"]["reading"] if res["checked"] else "NOT VERIFIED"
        print(f"{run['run_id']}: {state}", file=sys.stderr)
    combos = [
        score_combo(name, [scored[m] for m in ids], gates)
        for name, ids in COMBOS.items()
        if all(m in scored for m in ids)
    ]

    out = args.out / "mtm"
    out.mkdir(parents=True, exist_ok=True)
    for rid, res in scored.items():
        text = json.dumps(_strip(res), indent=2, default=str) + "\n"
        (out / f"{rid}.json").write_text(text, encoding="utf-8")
    (out / "combos.json").write_text(json.dumps(combos, indent=2, default=str) + "\n", encoding="utf-8")
    text = render(list(scored.values()), combos, skipped)
    (args.out / "RESCORE_MTM.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
