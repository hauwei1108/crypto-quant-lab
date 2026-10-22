"""scripts/combo.py: fixed-weight combination of recorded runs.

Hand-made trades only; nothing here is research evidence.
"""

import json

import combo
import pytest

STAGE_DATES = {
    "is": ("2020-01-01 00:00:00", "2020-01-11 00:00:00"),
    "oos": ("2020-02-01 00:00:00", "2020-02-11 00:00:00"),
    "oos_stress": ("2020-02-01 00:00:00", "2020-02-11 00:00:00"),
}


def _member(run_id, pnl_by_day):
    stages = {}
    for stage, (start, end) in STAGE_DATES.items():
        trades = [
            {
                "close_date": f"{start[:8]}{day:02d} 12:00:00+00:00",
                "profit_abs": pnl,
                "profit_ratio": pnl / 100,
            }
            for day, pnl in pnl_by_day.items()
        ]
        stages[stage] = {
            "metrics": {"backtest_start": start, "backtest_end": end, "starting_balance": 1000},
            "trades": trades,
        }
    return {"run_id": run_id, "strategy": {"name": run_id}, "verdict": "FAIL", "stages": stages}


def test_equal_weight_average_and_trade_count():
    a = _member("A", {2: 10.0, 5: -5.0})
    b = _member("B", {2: -10.0, 7: 20.0})
    c = combo.combine([a, b], [0.5, 0.5])["oos"]
    assert c["days"] == 10
    assert c["total_trades"] == 4
    assert c["daily"][1] == pytest.approx(0.0)  # +1% and -1% cancel on day 2
    assert c["profit_factor"] == pytest.approx((5 + 10) / (5 + 2.5))


def test_offsetting_members_cut_drawdown():
    a = _member("A", {2: 50.0, 3: -50.0})
    b = _member("B", {2: -50.0, 3: 50.0})
    solo = combo.combine([a], [1.0])["oos"]["max_drawdown_account"]
    both = combo.combine([a, b], [0.5, 0.5])["oos"]["max_drawdown_account"]
    assert solo > 0.04
    assert both < 0.002


def test_cli_writes_records(tmp_path):
    runs = tmp_path / "runs"
    for rid, pnl in (("R1", {2: 10.0, 4: 8.0, 6: -3.0}), ("R2", {3: 6.0, 5: -2.0, 8: 9.0})):
        m = _member(rid, pnl)
        (runs / rid).mkdir(parents=True)
        rows = ["stage,pair,open_date,close_date,profit_ratio,profit_abs,is_short,funding_fees"]
        for stage, s in m["stages"].items():
            rows += [
                f"{stage},BTC/USDT,{t['close_date']},{t['close_date']},{t['profit_ratio']},{t['profit_abs']},False,0"
                for t in s["trades"]
            ]
        (runs / rid / "trades.csv").write_text("\n".join(rows) + "\n")
        rec = {
            "strategy": {"name": rid},
            "verdict": "FAIL",
            "stages": {k: v["metrics"] for k, v in m["stages"].items()},
        }
        (runs / rid / "run.json").write_text(json.dumps(rec))
    out = tmp_path / "out"
    code = combo.main(["R1", "R2", "--name", "T", "--out", str(out), "--runs-dir", str(runs)])
    res = json.loads((out / "result.json").read_text())
    assert code == (0 if res["verdict"] == "PASS" else 1)
    assert res["stages"]["oos"]["total_trades"] == 6
    assert len(res["gates"]) == 7
    assert "R1~R2" in res["oos_daily_correlation"]
    assert (out / "summary.md").read_text().startswith("# T")
