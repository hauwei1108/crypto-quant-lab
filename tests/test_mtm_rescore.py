"""Mark-to-market re-scoring: pure functions on synthetic prices (no network)."""

from datetime import datetime, timedelta, timezone

import pytest

import mtm_rescore as mtm
from research import daily_returns

T0 = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp())
T1 = int(datetime(2020, 3, 1, tzinfo=timezone.utc).timestamp())
GATES = {
    "oos_min_trades": 30, "oos_min_profit_total": 0.0, "oos_min_profit_factor": 1.1,
    "oos_max_drawdown_account": 0.25, "oos_stress_min_profit_total": 0.0, "oos_bootstrap_mean_ci_lower": 0.0,
    "oos_to_is_sharpe_min_ratio": 0.3,
}  # fmt: skip


def _iso(day, hour=0):
    return (datetime(2020, 1, 1, tzinfo=timezone.utc) + timedelta(days=day, hours=hour)).isoformat(sep=" ")


def _prices(key, path):
    """path: {(day, hour): open}; every other hour is missing."""
    p = mtm.Prices(T0, T1)
    p.put(key, [(T0 + d * 86400 + h * 3600, px) for (d, h), px in path.items()])
    return p


def _trade(pair, open_at, close_at, ratio, profit, short=False, funding=0.0):
    return {
        "pair": pair, "open_date": _iso(*open_at), "close_date": _iso(*close_at),
        "profit_ratio": ratio, "profit_abs": profit, "is_short": str(short), "funding_fees": funding,
    }  # fmt: skip


def test_pair_key():
    assert mtm.pair_key("BTC/USDT") == ("spot", "BTCUSDT")
    assert mtm.pair_key("XRP/USDT:USDT") == ("futures", "XRPUSDT")


def test_prices_exact_and_look_back():
    key = ("spot", "AUSDT")
    p = _prices(key, {(1, 0): 10.0, (2, 22): 12.0})
    assert p.at(key, T0 + 86400) == 10.0
    assert p.at(key, T0 + 86400 + 3600) is None  # missing candle, no look-back asked
    assert p.at(key, T0 + 3 * 86400, mtm.MAX_BACK_HOURS) == 12.0  # 2 hours earlier
    assert p.at(key, T0 + 5 * 86400, mtm.MAX_BACK_HOURS) is None  # nothing within 24 h
    assert p.at(key, T0 + 86400 + 60) is None  # not on the hour
    assert p.at(("spot", "BUSDT"), T0 + 86400) is None


def test_long_trade_is_marked_every_midnight_and_ends_on_its_profit():
    key = ("spot", "AUSDT")
    # bought day 0 at 10:00 for 100 (notional 100), sold day 3 at 08:00 with +10
    prices = _prices(key, {(0, 10): 100.0, (1, 0): 110.0, (2, 0): 90.0, (3, 0): 105.0})
    t = _trade("A/USDT", (0, 10), (3, 8), 0.10, 10.0)
    assert mtm.trade_marks(t, prices) == pytest.approx({18262: 10.0, 18263: -10.0, 18264: 5.0})
    res = mtm.mtm_daily([t], _iso(0), _iso(5), 1000.0, prices)
    equity = [1010.0, 990.0, 1005.0, 1010.0, 1010.0]
    expect = [equity[0] / 1000.0 - 1] + [b / a - 1 for a, b in zip(equity, equity[1:])]
    assert res["returns"] == pytest.approx(expect)
    assert res["fallback_trades"] == 0 and res["final_equity_matches"]
    # the realized curve books everything on day 3
    assert daily_returns([t], _iso(0), _iso(5), 1000.0) == pytest.approx([0, 0, 0, 0.01, 0])


def test_short_trade_with_funding():
    key = ("futures", "AUSDT")
    prices = _prices(key, {(0, 0): 100.0, (1, 0): 120.0, (2, 0): 80.0})
    # short 200 notional for exactly 2 days, +40 price P&L + 4 funding = 44
    t = _trade("A/USDT:USDT", (0, 0), (2, 0), 0.22, 44.0, short=True, funding=4.0)
    marks = mtm.trade_marks(t, prices)
    assert marks == pytest.approx({18262: -200.0 * 0.2 + 2.0, 18263: 200.0 * 0.2 + 4.0})
    res = mtm.mtm_daily([t], _iso(0), _iso(4), 1000.0, prices)
    assert res["final_equity_matches"]
    assert res["returns"][0] == pytest.approx(-0.038)


def test_fallback_to_close_day_booking_when_a_price_is_missing():
    key = ("spot", "AUSDT")
    t = _trade("A/USDT", (0, 10), (3, 8), 0.10, 10.0)
    realized = daily_returns([t], _iso(0), _iso(5), 1000.0)
    for path in (
        {(1, 0): 110.0, (2, 0): 90.0, (3, 0): 105.0},  # no entry candle
        {(0, 10): 100.0, (3, 0): 105.0},  # day-2 midnight and the 24 h before it missing
    ):
        res = mtm.mtm_daily([t], _iso(0), _iso(5), 1000.0, _prices(key, path))
        assert res["fallback_trades"] == 1 and res["fallback_spanning_midnight"] == 1
        assert res["returns"] == pytest.approx(realized)
    same_candle = _trade("A/USDT", (0, 10), (0, 10), 0.01, 1.0)
    res = mtm.mtm_daily([same_candle], _iso(0), _iso(5), 1000.0, _prices(key, {(0, 10): 100.0}))
    assert res["fallback_trades"] == 1 and res["fallback_spanning_midnight"] == 0
    flat = _trade("A/USDT", (0, 10), (3, 8), 0.0, 0.0)
    assert mtm.trade_marks(flat, _prices(key, {(0, 10): 100.0})) is None


def test_intraday_trades_give_the_realized_curve():
    key = ("spot", "AUSDT")
    prices = _prices(key, {(d, h): 100.0 + d + h for d in range(6) for h in range(24)})
    trades = [_trade("A/USDT", (d, 3), (d, 9), 0.01 * (d - 2), 1.0 * (d - 2)) for d in range(5)]
    res = mtm.mtm_daily(trades, _iso(0), _iso(6), 1000.0, prices)
    assert res["returns"] == pytest.approx(daily_returns(trades, _iso(0), _iso(6), 1000.0))


def test_a_trade_closing_at_the_end_of_the_backtest_extends_the_curve():
    key = ("spot", "AUSDT")
    prices = _prices(key, {(0, 0): 100.0, (1, 0): 104.0, (1, 23): 106.0})
    t = _trade("A/USDT", (0, 0), (2, 0), 0.05, 5.0)  # force-exited at the exclusive end
    res = mtm.mtm_daily([t], _iso(0), _iso(2), 1000.0, prices)
    # day 1's mark looks back to the 23:00 candle; the profit lands on day 2 like daily_returns
    assert res["returns"] == pytest.approx([0.004, 1006 / 1004 - 1, 1005 / 1006 - 1])
    assert res["final_equity_matches"]
    assert len(daily_returns([t], _iso(0), _iso(2), 1000.0)) == 3


def test_needed_months_stop_at_the_last_allowed_month():
    trades = [_trade("A/USDT", (0, 0), (40, 0), 0.1, 1.0), _trade("B/USDT:USDT", (35, 0), (70, 0), 0.1, 1.0)]
    run = {"stages": {s: {"trades": trades} for s in mtm.STAGES}}
    got = mtm.needed_months([run], "2020-02")
    assert got == {("spot", "AUSDT"): ["2020-01", "2020-02"], ("futures", "BUSDT"): ["2020-02"]}


def test_reading_replaces_three_gates_and_is_not_a_verdict():
    oos = {"total_trades": 100, "profit_total": 0.5, "profit_factor": 1.5}
    assert mtm.reading(GATES, oos, 0.4, 0.2, 0.0001, 0.8) == {"reading": "PASS", "failed": []}
    r = mtm.reading(GATES, oos, 0.4, 0.3, -0.0001, None)
    assert r["reading"] == "FAIL"
    assert r["failed"] == [
        "oos_max_drawdown_account", "oos_bootstrap_daily_mean_ci_lower", "oos_to_is_daily_sharpe_ratio",
    ]  # fmt: skip
    few = {**oos, "total_trades": 10}
    assert mtm.reading(GATES, few, 0.4, 0.2, 0.0001, 0.8)["failed"] == ["oos_min_trades"]


def test_max_drawdown_and_monthly():
    assert mtm.max_drawdown([0.1, -0.5, 0.2]) == pytest.approx(0.5)
    first = datetime(2020, 1, 30).date()
    assert mtm.monthly(first, [0.1, 0.1, 0.2]) == pytest.approx({"2020-01": 0.21, "2020-02": 0.2})


def test_load_run_derives_missing_balance_and_uses_the_tuned_in_sample_stage(tmp_path):
    import json

    stage = {"backtest_start": "2020-01-01 00:00:00", "backtest_end": "2020-02-01 00:00:00"}
    rec = {
        "run_id": "r1", "verdict": "FAIL", "strategy": {"name": "S"},
        "stages": {
            "is_default": {**stage, "profit_total": 0.5, "profit_total_abs": 500.0},
            "is_optimized": {**stage, "profit_total": 0.2, "profit_total_abs": 200.0},
            "oos": {**stage, "profit_total": -0.1, "profit_total_abs": -100.0},
            "oos_stress": {**stage, "profit_total": 0.3, "profit_total_abs": 300.0, "starting_balance": 1000},
        },
    }  # fmt: skip
    (tmp_path / "run.json").write_text(json.dumps(rec), encoding="utf-8")
    head = "stage,pair,open_date,close_date,profit_ratio,profit_abs,is_short,funding_fees\n"
    row = "A/USDT,2020-01-02 00:00:00+00:00,2020-01-03 00:00:00+00:00,0.1,1.0,False,0.0\n"
    (tmp_path / "trades.csv").write_text(head + "is_default," + row + "oos," + row)
    run = mtm.load_run(tmp_path)
    assert [run["stages"][s]["metrics"]["starting_balance"] for s in mtm.STAGES] == [1000.0, 1000.0, 1000]
    assert [len(run["stages"][s]["trades"]) for s in mtm.STAGES] == [0, 1, 0]
    (tmp_path / "trades.csv").unlink()
    assert mtm.load_run(tmp_path) is None


def test_score_run_in_one_step_equals_build_then_finish():
    key = ("spot", "AUSDT")
    prices = _prices(key, {(d, h): 100.0 + 3 * (d % 5) + h / 24 for d in range(50) for h in range(24)})
    trades = [_trade("A/USDT", (d, 4), (d + 3, 8), 0.02, 2.0) for d in range(0, 40, 4)]
    stage = {
        "backtest_start": _iso(0), "backtest_end": _iso(45), "starting_balance": 1000.0,
        "total_trades": 10, "profit_total": 0.02, "profit_factor": 2.0, "max_drawdown_account": 0.01,
    }  # fmt: skip
    run = {
        "run_id": "r", "strategy": "S", "verdict": "FAIL",
        "stages": {s: {"metrics": stage, "trades": trades} for s in mtm.STAGES},
    }  # fmt: skip
    gates = {**GATES, "bootstrap_samples": 200, "bootstrap_seed": 42, "bootstrap_mean_block_days": 10}
    one = mtm.score_run(run, prices, gates)
    built = mtm.build_run(run, prices)
    cis = {k: mtm.ci_block(built["_series"]["oos"][k], gates) for k in ("old", "mtm")}
    two = mtm.finish_run(built, run, gates, cis)
    assert mtm._strip(one) == mtm._strip(two)
    assert one["checked"] and one["oos"]["fallback_trades"] == 0
    assert one["oos"]["mtm"]["nonzero_days"] > one["oos"]["old"]["nonzero_days"]
    assert one["oos_mtm"]["failed"][0] == "oos_min_trades"
