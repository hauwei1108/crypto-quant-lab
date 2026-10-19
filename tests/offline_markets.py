"""Offline Binance market metadata for CI (no pytest dependency).

CI and the Claude Code sandbox cannot reach api.binance.com (blocked / HTTP 451
on US runners). Backtesting only needs market precision/limits from the
exchange, so tests stub exactly that. Never use for research runs.
"""

# Approximation of Binance spot filters for the two research pairs.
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


def offline_reload_markets(self, force: bool = False, *, load_leverage_tiers: bool = True):
    self._api.set_markets(OFFLINE_MARKETS)
    self._api_async.set_markets(OFFLINE_MARKETS)
    self._markets = self._api.markets
    self._last_markets_refresh = 1
