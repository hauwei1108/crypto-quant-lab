"""`freqtrade` entry point with Binance market metadata stubbed (CI only).

Used by test_research_pipeline.py via CQL_FREQTRADE_CMD so scripts/research.py
can be exercised end-to-end without network access. Never use for research.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from freqtrade.exchange.exchange import Exchange  # noqa: E402
from freqtrade.main import main  # noqa: E402
from offline_markets import offline_reload_markets  # noqa: E402

Exchange.reload_markets = offline_reload_markets

if __name__ == "__main__":
    main(sys.argv[1:])
