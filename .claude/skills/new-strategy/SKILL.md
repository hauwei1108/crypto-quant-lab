---
name: new-strategy
description: Add a new Freqtrade strategy or a new version of an existing one in crypto-quant-lab, with the required versioning, safety constraints, and tests. Use when the user asks to create, modify, tune, or fix a strategy's trading logic.
---

# New strategy / new version

## Rules

- File name == class name == `<Idea>V<major>` (e.g. `EmaTrendV2.py` / `class EmaTrendV2`).
- **Changing entry/exit/risk logic of an existing version is forbidden.** Copy to a new major version instead. Earlier runs must stay reproducible from their recorded sha256.
- Only cosmetic edits (comments, formatting) on an existing file; bump the patch in `version()` and note it in MEMORY.md.
- Never touch `paper/` (the frozen paper-trading copy).
- Long-only spot by default: `can_short = False`. A long/short strategy sets `can_short = True`, which makes `research.py` run it on USDT-M futures (`config.research.futures.json`, pairs/costs from the `futures` block of `research/splits.json`); it must define `leverage()` returning exactly `1.0` (`check_safety.py` enforces this) and is listed in `FUTURES_STRATEGIES` in `tests/conftest.py`. `INTERFACE_VERSION = 3`, timeframe `1h` or `4h` (tests assert it is one of the timeframes downloaded per `research/splits.json`; adding another needs `splits.json` timeframes, the test list, and a MEMORY note). On 4h keep `startup_candle_count` ≤ 300: data starts 2019-11-01, only ~366 4h candles exist before the IS start.
- `stoploss` between -0.25 and 0, market orders (config uses `price_side: other`).
- No lookahead: rolling windows on past candles only (`.shift(1)` for channels), never `shift(-n)`, never `iloc[-1]`-style whole-frame stats. `tests/test_strategies.py` checks every signal candle by truncation.
- Hyperopt parameters: only `buy` / `sell` spaces with narrow, meaningful ranges; precompute indicators for every value in `param.range` inside `populate_indicators`.
- No external data. Peer pairs from the research whitelist may be read through `self.dp` (same timeframe, merged on `date`) only if the strategy also runs with `dp` absent and has a fake-DataProvider test that truncates every pair (see `tests/test_cross_sectional.py`).

## Template

```python
"""<Idea> (long-only, spot).

Hypothesis: <one falsifiable sentence>.

Version rule: any change to entry/exit/risk logic -> new class/file (V2, ...).
"""

import talib.abstract as ta
from pandas import DataFrame

from freqtrade.strategy import IntParameter, IStrategy


class IdeaV1(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    can_short = False
    minimal_roi = {"0": 100}
    stoploss = -0.08
    trailing_stop = False
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    startup_candle_count = 200
    order_types = {"entry": "market", "exit": "market", "stoploss": "market", "stoploss_on_exchange": False}

    def version(self) -> str:
        return "1.0.0"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame: ...
    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame: ...
    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame: ...
```

## Checklist

1. Add the class name to `STRATEGIES` in `tests/conftest.py`.
2. `pytest` and `ruff check .` pass locally → report PASS/FAIL per test file.
3. Add the hypothesis to the queue in `research/MEMORY.md`.
4. Commit to `main` (no pull request, CLAUDE.md rule 6); the message says what was verified and what was not. Real-data results are **NOT VERIFIED** until a `research-run` on EC2 produces a run record.
