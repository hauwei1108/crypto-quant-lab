"""The forward-test config passes freqtrade's own config validation (no network)."""

import pytest
from conftest import REPO_ROOT

pytest.importorskip("freqtrade")


def test_forward_config_validates():
    from freqtrade.configuration import Configuration

    cfg = Configuration.from_files([str(REPO_ROOT / "forward" / "config.forward.json")])
    assert cfg["dry_run"] is True
    assert cfg["api_server"]["enabled"] is False
    assert cfg["db_url"].endswith("tradesv3.forward.sqlite")
