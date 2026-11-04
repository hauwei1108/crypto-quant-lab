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


def test_freqai_image_only_on_research_box(monkeypatch):
    monkeypatch.delenv("FREQTRADE_IMAGE_TAG", raising=False)
    assert "FREQTRADE_IMAGE_TAG" not in research.container_env("research")
    env = research.container_env("research", freqai=True)
    assert env["FREQTRADE_IMAGE_TAG"] == "2026.9_freqai"
    for role in ("shared", "live"):
        try:
            research.container_env(role, freqai=True)
        except RuntimeError as e:
            assert "research box" in str(e)
        else:
            raise AssertionError(f"FreqAI must be refused on role {role}")


def test_freqai_strategies_get_the_freqai_config():
    settings = research.Settings()
    assert research.uses_freqai(settings, "FreqaiReturnV1")
    assert not research.uses_freqai(settings, "TsMomentumV3")
    assert research.config_args(settings, "FreqaiReturnV1", "spot") == [
        "--config", settings.config, "--config", research.FREQAI_CONFIG,
    ]  # fmt: skip
    assert research.config_args(settings, "TsMomentumV3", "spot") == ["--config", settings.config]
    assert research.uses_freqai(settings, "TsMomentumMlV1")
    assert research.config_args(settings, "TsMomentumMlV1", "spot") == [
        "--config", settings.config, "--config", "user_data/config.research.freqai.TsMomentumMlV1.json",
    ]  # fmt: skip
