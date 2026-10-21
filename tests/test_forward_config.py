"""The forward-test config passes freqtrade's own config validation (no network).

Full (non-preliminary) schema validation is what `freqtrade trade` runs; on
2026-10-20 an incomplete `api_server` block passed the preliminary check but
failed this one on EC2. Since 2026-10-21 the block is complete, with empty
secrets that the EC2-only env file (FREQTRADE__API_SERVER__*) fills in.
"""

import json

import pytest
from conftest import REPO_ROOT

pytest.importorskip("freqtrade")

BOTS = json.loads((REPO_ROOT / "forward" / "BOTS.json").read_text())
CONFIGS = sorted(json.loads((REPO_ROOT / b["lock"]).read_text())["config"] for b in BOTS.values())


@pytest.mark.parametrize("config", CONFIGS)
def test_forward_config_validates(config, monkeypatch):
    monkeypatch.setenv("FREQTRADE__API_SERVER__PASSWORD", "cqltestpassword")
    monkeypatch.setenv("FREQTRADE__API_SERVER__JWT_SECRET_KEY", "cqltestjwt" + "0" * 40)
    monkeypatch.setenv("FREQTRADE__API_SERVER__WS_TOKEN", "cqltestws")
    from freqtrade.configuration import Configuration
    from freqtrade.configuration.config_validation import validate_config_schema

    cfg = Configuration.from_files([str(REPO_ROOT / config)])
    validate_config_schema(cfg, preliminary=False)
    assert cfg["dry_run"] is True
    assert cfg["api_server"]["enabled"] and cfg["api_server"]["listen_port"] == 8080
    assert cfg["api_server"]["password"] == "cqltestpassword"  # env file overrides the empty field
    assert cfg["api_server"]["jwt_secret_key"] == "cqltestjwt" + "0" * 40
    assert cfg["db_url"].endswith("tradesv3.forward.sqlite")
