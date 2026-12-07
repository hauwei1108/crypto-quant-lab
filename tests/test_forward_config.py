"""The forward-test config passes freqtrade's own config validation (no network).

Full (non-preliminary) schema validation is what `freqtrade trade` runs; on
2026-10-20 an incomplete `api_server` block passed the preliminary check but
failed this one on EC2. Since 2026-10-21 the block is complete, with empty
secrets that the EC2-only env file (FREQTRADE__API_SERVER__*) fills in.
"""

import json
import re

import pytest
from conftest import REPO_ROOT

pytest.importorskip("freqtrade")

BOTS = json.loads((REPO_ROOT / "forward" / "BOTS.json").read_text())
CONFIGS = sorted(json.loads((REPO_ROOT / b["lock"]).read_text())["config"] for b in BOTS.values())


def set_api_env(monkeypatch):
    """What forward/runtime/api.env supplies on the host (generated there, never in git)."""
    monkeypatch.setenv("FREQTRADE__API_SERVER__PASSWORD", "cqltestpassword")
    monkeypatch.setenv("FREQTRADE__API_SERVER__JWT_SECRET_KEY", "cqltestjwt" + "0" * 40)
    monkeypatch.setenv("FREQTRADE__API_SERVER__WS_TOKEN", "cqltestws")


@pytest.mark.parametrize("config", CONFIGS)
def test_forward_config_validates(config, monkeypatch):
    set_api_env(monkeypatch)
    from freqtrade.configuration import Configuration
    from freqtrade.configuration.config_validation import validate_config_schema

    cfg = Configuration.from_files([str(REPO_ROOT / config)])
    validate_config_schema(cfg, preliminary=False)
    assert cfg["dry_run"] is True
    assert cfg["api_server"]["enabled"] and cfg["api_server"]["listen_port"] == 8080
    assert cfg["api_server"]["password"] == "cqltestpassword"  # env file overrides the empty field
    assert cfg["api_server"]["jwt_secret_key"] == "cqltestjwt" + "0" * 40
    assert cfg["db_url"].endswith("tradesv3.forward.sqlite")
    assert cfg["exchange"].get("enable_ws", True) is True  # frozen configs keep the websocket default


def home_override_env() -> dict:
    """Literal FREQTRADE__* entries of deploy/home/compose.home.yml (the file uses
    compose's !reset tag, so it is read as text; ${...} entries are filled by cql-ssm-entry)."""
    text = (REPO_ROOT / "deploy" / "home" / "compose.home.yml").read_text()
    pairs = re.findall(r'^\s+(FREQTRADE__[A-Z_]+):\s*"([^"$]*)"\s*$', text, flags=re.MULTILINE)
    return dict(pairs)


@pytest.mark.parametrize("config", CONFIGS)
def test_home_override_turns_websocket_off(config, monkeypatch):
    """On the home host TCP 9443 (Binance spot streams) is blocked: freqtrade must read the
    override's variable as the boolean False, and the config must still validate."""
    env = home_override_env()
    assert env.get("FREQTRADE__EXCHANGE__ENABLE_WS") == "false"
    set_api_env(monkeypatch)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    from freqtrade.configuration import Configuration
    from freqtrade.configuration.config_validation import validate_config_schema

    cfg = Configuration.from_files([str(REPO_ROOT / config)])
    validate_config_schema(cfg, preliminary=False)
    assert cfg["exchange"]["enable_ws"] is False
    assert cfg["dry_run"] is True
    assert cfg["api_server"]["listen_ip_address"] == "127.0.0.1"
