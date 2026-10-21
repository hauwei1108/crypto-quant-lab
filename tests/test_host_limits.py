"""Research container caps: 1.5 GiB everywhere except the dedicated research box."""

import sys

from conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import research  # noqa: E402


def test_host_role_defaults_to_shared(tmp_path):
    assert research.host_role(tmp_path / "missing") == "shared"
    role = tmp_path / "role"
    role.write_text("research\n", encoding="utf-8")
    assert research.host_role(role) == "research"


def test_only_research_box_raises_limits(monkeypatch):
    monkeypatch.delenv("CQL_RESEARCH_MEM", raising=False)
    monkeypatch.delenv("CQL_RESEARCH_CPUS", raising=False)
    for role in ("shared", "live"):
        env = research.container_env(role)
        assert "CQL_RESEARCH_MEM" not in env and "CQL_RESEARCH_CPUS" not in env
    env = research.container_env("research")
    assert env["CQL_RESEARCH_MEM"] == "8g"
    assert env["CQL_RESEARCH_CPUS"] == "2.0"


def test_compose_default_stays_small():
    text = (REPO_ROOT / "docker-compose.research.yml").read_text(encoding="utf-8")
    assert "mem_limit: ${CQL_RESEARCH_MEM:-1536m}" in text
    assert "memswap_limit: ${CQL_RESEARCH_MEM:-1536m}" in text
