"""H37 stage 1 event study: pure functions on synthetic data (no network)."""

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("h37", ROOT / "scripts" / "h37_unlock_study.py")
h37 = importlib.util.module_from_spec(spec)
sys.modules["h37"] = h37
spec.loader.exec_module(h37)

DAY = h37.DAY
T0 = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp())
DAYS = 600


def _event(sym, day, size=0.02, insiders=True, private_sale=False):
    return {
        "symbol": sym,
        "day": T0 + day * DAY,
        "name": sym,
        "size": size,
        "insiders": insiders,
        "private_sale": private_sale,
    }


def _flat(days=DAYS, price=100.0):
    return {T0 + d * DAY: price for d in range(days)}


def test_extract_events_merges_same_day_and_filters_size_and_category():
    index = {
        "data": [
            {
                "name": "Tok",
                "maxSupply": 1000,
                "tokenPrice": [{"symbol": "tok"}],
                "events": [
                    {
                        "unlockType": "cliff",
                        "category": "insiders",
                        "timestamp": T0 + 3600,
                        "noOfTokens": [6],
                    },
                    {
                        "unlockType": "cliff",
                        "category": "privateSale",
                        "timestamp": T0 + 7200,
                        "noOfTokens": [6],
                    },
                    {
                        "unlockType": "cliff",
                        "category": "insiders",
                        "timestamp": T0 + 5 * DAY,
                        "noOfTokens": [5],
                    },
                    {
                        "unlockType": "cliff",
                        "category": "airdrop",
                        "timestamp": T0 + 9 * DAY,
                        "noOfTokens": [500],
                    },
                    {
                        "unlockType": "linear",
                        "category": "insiders",
                        "timestamp": T0 + 9 * DAY,
                        "noOfTokens": [0, 500],
                    },
                ],
            },
            {"name": "NoMax", "maxSupply": None, "tokenPrice": [{"symbol": "x"}], "events": []},
        ]
    }
    ev = h37.extract_events(index)
    assert len(ev) == 1  # 0.6 % + 0.6 % merged to 1.2 %; the 0.5 % one and other categories dropped
    assert ev[0]["symbol"] == "TOK" and ev[0]["day"] == T0
    assert abs(ev[0]["size"] - 0.012) < 1e-12 and ev[0]["insiders"] and ev[0]["private_sale"]


def test_events_csv_round_trip(tmp_path):
    ev = [_event("AAA", 40), _event("BBB", 50, size=0.07, insiders=False, private_sale=True)]
    h37.write_events(tmp_path / "e.csv", ev)
    back = h37.read_events(tmp_path / "e.csv")
    assert [(e["symbol"], e["day"], e["insiders"], e["private_sale"]) for e in back] == [
        (e["symbol"], e["day"], e["insiders"], e["private_sale"]) for e in ev
    ]


def test_trade_sign_costs_and_funding():
    tok = {T0: 100.0, T0 + 7 * DAY: 90.0}
    btc = {T0: 100.0, T0 + 7 * DAY: 105.0}
    f_tok = [(T0, 0.001), (T0 + DAY, -0.002), (T0 + 7 * DAY, 0.5)]  # last one is outside [t0, t1)
    f_btc = [(T0 + DAY, 0.0005)]
    hedged, naked = h37.trade(tok, btc, f_tok, f_btc, T0, T0 + 7 * DAY)
    assert abs(hedged - (0.10 + 0.05 - 0.006 - 0.001 - 0.0005)) < 1e-12
    assert abs(naked - (0.10 - 0.003 - 0.001)) < 1e-12
    assert h37.trade(tok, btc, [], [], T0, T0 + 8 * DAY) is None  # missing candle


def test_study_finds_planted_pre_unlock_drop():
    unlock_days = list(range(60, 560, 15))
    tok, price = {}, 100.0
    drop = {d - k for d in unlock_days for k in range(1, 8)}  # falls 1 %/day in the 7 days before
    for d in range(DAYS):
        tok[T0 + d * DAY] = price
        price *= 0.99 if d in drop else 1.0
    opens = {"BTCUSDT": _flat(), "AAAUSDT": tok}
    fund = {"BTCUSDT": [], "AAAUSDT": []}
    events = [_event("AAA", d) for d in unlock_days]
    c = h37.study_cell("pre7", events, opens, fund, T0, T0 + DAYS * DAY)
    assert c["events"] == len(unlock_days) and c["tokens"] == 1
    assert c["mean_net"] > 0.05 and c["ci99_lower"] > 0 and c["mean_excess"] > 0
    assert h37.passes(c)
    post = h37.study_cell("post7", events, opens, fund, T0, T0 + DAYS * DAY)
    assert post["mean_net"] < 0 and not h37.passes(post)  # flat after the unlock, costs only
    verdict, chosen = h37.verdict_of([c, post])
    assert verdict == "PASS" and chosen["cell"] == "pre7"


def test_token_that_always_lags_btc_does_not_pass_on_excess():
    # token loses 0.5 %/day every day: hedged short earns, but no more around unlocks than on any day
    tok = {T0 + d * DAY: 100.0 * 0.995**d for d in range(DAYS)}
    opens = {"BTCUSDT": _flat(), "AAAUSDT": tok}
    fund = {"BTCUSDT": [], "AAAUSDT": []}
    events = [_event("AAA", d) for d in range(60, 560, 12)]
    c = h37.study_cell("pre7", events, opens, fund, T0, T0 + DAYS * DAY)
    assert c["ci99_lower"] > 0 and abs(c["mean_excess"]) < 1e-9
    assert not h37.passes(c)


def test_overlap_is_window_and_missing_perp_are_dropped():
    opens = {"BTCUSDT": _flat(), "AAAUSDT": _flat()}
    fund = {"BTCUSDT": [], "AAAUSDT": []}
    events = [
        _event("AAA", 10),  # pre30 entry before in-sample start
        _event("AAA", 100),
        _event("AAA", 110),  # entry inside the previous holding period
        _event("AAA", 140),
        _event("ZZZ", 200),  # no perpetual
        _event("AAA", DAYS + 5),  # exit after in-sample end
    ]
    c = h37.study_cell("pre30", events, opens, fund, T0, T0 + DAYS * DAY)
    assert c["events"] == 2
    assert c["dropped"] == {"outside_is": 2, "no_candle": 1, "overlap": 1}
    assert abs(c["mean_net"] + h37.COST_HEDGED) < 1e-12  # flat prices: costs only


def test_verdict_not_verified_when_every_cell_is_thin():
    thin = {"events": 5, "ci99_lower": 0.1, "mean_excess": 0.1}
    assert h37.verdict_of([thin, thin])[0] == "NOT VERIFIED"
    full_bad = {"events": 40, "ci99_lower": -0.01, "mean_excess": 0.1}
    assert h37.verdict_of([thin, full_bad])[0] == "FAIL"


def test_downloads_never_reach_past_in_sample_end(monkeypatch, tmp_path):
    monkeypatch.setattr(h37, "CACHE", tmp_path)
    urls = []
    monkeypatch.setattr(h37, "_get", lambda url, retries=4: urls.append(url))
    end = datetime(2023, 7, 1, tzinfo=timezone.utc)
    assert h37.daily_opens("AAAUSDT", end) == {} and h37.funding("AAAUSDT", end) == []
    months = sorted({u.rsplit("-", 2)[-2] + "-" + u.rsplit("-", 1)[-1][:2] for u in urls})
    assert months[0] == "2020-01" and months[-1] == "2023-06"
    assert all("/futures/um/" in u for u in urls)
