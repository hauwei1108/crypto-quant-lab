"""H32 stage 1 event study: pure functions on synthetic data (no network)."""

import importlib.util
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("h32", ROOT / "scripts" / "h32_premium_study.py")
h32 = importlib.util.module_from_spec(spec)
sys.modules["h32"] = h32
spec.loader.exec_module(h32)

DAY = h32.DAY
T0 = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp())


def test_daily_premium_needs_20_hours_and_uses_usdt_rate():
    cb = {T0 + h * 3600: 101.0 for h in range(24)}
    bn = {T0 + h * 3600: 100.0 for h in range(24)}
    usdt = {T0 + h * 3600: 1.01 for h in range(24)}
    p = h32.daily_premium(cb, bn, usdt)
    assert abs(p[T0]) < 1e-12  # 101 / (100 * 1.01) - 1 == 0
    short = {k: v for k, v in list(cb.items())[:19]}
    assert h32.daily_premium(short, bn, {}) == {}


def test_zscore_uses_only_prior_days():
    rng = random.Random(1)
    prem = {T0 + d * DAY: rng.gauss(0, 0.001) for d in range(200)}
    z = h32.zscores(prem)
    d = T0 + 150 * DAY
    before = z[d]
    prem[d + DAY] = 5.0  # changing the future must not change today's z
    assert h32.zscores(prem)[d] == before
    assert min(z) >= T0 + h32.MIN_BASELINE_DAYS * DAY


def _opens(days, drift_days=()):
    o = {}
    price = 100.0
    for d in range(days):
        for h in range(24):
            o[T0 + d * DAY + h * 3600] = price
        price *= 1.05 if d in drift_days else 1.0
    return {"A/USDT": o}


def test_study_finds_planted_effect_and_select():
    days = 400
    signal_days = list(range(100, 380, 9))
    z = {T0 + d * DAY: 0.0 for d in range(days)}
    for d in signal_days:
        z[T0 + d * DAY] = -3.0  # discount extreme on day d -> price jumps on day d+1
    opens = _opens(days, drift_days={d + 1 for d in signal_days})
    cells = h32.study(z, opens, T0, T0 + days * DAY)
    disc1 = next(c for c in cells if c["direction"] == "discount" and c["horizon_days"] == 1)
    assert disc1["events"] == len(signal_days)
    assert disc1["mean_excess"] > 0.03 and disc1["ci99_lower"] > 0
    prem = [c for c in cells if c["direction"] == "premium"]
    assert all(c["events"] == 0 for c in prem)
    chosen = h32.select(cells)
    assert chosen["direction"] == "discount"


def test_no_effect_selects_nothing():
    z = {T0 + d * DAY: (3.0 if d % 10 == 0 else 0.0) for d in range(400)}
    cells = h32.study(z, _opens(400), T0, T0 + 400 * DAY)
    assert h32.select(cells) is None  # flat prices minus costs -> negative excess


def test_downloads_never_reach_past_in_sample_end(monkeypatch, tmp_path):
    monkeypatch.setattr(h32, "CACHE", tmp_path)
    urls = []
    monkeypatch.setattr(
        h32,
        "_get",
        lambda url, retries=4: urls.append(url) or b"[]" if "coinbase" in url else urls.append(url),
    )
    monkeypatch.setattr(h32.time, "sleep", lambda s: None)
    end = datetime(2023, 7, 1, tzinfo=timezone.utc)
    h32.coinbase_hourly("BTC-USD", end)
    h32.binance_hourly("BTCUSDT", end)
    assert urls
    assert not any("start=2023-07" in u or "-1h-2023-07" in u or "2024" in u for u in urls)
    assert any("-1h-2023-06" in u for u in urls)
