"""The forward-test config passes freqtrade's own config validation (no network).

Full (non-preliminary) schema validation is what `freqtrade trade` runs; on
2026-10-20 an `api_server: {enabled: false}` block passed the preliminary check
but failed this one on EC2 (missing listen_ip_address etc.), so the block is
omitted entirely.
"""

import pytest
from conftest import REPO_ROOT

pytest.importorskip("freqtrade")


def test_forward_config_validates():
    from freqtrade.configuration import Configuration
    from freqtrade.configuration.config_validation import validate_config_schema

    cfg = Configuration.from_files([str(REPO_ROOT / "forward" / "config.forward.json")])
    validate_config_schema(cfg, preliminary=False)
    assert cfg["dry_run"] is True
    assert not cfg.get("api_server", {}).get("enabled")
    assert cfg["db_url"].endswith("tradesv3.forward.sqlite")
