#!/usr/bin/env python3
"""H38: weekly long-only cross-sectional tilts on a broad, survivor-free universe.

Pre-registered in research/proposals/2026-12-10-h38-broad-universe.md.
Standard library only (Python 3.9+); no Freqtrade, no exchange keys.

    python scripts/h38_xs_study.py coverage   # stage 0: archive file names only
    python scripts/h38_xs_study.py study      # stage 1: in-sample study

Data: Binance spot USDT pairs from the official archive (data.binance.vision),
delisted pairs included. `coverage` lists file names and downloads no kline.
`study` downloads 1d klines for the months 2019-09 .. the last in-sample month
only, and drops every row at or after the in-sample end (splits.json), so this
script cannot look at the out-of-sample or holdout periods.

Exit code: 0 = PASS (coverage ok / a cell passed), 1 = FAIL (no cell passed,
H38 rejected in-sample), 2 = NOT VERIFIED (coverage stop or data problem).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "user_data" / "data" / "h38"
UA = {"User-Agent": "crypto-quant-lab-research/1.0"}
BV_LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BV_DATA = "https://data.binance.vision/"
PREFIX = "data/spot/monthly/klines/"
PROPOSAL = "research/proposals/2026-12-10-h38-broad-universe.md"

# ---- frozen parameters (proposal sections 1 to 3) ---------------------------
QUOTE = "USDT"
PEGGED = {
    "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "DAI", "SUSD", "UST", "USTC", "FDUSD",
    "PYUSD", "USD1", "USDE", "XUSD", "BFUSD", "RLUSD", "AEUR", "EURI", "EUR", "GBP", "AUD", "BKRW",
    "IDRT", "BIDR", "NGN", "RUB", "TRY", "UAH", "BRL", "ZAR", "PAXG",
}  # fmt: skip
WRAPPED = {"WBTC", "BETH", "WBETH"}
FIRST_MONTH = "2019-09"  # first month file downloaded (60-day look-back before 2020-01-01)
ENDED_BEFORE = "2026-06"  # a pair whose last month file is earlier counts as ended
MIN_SYMBOLS = 200  # C1
MIN_ENDED = 30  # C2
MIN_MONTHLY = 50  # C3
LISTED_DAYS = 60
VOL_DAYS = 30
TOP_N = 100
TOP_N_REPORT = 50  # report-only variant
MIN_UNIVERSE = 50
MAX_SKIPPED_SHARE = 0.10
QUANTILES = 5
FEE = 0.002  # per side, stress fee of splits.json
FEE_HARSH = 0.004
MIN_WEEKS = 100
HALF_SPLIT = date(2021, 10, 1)
BOOT_SAMPLES = 10000
BOOT_SEED = 42
BOOT_MEAN_BLOCK = 4.0  # weeks; stationary bootstrap
LOWER_Q = 0.01  # 99 % one-sided lower bound
# cell -> (sort key, which end is held)
CELLS = {
    "MOM28": ("mom28", "high"),
    "MOM7": ("mom7", "high"),
    "REV7": ("mom7", "low"),
    "LOWVOL30": ("vol30", "low"),
}

Row = Tuple[float, float, float]  # open, close, quote volume
Data = Dict[str, Dict[int, Row]]  # symbol -> {epoch day -> Row}


def epoch_day(d: date) -> int:
    return (d - date(1970, 1, 1)).days


def to_date(day: int) -> date:
    return date(1970, 1, 1) + timedelta(days=day)


# ---- network ----------------------------------------------------------------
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


def s3_list(prefix: str, delimiter: bool) -> List[str]:
    """Keys (or sub-prefixes with delimiter) under an archive prefix; file names only."""
    out: List[str] = []
    marker = ""
    while True:
        query = {"prefix": prefix, "marker": marker, **({"delimiter": "/"} if delimiter else {})}
        url = f"{BV_LIST}?{urllib.parse.urlencode(query)}"  # symbols are not all ASCII
        raw = _get(url)
        if raw is None:
            raise RuntimeError(f"listing not found: {prefix}")
        x = raw.decode()
        if delimiter:
            keys = re.findall(r"<Prefix>([^<]+)</Prefix>", x)[1:]
        else:
            keys = re.findall(r"<Key>([^<]+)</Key>", x)
        out += keys
        if "<IsTruncated>true" not in x:
            return out
        nxt = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        marker = nxt.group(1) if nxt else keys[-1]


# ---- universe rules (proposal section 1) ------------------------------------
def exclusion(base: str, all_bases: Iterable[str]) -> str:
    """Reason a base asset is excluded, or '' if it is kept."""
    if base in PEGGED:
        return "pegged"
    if base in WRAPPED:
        return "wrapped"
    if base.endswith(("DOWN", "BULL", "BEAR")):
        return "leveraged"
    if base.endswith("UP") and base[:-2] + "DOWN" in set(all_bases):
        return "leveraged"
    return ""


def month_range(first: str, last: str) -> List[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---- stage 0: coverage (file names only) ------------------------------------
def list_archive() -> Dict[str, List[str]]:
    """{USDT symbol: sorted months that have a 1d monthly file}. No kline is downloaded."""
    syms = sorted(
        s
        for s in (p.rstrip("/").split("/")[-1] for p in s3_list(PREFIX, True))
        if s.endswith(QUOTE) and len(s) > len(QUOTE)
    )

    def months(sym: str) -> List[str]:
        keys = s3_list(f"{PREFIX}{sym}/1d/", False)
        return sorted({m.group(1) for k in keys if (m := re.search(r"-1d-(\d{4}-\d{2})\.zip$", k))})

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(syms, pool.map(months, syms)))


def coverage(listing: Dict[str, List[str]], is_months: List[str]) -> dict:
    bases = [s[: -len(QUOTE)] for s in listing]
    rows = []
    for sym, months in sorted(listing.items()):
        base = sym[: -len(QUOTE)]
        reason = exclusion(base, bases) or ("" if months else "no 1d files")
        rows.append(
            {
                "symbol": sym,
                "first_month": months[0] if months else "",
                "last_month": months[-1] if months else "",
                "months": len(months),
                "excluded": reason,
            }
        )
    kept = [r for r in rows if not r["excluded"]]
    ended = [r for r in kept if r["last_month"] < ENDED_BEFORE]
    ended_in_scope = [r for r in ended if r["first_month"] <= is_months[-1]]
    new_per_year: Dict[str, int] = {}
    for r in kept:
        new_per_year[r["first_month"][:4]] = new_per_year.get(r["first_month"][:4], 0) + 1
    monthly = {}
    for m in is_months:
        y, mo = int(m[:4]), int(m[5:7])
        prev = []
        for _ in range(2):
            y, mo = (y - 1, 12) if mo == 1 else (y, mo - 1)
            prev.append(f"{y:04d}-{mo:02d}")
        need = {m, *prev}
        monthly[m] = sum(need <= set(listing[r["symbol"]]) for r in kept)
    checks = {
        "C1_symbols_ge_200": len(kept) >= MIN_SYMBOLS,
        "C2_ended_in_scope_ge_30": len(ended_in_scope) >= MIN_ENDED,
        "C3_every_is_month_ge_50": min(monthly.values()) >= MIN_MONTHLY,
    }
    return {
        "rows": rows,
        "summary": {
            "hypothesis": "H38",
            "stage": 0,
            "verdict": "PASS" if all(checks.values()) else "NOT VERIFIED",
            "proposal": PROPOSAL,
            "usdt_symbols_listed": len(rows),
            "excluded": {
                k: sum(r["excluded"] == k for r in rows)
                for k in ("pegged", "wrapped", "leveraged", "no 1d files")
            },
            "kept": len(kept),
            "new_per_year": dict(sorted(new_per_year.items())),
            "ended_before_2026_06": len(ended),
            "ended_and_started_by_is_end": len(ended_in_scope),
            "is_month_symbols_min": min(monthly.values()),
            "is_month_symbols_max": max(monthly.values()),
            "is_month_symbols": monthly,
            "checks": checks,
        },
    }


def cmd_coverage(out: Path, is_months: List[str]) -> int:
    try:
        listing = list_archive()
    except Exception as e:
        print(f"NOT VERIFIED: archive listing failed: {e}")
        return 2
    res = coverage(listing, is_months)
    s = res["summary"]
    s["generated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out.mkdir(parents=True, exist_ok=True)
    with (out / "symbols.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res["rows"][0]), lineterminator="\n")
        w.writeheader()
        w.writerows(res["rows"])
    (out / "summary.json").write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        f"# H38 第 0 段（涵蓋度盤點）：{s['verdict']}",
        "",
        "只列 Binance 官方封存站的檔名（每個 USDT 現貨交易對有哪些 1d 月檔），"
        "**沒有下載任何 K 線、沒有看任何價格**。",
        "",
        "| 項目 | 數量 |",
        "|---|---|",
        f"| 封存站列得到的 USDT 現貨交易對 | {s['usdt_symbols_listed']} |",
        f"| 排除：釘住法幣或實物 | {s['excluded']['pegged']} |",
        f"| 排除：包裝或質押憑證 | {s['excluded']['wrapped']} |",
        f"| 排除：槓桿代幣 | {s['excluded']['leveraged']} |",
        f"| 排除：沒有 1d 月檔 | {s['excluded']['no 1d files']} |",
        f"| **保留** | **{s['kept']}** |",
        f"| 保留之中，最後月檔早於 {ENDED_BEFORE}（已結束） | {s['ended_before_2026_06']} |",
        f"| 其中第一個月檔在 {is_months[-1]} 以前 | {s['ended_and_started_by_is_end']} |",
        "| IS 各月「當月與前 2 個月都有月檔」的交易對數 "
        f"| {s['is_month_symbols_min']} 到 {s['is_month_symbols_max']} |",
        "",
        "每年新增（依第一個月檔）：" + "、".join(f"{y} {n}" for y, n in s["new_per_year"].items()),
        "",
        "| 停止條件 | 結果 |",
        "|---|---|",
        f"| C1 保留 ≥ {MIN_SYMBOLS} | {'過' if s['checks']['C1_symbols_ge_200'] else '不過'} |",
        f"| C2 已結束且 IS 內已上市 ≥ {MIN_ENDED} "
        f"| {'過' if s['checks']['C2_ended_in_scope_ge_30'] else '不過'} |",
        f"| C3 IS 每月 ≥ {MIN_MONTHLY} | {'過' if s['checks']['C3_every_is_month_ge_50'] else '不過'} |",
        "",
        "數字以 `summary.json`、`symbols.csv` 為準（`scripts/h38_xs_study.py coverage` 產生）。",
        "",
    ]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if s["verdict"] == "PASS" else 2


# ---- stage 1: data -----------------------------------------------------------
def _sec(ts: int) -> int:
    return ts // 1000 if ts < 10**14 else ts // 1_000_000


def _month_rows(sym: str, month: str) -> List[List[str]]:
    """Rows of one monthly 1d file (cached; an empty cache file means the archive has none)."""
    path = CACHE / "klines" / sym / f"{sym}-1d-{month}.csv"
    if not path.exists():
        raw = _get(BV_DATA + urllib.parse.quote(f"{PREFIX}{sym}/1d/{sym}-1d-{month}.zip"))
        path.parent.mkdir(parents=True, exist_ok=True)
        if raw is None:
            path.write_text("")
        else:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                path.write_bytes(z.read(z.namelist()[0]))
    return [r for r in csv.reader(io.StringIO(path.read_text())) if r and r[0].isdigit()]


def download_months(first: str, last: str, is_last_month: str) -> List[str]:
    """Months to fetch for a pair: never before FIRST_MONTH, never after the last in-sample month."""
    return month_range(max(first, FIRST_MONTH), min(last, is_last_month))


def load_symbol(sym: str, months: List[str], end_ts: int) -> Dict[int, Row]:
    out: Dict[int, Row] = {}
    for m in months:
        for row in _month_rows(sym, m):
            ts = _sec(int(row[0]))
            if ts < end_ts:  # nothing at or after the in-sample end is kept
                out[ts // 86400] = (float(row[1]), float(row[4]), float(row[7]))
    return out


# ---- stage 1: study (proposal section 3) ------------------------------------
def rebalance_days(is_start: int, is_end: int) -> List[int]:
    """Mondays inside the in-sample period whose exit day (M+7) is not after its end."""
    d = is_start
    while (d + 3) % 7 != 0:  # epoch day 0 was a Thursday
        d += 1
    out = []
    while d + 7 <= is_end:
        out.append(d)
        d += 7
    return out


def eligible(data: Data, m: int) -> List[Tuple[str, float]]:
    """[(symbol, trailing quote volume)], most liquid first; uses days before m plus the open of m."""
    out = []
    for sym, d in data.items():
        row = d.get(m)
        if row is None or row[0] <= 0:
            continue
        vol, ok = 0.0, True
        for k in range(1, LISTED_DAYS + 1):
            r = d.get(m - k)
            if r is None or r[1] <= 0:
                ok = False
                break
            if k <= VOL_DAYS:
                vol += r[2]
        if ok:
            out.append((sym, vol))
    out.sort(key=lambda x: (-x[1], x[0]))
    return out


def signals(d: Dict[int, Row], m: int) -> Dict[str, float]:
    def c(k: int) -> float:
        return d[m - k][1]

    rets = [math.log(c(k) / c(k + 1)) for k in range(1, VOL_DAYS + 1)]
    return {"mom28": c(1) / c(29) - 1.0, "mom7": c(1) / c(8) - 1.0, "vol30": statistics.stdev(rets)}


def week_return(d: Dict[int, Row], m: int) -> Tuple[float, bool]:
    """(gross return from the open of m to the open of m+7, exit was forced by a missing candle)."""
    p0 = d[m][0]
    x = d.get(m + 7)
    if x is not None and x[0] > 0:
        return x[0] / p0 - 1.0, False
    for k in range(6, -1, -1):
        r = d.get(m + k)
        if r is not None:
            return r[1] / p0 - 1.0, True
    raise KeyError(m)


def pick(sig: Dict[str, Dict[str, float]], key: str, end: str, k: int) -> List[str]:
    order = sorted(sig, key=lambda s: ((-sig[s][key]) if end == "high" else sig[s][key], s))
    return order[:k]


def turnover(prev: Dict[str, float], target: Dict[str, float]) -> float:
    return sum(abs(target.get(s, 0.0) - prev.get(s, 0.0)) for s in set(prev) | set(target))


def run_weeks(data: Data, days: List[int], top_n: int) -> dict:
    """Weekly series for every cell, the universe benchmark and the quintile report."""
    weeks: List[dict] = []
    skipped = 0
    prev_w: Dict[str, Dict[str, float]] = {c: {} for c in CELLS}
    for m in days:
        uni = [s for s, _ in eligible(data, m)[:top_n]]
        if len(uni) < MIN_UNIVERSE:
            skipped += 1
            continue
        sig = {s: signals(data[s], m) for s in uni}
        ret, forced = {}, 0
        for s in uni:
            ret[s], f = week_return(data[s], m)
            forced += f
        k = len(uni) // QUANTILES
        bench = statistics.fmean(ret.values())
        row = {"day": m, "n": len(uni), "k": k, "bench": bench, "forced_exits": forced}
        for cell, (key, end) in CELLS.items():
            held = pick(sig, key, end, k)
            target = {s: 1.0 / k for s in held}
            to = turnover(prev_w[cell], target) if prev_w[cell] else 1.0
            gross = statistics.fmean(ret[s] for s in held)
            held_forced = sum(week_return(data[s], m)[1] for s in held)
            row[cell] = {"gross": gross, "turnover": to, "held_forced": held_forced}
            grown = {s: (1.0 + ret[s]) / k for s in held}
            total = sum(grown.values())
            prev_w[cell] = {s: v / total for s, v in grown.items()} if total > 0 else {}
        for key in ("mom28", "mom7", "vol30"):
            order = sorted(uni, key=lambda s: (sig[s][key], s))
            parts = [order[i * k : (i + 1) * k] for i in range(QUANTILES)]
            row[f"q_{key}"] = [statistics.fmean(ret[s] for s in part) for part in parts]
        weeks.append(row)
    return {"weeks": weeks, "skipped": skipped, "scheduled": len(days)}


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
    return statistics.fmean(xs) if xs else None


def cell_stats(weeks: List[dict], cell: str) -> dict:
    ex = [w[cell]["gross"] - FEE * w[cell]["turnover"] - w["bench"] for w in weeks]
    ex_harsh = [w[cell]["gross"] - FEE_HARSH * w[cell]["turnover"] - w["bench"] for w in weeks]
    split = epoch_day(HALF_SPLIT)
    years: Dict[str, List[float]] = {}
    for w, e in zip(weeks, ex):
        years.setdefault(str(to_date(w["day"]).year), []).append(e)
    return {
        "cell": cell,
        "weeks": len(weeks),
        "mean_held": _mean([float(w["k"]) for w in weeks]),
        "mean_turnover": _mean([w[cell]["turnover"] for w in weeks]),
        "mean_gross": _mean([w[cell]["gross"] for w in weeks]),
        "mean_net": _mean([w[cell]["gross"] - FEE * w[cell]["turnover"] for w in weeks]),
        "mean_excess": _mean(ex),
        "mean_excess_harsh": _mean(ex_harsh),
        "share_weeks_positive": sum(e > 0 for e in ex) / len(ex) if ex else None,
        "mean_excess_first_half": _mean([e for w, e in zip(weeks, ex) if w["day"] < split]),
        "mean_excess_second_half": _mean([e for w, e in zip(weeks, ex) if w["day"] >= split]),
        "mean_excess_by_year": {y: statistics.fmean(v) for y, v in sorted(years.items())},
        "ci99_lower": stationary_lower(ex),
        "held_forced_exits": sum(w[cell]["held_forced"] for w in weeks),
    }


def passes(c: dict) -> bool:
    keys = ("ci99_lower", "mean_excess_harsh", "mean_excess_first_half", "mean_excess_second_half")
    vals = [c[k] for k in keys]
    return c["weeks"] >= MIN_WEEKS and all(v is not None and v > 0 for v in vals)


def verdict_of(run: dict, cells: List[dict]) -> Tuple[str, Optional[dict]]:
    if run["scheduled"] == 0 or run["skipped"] / run["scheduled"] > MAX_SKIPPED_SHARE:
        return "NOT VERIFIED", None
    ok = [c for c in cells if passes(c)]
    if ok:
        return "PASS", max(ok, key=lambda c: c["ci99_lower"])
    return "FAIL", None


def quintile_report(weeks: List[dict]) -> dict:
    out = {}
    for key in ("mom28", "mom7", "vol30"):
        q = [statistics.fmean(w[f"q_{key}"][i] for w in weeks) for i in range(QUANTILES)] if weeks else []
        out[key] = {"lowest_to_highest": q, "highest_minus_lowest": q[-1] - q[0] if q else None}
    return out


# ---- output -----------------------------------------------------------------
def _pct(x: Optional[float], digits: int = 3) -> str:
    return "n/a" if x is None else f"{100 * x:+.{digits}f}%"


def _table(cells: List[dict]) -> List[str]:
    lines = [
        "| 格 | 週數 | 平均持有 | 週換手 | 週毛報酬 | 週淨報酬 | 週超額 0.2% | 週超額 0.4% "
        "| 超額為正的週 | 前半超額 | 後半超額 | 99% 下界 | 過關 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cells:
        share = "n/a" if c["share_weeks_positive"] is None else f"{100 * c['share_weeks_positive']:.0f}%"
        lines.append(
            f"| {c['cell']} | {c['weeks']} | {c['mean_held']:.1f} | {c['mean_turnover']:.2f} "
            f"| {_pct(c['mean_gross'])} | {_pct(c['mean_net'])} | {_pct(c['mean_excess'])} "
            f"| {_pct(c['mean_excess_harsh'])} | {share} | {_pct(c['mean_excess_first_half'])} "
            f"| {_pct(c['mean_excess_second_half'])} | {_pct(c['ci99_lower'])} "
            f"| {'是' if passes(c) else '否'} |"
        )
    return lines


def cmd_study(out: Path, symbols_csv: Path, splits: dict) -> int:
    is_a, is_b = splits["splits"]["in_sample"].split("-")
    is_start = datetime.strptime(is_a, "%Y%m%d").replace(tzinfo=timezone.utc)
    is_end = datetime.strptime(is_b, "%Y%m%d").replace(tzinfo=timezone.utc)
    is_last_month = (is_end - timedelta(days=1)).strftime("%Y-%m")
    if not symbols_csv.exists():
        print(f"NOT VERIFIED: {symbols_csv} missing; run `coverage` first")
        return 2
    with symbols_csv.open(encoding="utf-8") as f:
        kept = [r for r in csv.DictReader(f) if not r["excluded"]]
    jobs = {
        r["symbol"]: download_months(r["first_month"], r["last_month"], is_last_month)
        for r in kept
        if r["first_month"] <= is_last_month
    }
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            end_ts = int(is_end.timestamp())
            loaded = pool.map(lambda kv: (kv[0], load_symbol(kv[0], kv[1], end_ts)), jobs.items())
            data: Data = {s: d for s, d in loaded if d}
    except Exception as e:
        print(f"NOT VERIFIED: download failed: {e}")
        return 2
    last_day = max(max(d) for d in data.values())
    assert last_day < epoch_day(is_end.date()), "a row at or after the in-sample end was loaded"

    days = rebalance_days(epoch_day(is_start.date()), epoch_day(is_end.date()))
    run = run_weeks(data, days, TOP_N)
    cells = [cell_stats(run["weeks"], c) for c in CELLS]
    verdict, chosen = verdict_of(run, cells)
    run50 = run_weeks(data, days, TOP_N_REPORT)
    cells50 = [cell_stats(run50["weeks"], c) for c in CELLS]
    quint = quintile_report(run["weeks"])
    sizes = [w["n"] for w in run["weeks"]]
    result = {
        "hypothesis": "H38",
        "stage": 1,
        "verdict": verdict,
        "proposal": PROPOSAL,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "in_sample": splits["splits"]["in_sample"],
        "data": {
            "symbols_with_in_sample_files": len(data),
            "last_day_loaded": to_date(last_day).isoformat(),
            "weeks_scheduled": run["scheduled"],
            "weeks_skipped_small_universe": run["skipped"],
            "universe_size_min": min(sizes) if sizes else None,
            "universe_size_max": max(sizes) if sizes else None,
            "forced_exits_in_universe": sum(w["forced_exits"] for w in run["weeks"]),
            "benchmark_mean_weekly_gross": _mean([w["bench"] for w in run["weeks"]]),
        },
        "params": {
            "top_n": TOP_N, "listed_days": LISTED_DAYS, "vol_days": VOL_DAYS, "quantiles": QUANTILES,
            "fee": FEE, "fee_harsh": FEE_HARSH, "min_weeks": MIN_WEEKS, "half_split": HALF_SPLIT.isoformat(),
            "bootstrap": [BOOT_SAMPLES, BOOT_SEED, BOOT_MEAN_BLOCK], "lower_quantile": LOWER_Q,
        },  # fmt: skip
        "cells": cells,
        "selected": chosen,
        "report_only": {"quintiles": quint, "top50_cells": cells50, "top50_weeks_skipped": run50["skipped"]},
    }
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    (out / "result.json").write_text(text, encoding="utf-8")
    with (out / "weekly.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        cols = [f"{c}_{x}" for c in CELLS for x in ("gross", "turnover")]
        w.writerow(["monday", "universe", "held", "bench_gross", *cols])
        for wk in run["weeks"]:
            w.writerow(
                [to_date(wk["day"]).isoformat(), wk["n"], wk["k"], f"{wk['bench']:.6f}"]
                + [f"{wk[c][x]:.6f}" for c in CELLS for x in ("gross", "turnover")]
            )
    d = result["data"]
    lines = [
        f"# H38 第 1 段（IS 橫截面研究）：{verdict}",
        "",
        f"IS {splits['splits']['in_sample']}。Binance 現貨 USDT、每週一依前 30 天成交額取前 {TOP_N} 名"
        f"（上市滿 {LISTED_DAYS} 天、含之後下架的幣），只做多、等權重持有 1/5、週一開盤進出。"
        "超額 = 格子淨報酬（0.2%/邊 × 換手）− 幣池等權重毛報酬。",
        "",
        f"IS 內有月檔的交易對 {d['symbols_with_in_sample_files']} 個；排定 {d['weeks_scheduled']} 週、"
        f"因幣池不足 {MIN_UNIVERSE} 個跳過 {d['weeks_skipped_small_universe']} 週；"
        f"幣池 {d['universe_size_min']} 到 {d['universe_size_max']} 個；"
        f"幣池內因 M+7 沒有 K 線而提前出場 {d['forced_exits_in_universe']} 次；"
        f"幣池等權重平均週毛報酬 {_pct(d['benchmark_mean_weekly_gross'])}。"
        f"載入的最後一天 {d['last_day_loaded']}。",
        "",
        "## 判定用（前 100 名）",
        "",
        *_table(cells),
        "",
        f"過關條件：週數 ≥ {MIN_WEEKS}、0.2% 成本下 99% 下界 > 0、"
        "0.4% 成本下平均超額 > 0、前後兩半平均超額都 > 0。",
        "",
        f"選出：{chosen['cell']}" if chosen else f"選出：無 → {verdict}。",
        "",
        "各曆年平均週超額（0.2% 成本）：",
        "",
        "| 格 | " + " | ".join(cells[0]["mean_excess_by_year"]) + " |",
        "|---|" + "---|" * len(cells[0]["mean_excess_by_year"]),
        *[
            f"| {c['cell']} | " + " | ".join(_pct(v) for v in c["mean_excess_by_year"].values()) + " |"
            for c in cells
        ],
        "",
        "## 只報告、不用來判定",
        "",
        "五個分位的平均週毛報酬（由排序值最低到最高）：",
        "",
        "| 排序值 | Q1 最低 | Q2 | Q3 | Q4 | Q5 最高 | 最高減最低 |",
        "|---|---|---|---|---|---|---|",
        *[
            f"| {k} | "
            + " | ".join(_pct(x) for x in v["lowest_to_highest"])
            + f" | {_pct(v['highest_minus_lowest'])} |"
            for k, v in quint.items()
        ],
        "",
        f"### 只取成交額前 {TOP_N_REPORT} 名（跳過 {run50['skipped']} 週）",
        "",
        *_table(cells50),
        "",
    ]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return {"PASS": 0, "FAIL": 1, "NOT VERIFIED": 2}[verdict]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("coverage", "study"))
    ap.add_argument("--coverage-out", default="research/studies/h38-coverage")
    ap.add_argument("--out", default="research/studies/h38-stage1")
    args = ap.parse_args(argv)
    splits = json.loads((REPO / "research" / "splits.json").read_text(encoding="utf-8"))
    is_a, is_b = splits["splits"]["in_sample"].split("-")
    last = (datetime.strptime(is_b, "%Y%m%d") - timedelta(days=1)).strftime("%Y-%m")
    if args.command == "coverage":
        return cmd_coverage(REPO / args.coverage_out, month_range(f"{is_a[:4]}-{is_a[4:6]}", last))
    return cmd_study(REPO / args.out, REPO / args.coverage_out / "symbols.csv", splits)


if __name__ == "__main__":
    sys.exit(main())
