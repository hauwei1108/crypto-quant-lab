#!/usr/bin/env python3
"""H37 stage 1: token-unlock event study on the in-sample period only.

Pre-registered in research/proposals/2026-11-11-h37-token-unlock.md.
Standard library only (runs in the cloud sandbox or on an EC2 host, Python 3.9+).

Data (public, no keys), cached under user_data/data/h37/:
- Unlock events: DefiLlama dataset https://defillama-datasets.llama.fi/emissionsIndex.
  The filtered event list is written to <out>/events.csv and reused from there on
  later runs (the upstream file changes), unless --refresh-events is given.
- Binance USDT-M perpetual 1d klines and funding rates from the official archive
  (https://data.binance.vision/data/futures/um/monthly/...), delisted contracts included.

No price or funding file after the in-sample end (splits.json) is downloaded or
read, so this script cannot look at the out-of-sample or holdout periods.

Exit code: 0 = a cell passed (stage 2 may be registered), 1 = no cell passed (H37
rejected in-sample), 2 = NOT VERIFIED (data problem, or every cell under 30 events).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "user_data" / "data" / "h37"
UA = {"User-Agent": "crypto-quant-lab-research/1.0"}
INDEX_URL = "https://defillama-datasets.llama.fi/emissionsIndex"
ARCHIVE = "https://data.binance.vision/data/futures/um/monthly"

# ---- frozen parameters (proposal sections 2 and 3) -------------------------
CATEGORIES = ("insiders", "privateSale")
MIN_SIZE = 0.01  # unlocked tokens / maxSupply
BIG_SIZE = 0.05  # report-only subset
HEDGE = "BTCUSDT"
# cell name -> (entry offset, exit offset) in days relative to unlock day D
CELLS = {"pre30": (-30, 0), "pre14": (-14, 0), "pre7": (-7, 0), "post7": (1, 8)}
STRESS_FEE = 0.0015  # per side, futures (splits.json)
COST_HEDGED = 4 * STRESS_FEE  # two legs, in and out
COST_NAKED = 2 * STRESS_FEE
MIN_EVENTS = 30
BOOT_SAMPLES = 10000
BOOT_SEED = 42
BOOT_MEAN_BLOCK = 3.0  # events; stationary bootstrap
LOWER_Q = 0.01  # 99 % one-sided lower bound

DAY = 86400
ARCHIVE_START = (2020, 1)  # first month of USDT-M files in the archive


# ---- download ---------------------------------------------------------------
def _get(url: str, retries: int = 4) -> Optional[bytes]:
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if k == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if k == retries - 1:
                raise
        time.sleep(2 ** (k + 1))
    return None


def _months(end: datetime):
    y, m = ARCHIVE_START
    while datetime(y, m, 1, tzinfo=timezone.utc) < end:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def _archive_rows(kind: str, symbol: str, name: str) -> List[List[str]]:
    """Rows of one monthly archive CSV (cached; empty file = not listed that month)."""
    path = CACHE / kind / f"{name}.csv"
    if not path.exists():
        sub = f"klines/{symbol}/1d" if kind == "klines" else f"fundingRate/{symbol}"
        raw = _get(f"{ARCHIVE}/{sub}/{name}.zip")
        path.parent.mkdir(parents=True, exist_ok=True)
        if raw is None:
            path.write_text("")
        else:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                path.write_bytes(z.read(z.namelist()[0]))
    return [r for r in csv.reader(io.StringIO(path.read_text())) if r and r[0].isdigit()]


def _sec(ts: int) -> int:
    return ts // 1000 if ts < 10**14 else ts // 1_000_000


def daily_opens(symbol: str, end: datetime) -> Dict[int, float]:
    """{UTC day start: open of the 1d candle}, strictly before `end`."""
    out: Dict[int, float] = {}
    for y, m in _months(end):
        for row in _archive_rows("klines", symbol, f"{symbol}-1d-{y}-{m:02d}"):
            ts = _sec(int(row[0]))
            if ts < end.timestamp():
                out[ts - ts % DAY] = float(row[1])
    return out


def funding(symbol: str, end: datetime) -> List[Tuple[int, float]]:
    """Sorted [(settlement time, rate)], strictly before `end`."""
    out: List[Tuple[int, float]] = []
    for y, m in _months(end):
        for row in _archive_rows("funding", symbol, f"{symbol}-fundingRate-{y}-{m:02d}"):
            ts = _sec(int(row[0]))
            if ts < end.timestamp():
                out.append((ts, float(row[2])))
    out.sort()
    return out


# ---- events (proposal section 2) -------------------------------------------
def extract_events(index: dict) -> List[dict]:
    """Insider / private-sale cliffs merged per token and UTC day, size >= 1 % of max supply."""
    merged: Dict[Tuple[str, int], dict] = {}
    for p in index.get("data", []):
        price = p.get("tokenPrice") or []
        sym = (price[0].get("symbol") if price else None) or ""
        max_supply = p.get("maxSupply")
        if not sym or not max_supply:
            continue
        for e in p.get("events") or []:
            if e.get("unlockType") != "cliff" or e.get("category") not in CATEGORIES:
                continue
            day = int(e["timestamp"]) // DAY * DAY
            row = merged.setdefault(
                (sym.upper(), day),
                {"symbol": sym.upper(), "day": day, "name": p.get("name", ""), "tokens": 0.0, "cats": set()},
            )
            row["tokens"] += sum(float(x) for x in e.get("noOfTokens") or [])
            row["cats"].add(e["category"])
            row["max_supply"] = float(max_supply)
    out = []
    for row in merged.values():
        size = row["tokens"] / row["max_supply"]
        if size >= MIN_SIZE:
            out.append(
                {
                    "symbol": row["symbol"],
                    "day": row["day"],
                    "name": row["name"],
                    "size": size,
                    "insiders": "insiders" in row["cats"],
                    "private_sale": "privateSale" in row["cats"],
                }
            )
    out.sort(key=lambda r: (r["day"], r["symbol"]))
    return out


def write_events(path: Path, events: List[dict]) -> None:
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "symbol", "name", "size_of_max_supply", "insiders", "private_sale"])
        for e in events:
            d = datetime.fromtimestamp(e["day"], timezone.utc).strftime("%Y-%m-%d")
            w.writerow(
                [d, e["symbol"], e["name"], f"{e['size']:.6f}", int(e["insiders"]), int(e["private_sale"])]
            )


def read_events(path: Path) -> List[dict]:
    out = []
    with path.open() as f:
        for r in csv.DictReader(f):
            day = int(datetime.strptime(r["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
            out.append(
                {
                    "symbol": r["symbol"],
                    "day": day,
                    "name": r["name"],
                    "size": float(r["size_of_max_supply"]),
                    "insiders": r["insiders"] == "1",
                    "private_sale": r["private_sale"] == "1",
                }
            )
    return out


# ---- event study (proposal section 3) --------------------------------------
def _fund_sum(rates: List[Tuple[int, float]], t0: int, t1: int) -> float:
    return sum(r for ts, r in rates if t0 <= ts < t1)


def trade(
    tok: Dict[int, float],
    btc: Dict[int, float],
    f_tok: List[Tuple[int, float]],
    f_btc: List[Tuple[int, float]],
    t0: int,
    t1: int,
) -> Optional[Tuple[float, float]]:
    """(hedged net, naked net) of short token / long BTC from t0 to t1, or None if a candle is missing."""
    if t0 not in tok or t1 not in tok or t0 not in btc or t1 not in btc or tok[t0] <= 0 or btc[t0] <= 0:
        return None
    r_tok = tok[t1] / tok[t0] - 1.0
    r_btc = btc[t1] / btc[t0] - 1.0
    ft, fb = _fund_sum(f_tok, t0, t1), _fund_sum(f_btc, t0, t1)
    return (-r_tok + r_btc - COST_HEDGED + ft - fb, -r_tok - COST_NAKED + ft)


def stationary_lower(values: List[float], q: float = LOWER_Q) -> Optional[float]:
    if len(values) < 2:
        return None
    rng = random.Random(BOOT_SEED)
    n, p_new = len(values), 1.0 / BOOT_MEAN_BLOCK
    means = []
    for _ in range(BOOT_SAMPLES):
        i, total = rng.randrange(n), 0.0
        for _ in range(n):
            total += values[i]
            i = rng.randrange(n) if rng.random() < p_new else (i + 1) % n
        means.append(total / n)
    means.sort()
    return means[int(q * BOOT_SAMPLES)]


def _mean(xs: List[float]) -> Optional[float]:
    return sum(xs) / len(xs) if xs else None


def study_cell(
    cell: str,
    events: List[dict],
    opens: Dict[str, Dict[int, float]],
    fund: Dict[str, List[Tuple[int, float]]],
    is_start: int,
    is_end: int,
    keep=lambda e: True,
) -> dict:
    a, b = CELLS[cell]
    hold = (b - a) * DAY
    btc, f_btc = opens[HEDGE], fund[HEDGE]
    last_exit: Dict[str, int] = {}
    rows = []
    dropped = {"outside_is": 0, "no_candle": 0, "overlap": 0}
    for e in events:  # sorted by day
        if not keep(e):
            continue
        sym = e["symbol"] + "USDT"
        t0, t1 = e["day"] + a * DAY, e["day"] + b * DAY
        if t0 < is_start or t1 > is_end:
            dropped["outside_is"] += 1
            continue
        if t0 < last_exit.get(sym, 0):
            dropped["overlap"] += 1
            continue
        res = trade(opens.get(sym, {}), btc, fund.get(sym, []), f_btc, t0, t1) if sym in opens else None
        if res is None:
            dropped["no_candle"] += 1
            continue
        last_exit[sym] = t1
        rows.append((t0, sym, res[0], res[1]))
    rows.sort()
    net = [r[2] for r in rows]
    naked = [r[3] for r in rows]
    # unconditional mean: same tokens, every IS entry day, same holding length
    base_vals = []
    for sym in sorted({r[1] for r in rows}):
        for t0 in range(is_start, is_end - hold + 1, DAY):
            res = trade(opens[sym], btc, fund.get(sym, []), f_btc, t0, t0 + hold)
            if res is not None:
                base_vals.append(res[0])
    base = _mean(base_vals)
    mean_net = _mean(net)
    return {
        "cell": cell,
        "events": len(net),
        "tokens": len({r[1] for r in rows}),
        "mean_net": mean_net,
        "unconditional_mean": base,
        "mean_excess": None if mean_net is None or base is None else mean_net - base,
        "win_rate_net": sum(x > 0 for x in net) / len(net) if net else None,
        "ci99_lower": stationary_lower(net),
        "mean_net_unhedged": _mean(naked),
        "dropped": dropped,
    }


def passes(c: dict) -> bool:
    return (
        c["events"] >= MIN_EVENTS
        and c["ci99_lower"] is not None
        and c["ci99_lower"] > 0
        and c["mean_excess"] is not None
        and c["mean_excess"] > 0
    )


def verdict_of(cells: List[dict]) -> Tuple[str, Optional[dict]]:
    ok = [c for c in cells if passes(c)]
    if ok:
        return "PASS", max(ok, key=lambda c: c["ci99_lower"])
    if all(c["events"] < MIN_EVENTS for c in cells):
        return "NOT VERIFIED", None
    return "FAIL", None


# ---- main -------------------------------------------------------------------
def _pct(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{100 * x:+.2f}%"


def _table(cells: List[dict]) -> List[str]:
    lines = [
        "| 格 | 事件數 | 代幣數 | 平均淨報酬 | 無條件平均 | 平均超額 | 淨勝率 | 99% 下界 | 不對沖平均 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cells:
        wr = "n/a" if c["win_rate_net"] is None else f"{100 * c['win_rate_net']:.0f}%"
        lines.append(
            f"| {c['cell']} | {c['events']} | {c['tokens']} | {_pct(c['mean_net'])} "
            f"| {_pct(c['unconditional_mean'])} | {_pct(c['mean_excess'])} | {wr} "
            f"| {_pct(c['ci99_lower'])} | {_pct(c['mean_net_unhedged'])} |"
        )
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="research/studies/h37-stage1")
    ap.add_argument("--index", help="local copy of emissionsIndex (otherwise downloaded)")
    ap.add_argument("--refresh-events", action="store_true")
    args = ap.parse_args()

    splits = json.loads((REPO / "research" / "splits.json").read_text())
    is_a, is_b = splits["splits"]["in_sample"].split("-")
    is_start = int(datetime.strptime(is_a, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp())
    is_end_dt = datetime.strptime(is_b, "%Y%m%d").replace(tzinfo=timezone.utc)
    is_end = int(is_end_dt.timestamp())

    out = REPO / args.out
    out.mkdir(parents=True, exist_ok=True)
    ev_path = out / "events.csv"
    try:
        if ev_path.exists() and not args.refresh_events:
            events = read_events(ev_path)
        else:
            raw = Path(args.index).read_bytes() if args.index else _get(INDEX_URL)
            # keep only events whose day is inside the in-sample period
            events = [e for e in extract_events(json.loads(raw or b"{}")) if is_start <= e["day"] < is_end]
            write_events(ev_path, events)
        symbols = sorted({e["symbol"] + "USDT" for e in events})
        opens: Dict[str, Dict[int, float]] = {HEDGE: daily_opens(HEDGE, is_end_dt)}
        fund: Dict[str, List[Tuple[int, float]]] = {HEDGE: funding(HEDGE, is_end_dt)}
        for sym in symbols:
            o = daily_opens(sym, is_end_dt)
            if o:
                opens[sym] = o
                fund[sym] = funding(sym, is_end_dt)
    except Exception as e:  # network / format problem
        print(f"NOT VERIFIED: data download failed: {e}")
        return 2
    if len(opens[HEDGE]) < 1000 or not events:
        print(f"NOT VERIFIED: too little data (BTC days {len(opens[HEDGE])}, events {len(events)})")
        return 2

    def run(keep=lambda e: True) -> List[dict]:
        return [study_cell(c, events, opens, fund, is_start, is_end, keep) for c in CELLS]

    cells = run()
    verdict, chosen = verdict_of(cells)
    extra = {
        "size_ge_5pct": run(lambda e: e["size"] >= BIG_SIZE),
        "insiders": run(lambda e: e["insiders"]),
        "private_sale": run(lambda e: e["private_sale"]),
    }
    no_perp = sorted({e["symbol"] for e in events if e["symbol"] + "USDT" not in opens})
    result = {
        "hypothesis": "H37",
        "stage": 1,
        "verdict": verdict,
        "proposal": "research/proposals/2026-11-11-h37-token-unlock.md",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "in_sample": splits["splits"]["in_sample"],
        "data": {
            "events_in_sample": len(events),
            "event_tokens": len({e["symbol"] for e in events}),
            "tokens_with_perp_in_sample": len(opens) - 1,
            "tokens_without_perp_in_sample": no_perp,
            "events_on_tokens_without_perp": sum(e["symbol"] in set(no_perp) for e in events),
            "btc_days": len(opens[HEDGE]),
        },
        "params": {
            "categories": CATEGORIES,
            "min_size": MIN_SIZE,
            "cells": CELLS,
            "cost_hedged": COST_HEDGED,
            "min_events": MIN_EVENTS,
            "bootstrap": [BOOT_SAMPLES, BOOT_SEED, BOOT_MEAN_BLOCK],
            "lower_quantile": LOWER_Q,
        },
        "cells": cells,
        "report_only": extra,
        "selected": chosen,
    }
    (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")

    lines = [
        f"# H37 第一段（IS 事件研究）：{verdict}",
        "",
        f"IS {splits['splits']['in_sample']}。團隊或投資人一次性解鎖（≥ 1% 最大供給量），"
        "做空代幣永續、做多等額 BTC 永續，0.15%/邊 × 4 邊，含資金費。",
        "",
        f"樣本內事件 {len(events)} 筆、{result['data']['event_tokens']} 個代號；"
        f"其中 {len(opens) - 1} 個代號在樣本內有 Binance 永續 K 線，"
        f"{result['data']['events_on_tokens_without_perp']} 筆事件的代號完全沒有。",
        "",
        "## 判定用（全部事件）",
        "",
        *_table(cells),
        "",
        "過關條件：事件數 ≥ 30、99% 下界 > 0、平均超額 > 0。",
        "",
        f"選出：{chosen['cell']}" if chosen else f"選出：無 → {verdict}。",
        "",
        "## 只報告、不用來判定",
        "",
    ]
    for title, key in (
        ("規模 ≥ 5%", "size_ge_5pct"),
        ("含團隊（insiders）", "insiders"),
        ("含投資人（privateSale）", "private_sale"),
    ):
        lines += [f"### {title}", "", *_table(extra[key]), ""]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return {"PASS": 0, "FAIL": 1, "NOT VERIFIED": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
