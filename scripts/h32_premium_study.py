#!/usr/bin/env python3
"""H32 stage 1: Coinbase Premium event study on the in-sample period only.

Pre-registered in research/proposals/2026-11-04-h32-coinbase-premium.md.
Standard library only (runs in the cloud sandbox or on an EC2 host, Python 3.9+).

Data (public, no keys), downloaded once and cached under user_data/data/h32/:
- Coinbase Exchange 1h candles: BTC-USD and USDT-USD
  (GET https://api.exchange.coinbase.com/products/<id>/candles).
- Binance spot 1h klines for the 24 research pairs from the official archive
  (https://data.binance.vision/data/spot/monthly/klines/<SYM>/1h/...).

Nothing after the in-sample end (splits.json) is downloaded or read, so this
script cannot look at the out-of-sample or holdout periods.

Exit code: 0 = a cell passed (go to stage 2), 1 = no cell passed (H32 rejected
in-sample), 2 = NOT VERIFIED (data problem).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import statistics
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "user_data" / "data" / "h32"
UA = {"User-Agent": "crypto-quant-lab-research/1.0"}

# ---- frozen parameters (proposal sections 2 and 3) -------------------------
DOWNLOAD_START = datetime(2019, 11, 1, tzinfo=timezone.utc)
MIN_HOURS_PER_DAY = 20
BASELINE_DAYS = 90
MIN_BASELINE_DAYS = 60  # baseline needs at least 60 of the prior 90 days
Z_EXTREME = 2.0
HORIZONS = (1, 3, 7)
DIRECTIONS = ("premium", "discount")
STRESS_FEE = 0.002  # per side
MIN_EVENTS = 20
BOOT_SAMPLES = 10000
BOOT_SEED = 42
BOOT_MEAN_BLOCK = 3.0  # events; stationary bootstrap (fixed before any data was read)
LOWER_Q = 0.01  # 99 % one-sided lower bound

HOUR = 3600
DAY = 86400


# ---- download ---------------------------------------------------------------
def _get(url: str, retries: int = 4) -> Optional[bytes]:
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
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


def coinbase_hourly(product: str, end: datetime) -> Dict[int, float]:
    """{hour start (unix s): close}. Cached as JSON."""
    path = CACHE / f"coinbase-{product}-1h-{end:%Y%m%d}.json"
    if path.exists():
        return {int(k): v for k, v in json.loads(path.read_text()).items()}
    out: Dict[int, float] = {}
    t = DOWNLOAD_START
    step = timedelta(hours=300)
    while t < end:
        t2 = min(t + step, end)
        url = (
            f"https://api.exchange.coinbase.com/products/{product}/candles?granularity=3600"
            f"&start={t:%Y-%m-%dT%H:%M:%SZ}&end={t2:%Y-%m-%dT%H:%M:%SZ}"
        )
        raw = _get(url)
        for row in json.loads(raw or b"[]"):
            ts, close = int(row[0]), float(row[4])
            if t.timestamp() <= ts < end.timestamp():
                out[ts] = close
        t = t2
        time.sleep(0.15)  # public rate limit is ~10 requests/s
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out


def binance_hourly(symbol: str, end: datetime) -> Tuple[Dict[int, float], Dict[int, float]]:
    """({hour: open}, {hour: close}) from monthly archive files before `end`."""
    opens: Dict[int, float] = {}
    closes: Dict[int, float] = {}
    y, m = DOWNLOAD_START.year, DOWNLOAD_START.month
    while datetime(y, m, 1, tzinfo=timezone.utc) < end:
        name = f"{symbol}-1h-{y}-{m:02d}"
        path = CACHE / "binance" / f"{name}.csv"
        if not path.exists():
            raw = _get(f"https://data.binance.vision/data/spot/monthly/klines/{symbol}/1h/{name}.zip")
            path.parent.mkdir(parents=True, exist_ok=True)
            if raw is None:
                path.write_text("")  # not listed yet that month
            else:
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    path.write_bytes(z.read(z.namelist()[0]))
        for row in csv.reader(io.StringIO(path.read_text())):
            if not row or not row[0].isdigit():
                continue
            ts = int(row[0])
            ts = ts // 1000 if ts < 10**14 else ts // 1_000_000  # ms (or us from 2025 on)
            if ts < end.timestamp():
                opens[ts] = float(row[1])
                closes[ts] = float(row[4])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return opens, closes


# ---- signal (proposal section 2) -------------------------------------------
def daily_premium(
    cb_btc: Dict[int, float], bn_btc: Dict[int, float], cb_usdt: Dict[int, float]
) -> Dict[int, float]:
    """{UTC day start: mean hourly premium}; days with < 20 valid hours dropped."""
    per_day: Dict[int, List[float]] = {}
    for ts, cb in cb_btc.items():
        bn = bn_btc.get(ts)
        if bn is None or bn <= 0:
            continue
        usdt = cb_usdt.get(ts, 1.0) if cb_usdt else 1.0
        per_day.setdefault(ts - ts % DAY, []).append(cb / (bn * usdt) - 1.0)
    return {d: sum(v) / len(v) for d, v in per_day.items() if len(v) >= MIN_HOURS_PER_DAY}


def zscores(prem: Dict[int, float]) -> Dict[int, float]:
    """z_d against the median / MAD of the previous 90 calendar days (d excluded)."""
    out: Dict[int, float] = {}
    for d in sorted(prem):
        window = [prem[d - k * DAY] for k in range(1, BASELINE_DAYS + 1) if d - k * DAY in prem]
        if len(window) < MIN_BASELINE_DAYS:
            continue
        med = statistics.median(window)
        mad = statistics.median(abs(x - med) for x in window)
        if mad > 0:
            out[d] = (prem[d] - med) / (1.4826 * mad)
    return out


# ---- event study (proposal section 3) --------------------------------------
def basket_return(opens: Dict[str, Dict[int, float]], t0: int, t1: int) -> Optional[float]:
    rets = [o[t1] / o[t0] - 1.0 for o in opens.values() if t0 in o and t1 in o and o[t0] > 0]
    return sum(rets) / len(rets) if rets else None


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


def study(z: Dict[int, float], opens: Dict[str, Dict[int, float]], is_start: int, is_end: int) -> List[dict]:
    cost = 1.0 - (1.0 - STRESS_FEE) ** 2  # round trip
    cells = []
    days = [d for d in range(is_start, is_end, DAY)]
    for h in HORIZONS:
        # unconditional mean h-day basket return over every IS entry day (00:00 UTC)
        uncond = [
            r
            for d in days
            if d + h * DAY <= is_end
            for r in [basket_return(opens, d, d + h * DAY)]
            if r is not None
        ]
        base = sum(uncond) / len(uncond) if uncond else 0.0
        for direction in DIRECTIONS:
            hit = (lambda v: v >= Z_EXTREME) if direction == "premium" else (lambda v: v <= -Z_EXTREME)
            excess, wins, last = [], 0, None
            for d in sorted(z):
                entry, exit_ = d + DAY, d + DAY + h * DAY
                if not hit(z[d]) or entry < is_start or exit_ > is_end:
                    continue
                if last is not None and entry < last + h * DAY:
                    continue  # overlapping signal inside the holding period
                r = basket_return(opens, entry, exit_)
                if r is None:
                    continue
                last = entry
                net = (1.0 + r) * (1.0 - cost) - 1.0
                excess.append(net - base)
                wins += net > 0
            cells.append(
                {
                    "direction": direction,
                    "horizon_days": h,
                    "events": len(excess),
                    "mean_excess": sum(excess) / len(excess) if excess else None,
                    "win_rate_net": wins / len(excess) if excess else None,
                    "ci99_lower": stationary_lower(excess),
                    "unconditional_mean": base,
                }
            )
    return cells


def select(cells: List[dict]) -> Optional[dict]:
    ok = [
        c
        for c in cells
        if c["events"] >= MIN_EVENTS
        and (c["mean_excess"] or 0) > 0
        and c["ci99_lower"] is not None
        and c["ci99_lower"] > 0
    ]
    return max(ok, key=lambda c: c["ci99_lower"]) if ok else None


# ---- main -------------------------------------------------------------------
def _pct(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{100 * x:+.2f}%"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="research/studies/h32-stage1")
    args = ap.parse_args()

    splits = json.loads((REPO / "research" / "splits.json").read_text())
    is_a, is_b = splits["splits"]["in_sample"].split("-")
    is_start = int(datetime.strptime(is_a, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp())
    is_end_dt = datetime.strptime(is_b, "%Y%m%d").replace(tzinfo=timezone.utc)
    is_end = int(is_end_dt.timestamp())
    pairs = splits["pairs"]

    try:
        cb_btc = coinbase_hourly("BTC-USD", is_end_dt)
        cb_usdt = coinbase_hourly("USDT-USD", is_end_dt)
        opens: Dict[str, Dict[int, float]] = {}
        bn_btc_close: Dict[int, float] = {}
        for p in pairs:
            sym = p.replace("/", "")
            o, c = binance_hourly(sym, is_end_dt)
            opens[p] = o
            if p == "BTC/USDT":
                bn_btc_close = c
    except Exception as e:  # network / format problem
        print(f"NOT VERIFIED: data download failed: {e}")
        return 2
    if len(cb_btc) < 20000 or len(bn_btc_close) < 20000:
        print(f"NOT VERIFIED: too little data (coinbase {len(cb_btc)} h, binance {len(bn_btc_close)} h)")
        return 2

    prem = daily_premium(cb_btc, bn_btc_close, cb_usdt)
    z = zscores(prem)
    cells = study(z, opens, is_start, is_end)
    btc_cells = study(z, {"BTC/USDT": opens["BTC/USDT"]}, is_start, is_end)
    chosen = select(cells)
    verdict = "PASS" if chosen else "FAIL"

    usdt_first = min(cb_usdt) if cb_usdt else None
    result = {
        "hypothesis": "H32",
        "stage": 1,
        "verdict": verdict,
        "proposal": "research/proposals/2026-11-04-h32-coinbase-premium.md",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "in_sample": splits["splits"]["in_sample"],
        "data": {
            "coinbase_btc_hours": len(cb_btc),
            "coinbase_usdt_hours": len(cb_usdt),
            "coinbase_usdt_first": None
            if usdt_first is None
            else datetime.fromtimestamp(usdt_first, timezone.utc).strftime("%Y-%m-%d"),
            "binance_hours": {p: len(o) for p, o in opens.items()},
            "premium_days": len(prem),
            "z_days": len(z),
            "z_ge_2_days": sum(v >= Z_EXTREME for v in z.values()),
            "z_le_minus2_days": sum(v <= -Z_EXTREME for v in z.values()),
        },
        "params": {
            "z": Z_EXTREME,
            "baseline_days": BASELINE_DAYS,
            "stress_fee": STRESS_FEE,
            "min_events": MIN_EVENTS,
            "bootstrap": [BOOT_SAMPLES, BOOT_SEED, BOOT_MEAN_BLOCK],
            "lower_quantile": LOWER_Q,
        },
        "cells_basket": cells,
        "cells_btc_only": btc_cells,
        "selected": chosen,
    }
    out = REPO / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")

    lines = [
        f"# H32 第一段（IS 事件研究）：{verdict}",
        "",
        f"IS {splits['splits']['in_sample']}，24 幣等權籃子，0.2%/邊壓力成本，"
        "超額報酬 = 淨報酬 − 同天數無條件平均。",
        "",
        "| 方向 | 天數 | 事件數 | 平均超額 | 淨勝率 | 99% 下界 |",
        "|---|---|---|---|---|---|",
    ]
    for c in cells:
        wr = "n/a" if c["win_rate_net"] is None else f"{100 * c['win_rate_net']:.0f}%"
        lines.append(
            f"| {c['direction']} | {c['horizon_days']} | {c['events']} | {_pct(c['mean_excess'])} "
            f"| {wr} | {_pct(c['ci99_lower'])} |"
        )
    lines += [
        "",
        "BTC 單獨（只報告，不用來判定）：",
        "",
        "| 方向 | 天數 | 事件數 | 平均超額 | 99% 下界 |",
        "|---|---|---|---|---|",
    ]
    for c in btc_cells:
        lines.append(
            f"| {c['direction']} | {c['horizon_days']} | {c['events']} | {_pct(c['mean_excess'])} "
            f"| {_pct(c['ci99_lower'])} |"
        )
    lines += [
        "",
        f"選出：{chosen['direction']} {chosen['horizon_days']} 天"
        if chosen
        else "選出：無 → H32 在 IS 否定，停止，不碰 OOS。",
        "",
    ]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0 if chosen else 1


if __name__ == "__main__":
    sys.exit(main())
