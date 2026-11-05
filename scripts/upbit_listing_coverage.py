"""H36 Coverage：Upbit KRW 上架事件中，有多少個可用來測「跨所上架跟進」。

只用標準函式庫與公開資料（不跑回測、不看任何價格報酬）：
- Upbit 公開 API：目前 KRW 市場清單、每個市場的第一根月／日／1 小時 K 線。
  已下架的 Upbit 市場 API 回 404，所以這裡**只包含目前還在交易的市場**（倖存者偏誤）。
- data.binance.vision：曾經有月 K 線封存的 Binance 現貨 USDT 交易對、第一天與最後月份。

用法：python3 scripts/upbit_listing_coverage.py OUT_DIR
輸出：OUT_DIR/events.csv（全部 KRW 市場與篩選結果）、OUT_DIR/summary.json
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

UPBIT = "https://api.upbit.com/v1"
BV_LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BV_DATA = "https://data.binance.vision/"
MIN_BINANCE_DAYS = 30
# 不是「新幣上架」事件：Upbit 開站時的 BTC、ETH 與穩定幣
EXCLUDE = {"BTC", "ETH", "USDC", "USDT", "USDE", "USDS", "USD1", "RLUSD"}
SPLITS = [("pre-IS", "2020-01-01"), ("IS", "2023-07-01"), ("OOS", "2025-07-01"), ("holdout", "2026-10-01")]


def get_json(url: str):
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(1 + i)
        except OSError:
            time.sleep(1 + i)
    raise RuntimeError(url)


def fetch(url: str) -> bytes:
    for i in range(6):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            time.sleep(2 + 2 * i)
    raise RuntimeError(url)


def upbit_first(market: str) -> dict:
    months = get_json(f"{UPBIT}/candles/months?market={market}&count=200")
    time.sleep(0.12)
    y, m = int(months[-1]["candle_date_time_utc"][:4]), int(months[-1]["candle_date_time_utc"][5:7])
    m += 2
    y, m = (y + 1, m - 12) if m > 12 else (y, m)
    days = get_json(f"{UPBIT}/candles/days?market={market}&count=200&to={y:04d}-{m:02d}-01T00:00:00Z")
    time.sleep(0.12)
    first_day = days[-1]["candle_date_time_utc"]
    to = f"{first_day[:10]}T23:59:59Z"
    hours = get_json(f"{UPBIT}/candles/minutes/60?market={market}&count=48&to={to}") or []
    time.sleep(0.12)
    hrs = [h["candle_date_time_utc"] for h in hours if h["candle_date_time_utc"] >= first_day]
    return {"first_day": first_day[:10], "first_hour": min(hrs) if hrs else first_day}


def s3_list(prefix: str, delimiter: bool) -> list[str]:
    out, marker = [], ""
    while True:
        url = f"{BV_LIST}?prefix={prefix}&marker={marker}" + ("&delimiter=/" if delimiter else "")
        x = fetch(url).decode()
        if delimiter:
            keys = re.findall(r"<Prefix>([^<]+)</Prefix>", x)[1:]
        else:
            keys = re.findall(r"<Key>([^<]+)</Key>", x)
        out += keys
        if "<IsTruncated>true" not in x:
            return out
        marker = re.search(r"<NextMarker>([^<]+)</NextMarker>", x).group(1) if delimiter else keys[-1]


def binance_span(symbol: str) -> tuple[str, str]:
    zips = sorted(k for k in s3_list(f"data/spot/monthly/klines/{symbol}/1d/", False) if k.endswith(".zip"))
    z = zipfile.ZipFile(io.BytesIO(fetch(BV_DATA + zips[0])))
    t = int(z.read(z.namelist()[0]).decode().splitlines()[0].split(",")[0])
    t = t // 1000 if t > 10**14 else t  # 2025 起封存改用微秒
    first = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    return first, zips[-1][-11:-4]


def _days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def split_of(day: str) -> str:
    for name, end in SPLITS:
        if day < end:
            return name
    return "after"


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    syms = {p.split("/")[-2] for p in s3_list("data/spot/monthly/klines/", True)}
    markets = [m for m in get_json(f"{UPBIT}/market/all") if m["market"].startswith("KRW-")]
    rows = []
    for m in markets:
        base = m["market"][4:]
        row = {"market": m["market"], "english_name": m["english_name"], **upbit_first(m["market"])}
        sym = base + "USDT"
        row["binance_symbol"] = sym if sym in syms else ""
        row["binance_first"], row["binance_last_month"] = binance_span(sym) if sym in syms else ("", "")
        if base in EXCLUDE:
            row["status"] = "excluded (not a new-coin listing)"
        elif not row["binance_symbol"]:
            row["status"] = "not on Binance USDT"
        elif _days(row["binance_first"], row["first_day"]) < MIN_BINANCE_DAYS:
            row["status"] = "Binance < 30 days before"
        elif row["binance_last_month"] < row["first_day"][:7]:
            row["status"] = "Binance delisted before"
        else:
            row["status"] = "event"
        row["split"] = split_of(row["first_day"])
        rows.append(row)
        print(row["market"], row["first_hour"], row["status"], file=sys.stderr)
    rows.sort(key=lambda r: r["first_hour"])
    with open(out_dir / "events.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ev = [r for r in rows if r["status"] == "event"]
    summary = {
        "as_of_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "upbit_krw_markets_listed_now": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "events_by_split": dict(Counter(r["split"] for r in ev)),
        "events_by_year": dict(sorted(Counter(r["first_day"][:4] for r in ev).items())),
        "all_krw_by_year": dict(sorted(Counter(r["first_day"][:4] for r in rows).items())),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
