"""Offline Binance market metadata for CI (no pytest dependency).

CI and the Claude Code sandbox cannot reach api.binance.com (blocked / HTTP 451
on US runners). Backtesting only needs market precision/limits from the
exchange, so tests stub exactly that. Never use for research runs.
"""

import json
from pathlib import Path

# Approximation of Binance spot filters for the research pairs (futures below).
OFFLINE_MARKETS = {
    "BTC/USDT": {
        "id": "BTCUSDT",
        "symbol": "BTC/USDT",
        "base": "BTC",
        "quote": "USDT",
        "baseId": "BTC",
        "quoteId": "USDT",
        "type": "spot",
        "spot": True,
        "margin": False,
        "swap": False,
        "future": False,
        "option": False,
        "contract": False,
        "active": True,
        "precision": {"amount": 0.00001, "price": 0.01},
        "limits": {
            "amount": {"min": 0.00001, "max": 9000.0},
            "price": {"min": 0.01, "max": 1000000.0},
            "cost": {"min": 5.0, "max": None},
            "leverage": {"min": None, "max": None},
        },
        "info": {},
    },
    "ETH/USDT": {
        "id": "ETHUSDT",
        "symbol": "ETH/USDT",
        "base": "ETH",
        "quote": "USDT",
        "baseId": "ETH",
        "quoteId": "USDT",
        "type": "spot",
        "spot": True,
        "margin": False,
        "swap": False,
        "future": False,
        "option": False,
        "contract": False,
        "active": True,
        "precision": {"amount": 0.0001, "price": 0.01},
        "limits": {
            "amount": {"min": 0.0001, "max": 9000.0},
            "price": {"min": 0.01, "max": 1000000.0},
            "cost": {"min": 5.0, "max": None},
            "leverage": {"min": None, "max": None},
        },
        "info": {},
    },
}


def _spot_market(base: str, amount_step: float, price_step: float) -> dict:
    return {
        "id": f"{base}USDT",
        "symbol": f"{base}/USDT",
        "base": base,
        "quote": "USDT",
        "baseId": base,
        "quoteId": "USDT",
        "type": "spot",
        "spot": True,
        "margin": False,
        "swap": False,
        "future": False,
        "option": False,
        "contract": False,
        "active": True,
        "precision": {"amount": amount_step, "price": price_step},
        "limits": {
            "amount": {"min": amount_step, "max": 9000000.0},
            "price": {"min": price_step, "max": 1000000.0},
            "cost": {"min": 5.0, "max": None},
            "leverage": {"min": None, "max": None},
        },
        "info": {},
    }


for _base, _amount, _price in (
    ("BNB", 0.001, 0.01),
    ("XRP", 0.1, 0.0001),
    ("ADA", 0.1, 0.0001),
    ("LTC", 0.001, 0.01),
):
    OFFLINE_MARKETS[f"{_base}/USDT"] = _spot_market(_base, _amount, _price)

# The rest of the research pool (research/splits.json) with generic filters.
_SPLITS = Path(__file__).resolve().parents[1] / "research" / "splits.json"
for _pair in json.loads(_SPLITS.read_text(encoding="utf-8"))["pairs"]:
    if _pair not in OFFLINE_MARKETS:
        OFFLINE_MARKETS[_pair] = _spot_market(_pair.split("/")[0], 0.01, 0.0001)


def _futures_market(spot: dict) -> dict:
    base = spot["base"]
    return dict(
        spot,
        id=f"{base}USDT",
        symbol=f"{base}/USDT:USDT",
        settle="USDT",
        settleId="USDT",
        type="swap",
        spot=False,
        swap=True,
        contract=True,
        linear=True,
        inverse=False,
        contractSize=1.0,
        limits=dict(spot["limits"], leverage={"min": 1, "max": 20}),
    )


# Approximation of Binance USDT-M perpetuals (leverage tiers come from freqtrade's
# bundled binance_leverage_tiers.json in dry-run).
for _spot in list(OFFLINE_MARKETS.values()):
    OFFLINE_MARKETS[f"{_spot['base']}/USDT:USDT"] = _futures_market(_spot)


def offline_reload_markets(self, force: bool = False, *, load_leverage_tiers: bool = True):
    self._api.set_markets(OFFLINE_MARKETS)
    self._api_async.set_markets(OFFLINE_MARKETS)
    self._markets = self._api.markets
    self._last_markets_refresh = 1
    if load_leverage_tiers and self.trading_mode.value == "futures":
        self.fill_leverage_tiers()
