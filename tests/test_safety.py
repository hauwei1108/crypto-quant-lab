"""check_safety.py must pass on the repo and catch each forbidden pattern."""

import hashlib
import json
import shutil

import pytest
from check_safety import run_checks
from conftest import REPO_ROOT


def test_repository_is_safe():
    assert run_checks(REPO_ROOT) == []


@pytest.fixture
def mini_repo(tmp_path):
    (tmp_path / "paper" / "strategies").mkdir(parents=True)
    shutil.copy(REPO_ROOT / "paper" / "PAPER_LOCK.json", tmp_path / "paper" / "PAPER_LOCK.json")
    (tmp_path / "user_data").mkdir()
    shutil.copy(REPO_ROOT / "user_data" / "config.research.json", tmp_path / "user_data" / "config.json")
    assert run_checks(tmp_path) == []
    return tmp_path


def _edit_config(repo, **changes):
    path = repo / "user_data" / "config.json"
    cfg = json.loads(path.read_text())
    for dotted, value in changes.items():
        section, _, field = dotted.partition("__")
        if field:
            cfg[section][field] = value
        else:
            cfg[section] = value
    path.write_text(json.dumps(cfg))


@pytest.mark.parametrize(
    "changes",
    [
        {"dry_run": False},
        {"trading_mode": "futures"},  # margin_mode "" (not isolated)
        {"trading_mode": "futures", "margin_mode": "cross"},
        {"trading_mode": "margin"},
        {"exchange__key": "abc"},
        {"exchange__secret": "abc"},
    ],
)
def test_config_violations_detected(mini_repo, changes):
    _edit_config(mini_repo, **changes)
    assert run_checks(mini_repo)


def test_isolated_futures_config_allowed(mini_repo):
    _edit_config(mini_repo, trading_mode="futures", margin_mode="isolated")
    assert run_checks(mini_repo) == []
    _edit_config(mini_repo, dry_run=False)
    assert run_checks(mini_repo), "futures must still be dry-run"


LEVERAGE_SRC = """class S:
    can_short = True

    def leverage(
        self, pair, current_time, current_rate, proposed_leverage, max_leverage, entry_tag, side, **kw
    ) -> float:
{body}

    def version(self):
        return "1.0.0"
"""


@pytest.mark.parametrize(
    "body, ok",
    [
        ("        return 1.0", True),
        ("        return 1  # 1x", True),
        ("        return 3.0", False),
        ("        return proposed_leverage", False),
        ("        if side == 'short':\n            return 2.0\n        return 1.0", False),
    ],
)
def test_strategy_leverage_must_be_1x(mini_repo, body, ok):
    strategies = mini_repo / "user_data" / "strategies"
    strategies.mkdir()
    (strategies / "S.py").write_text(LEVERAGE_SRC.format(body=body))
    assert (run_checks(mini_repo) == []) is ok


@pytest.mark.parametrize(
    "compose",
    [
        'services:\n  ft:\n    ports:\n      - "8081:8080"\n',
        'services:\n  ft:\n    ports:\n      - "0.0.0.0:8081:8080"\n',
        "services:\n  ft:\n    volumes:\n      - /opt/freqtrade/user_data:/freqtrade/user_data\n",
        "services:\n  ft:\n    volumes:\n      - /var/run/docker.sock:/var/run/docker.sock\n",
    ],
)
def test_compose_violations_detected(mini_repo, compose):
    (mini_repo / "docker-compose.yml").write_text(compose)
    assert run_checks(mini_repo)


def test_localhost_port_allowed(mini_repo):
    (mini_repo / "docker-compose.yml").write_text(
        'services:\n  ft:\n    ports:\n      - "127.0.0.1:8081:8080"\n'
    )
    assert run_checks(mini_repo) == []


HOME_OVERRIDE_TEXT = (
    "services:\n  freqtrade:\n    network_mode: host\n    ports: !reset []\n"
    '    environment:\n      FREQTRADE__API_SERVER__LISTEN_IP_ADDRESS: "127.0.0.1"\n'
)


def test_host_network_refused_outside_home_override(mini_repo):
    (mini_repo / "docker-compose.yml").write_text(HOME_OVERRIDE_TEXT)
    assert run_checks(mini_repo)


def test_home_override_allows_host_network_on_localhost_only(mini_repo):
    home = mini_repo / "deploy" / "home"
    home.mkdir(parents=True)
    (home / "compose.home.yml").write_text(HOME_OVERRIDE_TEXT)
    assert run_checks(mini_repo) == []
    (home / "compose.home.yml").write_text(HOME_OVERRIDE_TEXT.replace("127.0.0.1", "0.0.0.0"))
    assert run_checks(mini_repo)


def test_secret_pattern_detected(mini_repo):
    fake = "AKIA" + "ABCDEFGHIJKLMNOP"  # split so this file itself stays clean
    (mini_repo / "notes.md").write_text(f"key {fake}\n")
    assert run_checks(mini_repo)


def test_env_file_detected(mini_repo):
    (mini_repo / ".env").write_text("X=1\n")
    assert run_checks(mini_repo)


def test_paper_lock_enforced(mini_repo):
    strat = mini_repo / "paper" / "strategies" / "EmaTrendV1.py"
    strat.write_text("class EmaTrendV1: pass\n")
    assert run_checks(mini_repo), "unlocked paper strategy must fail"

    lock_path = mini_repo / "paper" / "PAPER_LOCK.json"
    lock = json.loads(lock_path.read_text())
    lock.update(strategy="EmaTrendV1", sha256=hashlib.sha256(strat.read_bytes()).hexdigest())
    lock_path.write_text(json.dumps(lock))
    assert run_checks(mini_repo) == []

    strat.write_text("class EmaTrendV1: changed = True\n")
    assert run_checks(mini_repo), "modified frozen strategy must fail"


def test_paper_params_locked(mini_repo):
    paper = mini_repo / "paper" / "strategies"
    (paper / "EmaTrendV1.py").write_text("class EmaTrendV1: pass\n")
    (paper / "EmaTrendV1.json").write_text('{"params": {}}\n')
    lock_path = mini_repo / "paper" / "PAPER_LOCK.json"
    lock = json.loads(lock_path.read_text())
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    lock.update(strategy="EmaTrendV1", sha256=sha(paper / "EmaTrendV1.py"))
    lock_path.write_text(json.dumps(lock))
    assert run_checks(mini_repo), "unlocked params file must fail"

    lock["params_sha256"] = sha(paper / "EmaTrendV1.json")
    lock_path.write_text(json.dumps(lock))
    assert run_checks(mini_repo) == []

    (paper / "Other.json").write_text("{}\n")
    assert run_checks(mini_repo), "extra files in paper/strategies must fail"
