"""H38 broad-universe study: pure functions on synthetic data (no network)."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("h38", ROOT / "scripts" / "h38_xs_study.py")
h38 = importlib.util.module_from_spec(spec)
sys.modules["h38"] = h38
spec.loader.exec_module(h38)

START = h38.epoch_day(date(2019, 9, 1))
IS_START = h38.epoch_day(date(2020, 1, 1))
IS_END = h38.epoch_day(date(2023, 7, 1))


def _series(first, days, price=lambda i: 100.0, vol=1000.0):
    """{day: (open, close, quote volume)}; the close of a day is the open of the next."""
    return {first + i: (price(i), price(i + 1), vol) for i in range(days)}


def _universe(n=60, days=400):
    """n pairs: pair i drifts up by i basis points a day; volume rises with i."""
    return {
        f"C{i:02d}USDT": _series(START, days, lambda t, i=i: 100.0 * (1 + 0.0001 * i) ** t, vol=1000.0 + i)
        for i in range(n)
    }


def test_exclusion_rules():
    bases = ["BTC", "BTCUP", "BTCDOWN", "JUP", "USDC", "WBETH", "ETHBULL", "SYRUP"]
    assert h38.exclusion("USDC", bases) == "pegged"
    assert h38.exclusion("WBETH", bases) == "wrapped"
    assert h38.exclusion("BTCDOWN", bases) == "leveraged"
    assert h38.exclusion("BTCUP", bases) == "leveraged"
    assert h38.exclusion("ETHBULL", bases) == "leveraged"
    # JUP and SYRUP end in UP but have no ...DOWN twin: ordinary coins
    assert h38.exclusion("JUP", bases) == ""
    assert h38.exclusion("SYRUP", bases) == ""
    assert h38.exclusion("BTC", bases) == ""


def test_download_never_reaches_past_in_sample():
    months = h38.download_months("2017-08", "2026-11", "2023-06")
    assert months[0] == "2019-09" and months[-1] == "2023-06"
    assert h38.download_months("2023-09", "2026-11", "2023-06") == []
    assert h38.download_months("2021-03", "2022-05", "2023-06")[-1] == "2022-05"


def test_load_symbol_drops_rows_at_or_after_the_end(monkeypatch):
    end_ts = IS_END * 86400
    rows = [
        [str((end_ts - 86400) * 1000), "1", "2", "0.5", "1.5", "10", "0", "99"],
        [str(end_ts * 1000), "9", "9", "9", "9", "9", "0", "9"],
        [str((end_ts + 86400) * 1_000_000), "9", "9", "9", "9", "9", "0", "9"],  # microsecond stamps
    ]
    monkeypatch.setattr(h38, "_month_rows", lambda sym, month: rows)
    assert h38.load_symbol("XUSDT", ["2023-06"], end_ts) == {IS_END - 1: (1.0, 1.5, 99.0)}


def test_rebalance_days_are_mondays_inside_in_sample():
    days = h38.rebalance_days(IS_START, IS_END)
    assert h38.to_date(days[0]) == date(2020, 1, 6)
    assert all(h38.to_date(d).weekday() == 0 for d in days)
    assert h38.to_date(days[-1]) == date(2023, 6, 19)  # exit 2023-06-26; the next exit would be 07-03
    assert len(days) == 181


def test_eligibility_needs_60_unbroken_days_and_ranks_by_volume():
    m = START + 100
    data = _universe(5)
    data["NEWUSDT"] = _series(m - 59, 80, vol=9e9)  # listed 59 days before m
    data["GAPUSDT"] = _series(START, 200, vol=9e9)
    del data["GAPUSDT"][m - 10]  # one missing day inside the look-back
    data["OLDUSDT"] = _series(START, 99, vol=9e9)  # no candle on m itself
    got = h38.eligible(data, m)
    assert [s for s, _ in got] == ["C04USDT", "C03USDT", "C02USDT", "C01USDT", "C00USDT"]
    assert got[0][1] == pytest.approx(30 * 1004.0)


def test_selection_ignores_everything_from_the_rebalance_open_on():
    data = _universe()
    m = START + 120
    before = h38.run_weeks(data, [m], 100)["weeks"][0]
    # rewrite closes from day m on (opens stay): held names must not change, returns do
    bumped = {
        s: {d: (o, c * (3.0 if d >= m else 1.0), v) for d, (o, c, v) in rows.items()}
        for s, rows in data.items()
    }
    sig_a = {s: h38.signals(data[s], m) for s in data}
    sig_b = {s: h38.signals(bumped[s], m) for s in bumped}
    assert sig_a == sig_b
    assert [s for s, _ in h38.eligible(data, m)] == [s for s, _ in h38.eligible(bumped, m)]
    assert before["n"] == 60 and before["k"] == 12


def test_picks_the_right_end_of_the_sort():
    data = _universe()
    m = START + 120
    sig = {s: h38.signals(data[s], m) for s in data}
    assert h38.pick(sig, "mom28", "high", 3) == ["C59USDT", "C58USDT", "C57USDT"]
    assert h38.pick(sig, "mom7", "low", 2) == ["C00USDT", "C01USDT"]


def test_week_return_uses_last_close_when_the_exit_candle_is_missing():
    m = START + 100
    d = _series(START, 104, lambda i: 100.0 + i)  # last candle is day m+3, close = 100 + 104
    assert h38.week_return(d, m) == ((100.0 + 104) / (100.0 + 100) - 1.0, True)
    full = _series(START, 120, lambda i: 100.0 + i)
    r, forced = h38.week_return(full, m)
    assert not forced and r == pytest.approx(207.0 / 200.0 - 1.0)


def test_turnover_and_cost():
    assert h38.turnover({"A": 0.5, "B": 0.5}, {"A": 0.5, "B": 0.5}) == 0.0
    assert h38.turnover({"A": 0.5, "B": 0.5}, {"A": 0.5, "C": 0.5}) == pytest.approx(1.0)
    cell = {"gross": 0.03, "turnover": 1.0, "held_forced": 0}
    weeks = [{"day": IS_START, "k": 2, "n": 60, "bench": 0.01, "X": cell}]
    c = h38.cell_stats(weeks, "X")
    assert c["mean_excess"] == pytest.approx(0.03 - 0.002 - 0.01)
    assert c["mean_excess_harsh"] == pytest.approx(0.03 - 0.004 - 0.01)


def test_run_weeks_on_a_drift_ordered_universe():
    data = _universe()
    days = [START + 120 + 7 * i for i in range(20)]
    run = h38.run_weeks(data, days, 100)
    assert run["skipped"] == 0 and len(run["weeks"]) == 20
    w = run["weeks"][3]
    # constant drifts: momentum holds the fastest 12 pairs and never trades after week 1
    assert w["MOM28"]["gross"] > w["bench"] > w["REV7"]["gross"]
    assert run["weeks"][0]["MOM28"]["turnover"] == 1.0
    assert w["MOM28"]["turnover"] < 0.01
    assert w["q_mom28"] == sorted(w["q_mom28"])
    cells = [h38.cell_stats(run["weeks"], c) for c in h38.CELLS]
    mom = cells[0]
    assert mom["mean_excess"] > 0 and mom["ci99_lower"] > 0
    assert not h38.passes(mom)  # only 20 weeks: below the 100-week minimum


def test_small_universe_weeks_are_skipped_and_stop_the_study():
    data = _universe(40)
    run = h38.run_weeks(data, [START + 120, START + 127], 100)
    assert run["skipped"] == 2 and run["weeks"] == []
    assert h38.verdict_of(run, []) == ("NOT VERIFIED", None)


def _cell(**kw):
    base = {
        "weeks": 181, "ci99_lower": 0.001, "mean_excess_harsh": 0.001,
        "mean_excess_first_half": 0.002, "mean_excess_second_half": 0.001,
    }  # fmt: skip
    return {**base, **kw}


def test_pass_rule_needs_all_four_conditions():
    run = {"scheduled": 181, "skipped": 0}
    assert h38.passes(_cell())
    assert not h38.passes(_cell(weeks=99))
    assert not h38.passes(_cell(ci99_lower=-0.0001))
    assert not h38.passes(_cell(mean_excess_harsh=0.0))
    assert not h38.passes(_cell(mean_excess_second_half=-0.001))
    a, b = _cell(cell="A", ci99_lower=0.001), _cell(cell="B", ci99_lower=0.003)
    assert h38.verdict_of(run, [a, b, _cell(cell="C", ci99_lower=-1.0)]) == ("PASS", b)
    assert h38.verdict_of(run, [_cell(ci99_lower=-1.0)]) == ("FAIL", None)
    assert h38.verdict_of({"scheduled": 181, "skipped": 19}, [_cell()])[0] == "NOT VERIFIED"


def test_coverage_counts_and_stop_rules():
    months = h38.month_range("2019-01", "2026-11")
    listing = {f"A{i:03d}USDT": months for i in range(220)}
    listing.update({f"E{i:02d}USDT": h38.month_range("2019-01", "2022-05") for i in range(35)})
    listing.update({"USDCUSDT": months, "BTCUPUSDT": months, "BTCDOWNUSDT": months, "NOFILEUSDT": []})
    res = h38.coverage(listing, h38.month_range("2020-01", "2023-06"))["summary"]
    assert res["kept"] == 255
    assert res["excluded"] == {"pegged": 1, "wrapped": 0, "leveraged": 2, "no 1d files": 1}
    assert res["ended_and_started_by_is_end"] == 35
    assert res["is_month_symbols_max"] == 255 and res["is_month_symbols_min"] == 220
    assert res["verdict"] == "PASS"
    few = {k: v for k, v in listing.items() if not k.startswith("E")}
    assert h38.coverage(few, h38.month_range("2020-01", "2023-06"))["summary"]["verdict"] == "NOT VERIFIED"
