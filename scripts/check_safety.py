#!/usr/bin/env python3
"""Repository safety gate (stdlib only). Run by CI and before every research run.

Enforces the non-negotiables from CLAUDE.md:
  * every freqtrade config is dry_run=true, spot or 1x isolated futures, with no
    exchange keys; a strategy that overrides leverage() may only return 1
  * no secrets committed (credential patterns, non-empty password/token fields)
  * docker compose files publish no ports except on 127.0.0.1, use no host
    network (except the home host override, API on 127.0.0.1 only) and only mount
    paths inside this repo (never /opt/freqtrade, AI Quant Lab, docker.sock)
  * the paper-trading strategy matches paper/PAPER_LOCK.json
  * every forward-test bot in forward/BOTS.json matches its FORWARD_LOCK.json,
    its API (if enabled) is published only on 127.0.0.1:<ui_port> with secrets from an
    EC2-only env file, and it is never marked promotion-eligible
    unless its source research run is PASS

Usage: python3 scripts/check_safety.py [repo_root]
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

SKIP_DIRS = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules",
    "data", "backtest_results", "hyperopt_results", "logs", "plot", "runtime",
}  # fmt: skip
TEXT_SUFFIXES = {".py", ".json", ".yml", ".yaml", ".md", ".sh", ".toml", ".txt", ".cfg", ".ini", ".j2"}

SECRET_PATTERNS = [
    ("AWS access key id", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Telegram bot token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    (
        "inline credential",
        re.compile(
            r"""(?i)["']?(api[_-]?key|api[_-]?secret|secret[_-]?key|password|passwd|"""
            r"""jwt_secret_key|ws_token|token)["']?\s*[:=]\s*["'][A-Za-z0-9+/_\-]{16,}["']"""
        ),
    ),
]

SECRET_CONFIG_FIELDS = {
    ("exchange", "key"), ("exchange", "secret"), ("exchange", "password"), ("exchange", "uid"),
    ("exchange", "walletAddress"), ("exchange", "privateKey"),
    ("api_server", "password"), ("api_server", "jwt_secret_key"), ("api_server", "ws_token"),
    ("telegram", "token"), ("telegram", "chat_id"),
}  # fmt: skip


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        rel_parts = path.relative_to(root).parts
        if any(p in SKIP_DIRS for p in rel_parts[:-1]) or not path.is_file():
            continue
        yield path


def is_freqtrade_config(data) -> bool:
    return isinstance(data, dict) and (isinstance(data.get("exchange"), dict) or "dry_run" in data)


def check_config(rel: str, cfg: dict) -> List[str]:
    problems = []
    if cfg.get("dry_run") is not True:
        problems.append(f"{rel}: dry_run must be true (found {cfg.get('dry_run')!r})")
    mode = cfg.get("trading_mode", "spot")
    if mode == "futures":
        if cfg.get("margin_mode") != "isolated":
            problems.append(f"{rel}: futures configs must use margin_mode 'isolated'")
    elif mode != "spot":
        problems.append(f"{rel}: trading_mode must be 'spot' or 'futures' (found {mode!r})")
    for section, field in SECRET_CONFIG_FIELDS:
        value = (cfg.get(section) or {}).get(field)
        if value not in (None, "", []):
            problems.append(f"{rel}: {section}.{field} must be empty in git (inject via env vars)")
    return problems


LEVERAGE_DEF = re.compile(
    r"^    def leverage\(.*?(?=^    (?:async def|def|@)|^\S|\Z)", re.MULTILINE | re.DOTALL
)
RETURN_STMT = re.compile(r"\breturn\b([^\n#]*)")


def check_strategy_leverage(rel: str, text: str) -> List[str]:
    """Futures research runs at 1x: an overridden leverage() may only `return 1.0`."""
    problems = []
    for body in LEVERAGE_DEF.findall(text):
        returns = [r.strip() for r in RETURN_STMT.findall(body)]
        if not returns or any(r not in ("1", "1.0") for r in returns):
            problems.append(f"{rel}: leverage() must only return 1.0 (no leverage in research)")
    return problems


HOME_OVERRIDE = "deploy/home/compose.home.yml"


def home_override_ok(rel: str, text: str) -> bool:
    """The home host's override (WSL shares one network namespace with AI Quant Lab's
    Docker) may use the host network, only with the API bound to 127.0.0.1."""
    lines = [ln.strip() for ln in text.splitlines()]
    return (
        rel.replace("\\", "/") == HOME_OVERRIDE
        and 'FREQTRADE__API_SERVER__LISTEN_IP_ADDRESS: "127.0.0.1"' in lines
        and "ports: !reset []" in lines
    )


def check_compose(rel: str, text: str) -> List[str]:
    problems = []
    in_ports = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if re.match(r"^ports\s*:", stripped):
            in_ports = True
            continue
        if in_ports:
            if stripped.startswith("-"):
                mapping = stripped.lstrip("- ").strip("\"'")
                if not mapping.startswith("127.0.0.1:"):
                    problems.append(f"{rel}:{lineno}: port '{mapping}' must bind 127.0.0.1 only")
                continue
            if stripped:
                in_ports = False
        m = re.match(r"^-\s*[\"']?(/[^:\"']*)", stripped)
        if m:
            problems.append(f"{rel}:{lineno}: absolute host mount '{m.group(1)}' not allowed")
        if "docker.sock" in stripped:
            problems.append(f"{rel}:{lineno}: docker.sock must never be mounted")
        if re.search(r"network_mode\s*:\s*[\"']?host", stripped) and not home_override_ok(rel, text):
            problems.append(f"{rel}:{lineno}: network_mode host not allowed")
    return problems


def check_paper_lock(root: Path) -> List[str]:
    lock_path = root / "paper" / "PAPER_LOCK.json"
    if not lock_path.is_file():
        return ["paper/PAPER_LOCK.json missing"]
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    paper_dir = root / "paper" / "strategies"
    files = (
        sorted(p for p in paper_dir.iterdir() if p.is_file() and not p.name.startswith("."))
        if paper_dir.is_dir()
        else []
    )
    locked = lock.get("strategy")
    if locked is None:
        return [f"paper/strategies/{p.name} present but PAPER_LOCK has no strategy" for p in files]
    problems = []
    # file -> lock key holding its sha256; the .json (hyperopt params) is optional
    expected = {paper_dir / f"{locked}.py": "sha256", paper_dir / f"{locked}.json": "params_sha256"}
    for p in files:
        if p not in expected:
            problems.append(f"paper/strategies/{p.name} is not part of the locked paper strategy")
    for path, key in expected.items():
        if not path.is_file():
            if key == "sha256" or lock.get(key):
                problems.append(f"locked paper file {path.name} missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != lock.get(key):
            problems.append(
                f"{path.name} sha256 does not match PAPER_LOCK.json {key} (frozen version modified)"
            )
    return problems


def forward_bots(root: Path) -> Dict[str, Dict[str, str]]:
    """Forward-test bots: forward/BOTS.json, or the single original H14 bot."""
    registry = root / "forward" / "BOTS.json"
    if registry.is_file():
        return json.loads(registry.read_text(encoding="utf-8"))
    if (root / "forward" / "FORWARD_LOCK.json").is_file():
        return {"": {"lock": "forward/FORWARD_LOCK.json"}}
    return {}


def check_forward_lock(root: Path) -> List[str]:
    problems = []
    bots = forward_bots(root)
    registered = {b.get("lock") for b in bots.values()}
    for lock_file in sorted((root / "forward").rglob("FORWARD_LOCK.json")) if bots else []:
        rel = lock_file.relative_to(root).as_posix()
        if rel not in registered:
            problems.append(f"{rel} is not registered in forward/BOTS.json")
    ports = [b["ui_port"] for b in bots.values() if "ui_port" in b]
    if len(ports) != len(set(ports)):
        problems.append(f"forward/BOTS.json: ui_port values must be unique ({ports})")
    for name, bot in bots.items():
        problems.extend(check_one_forward_bot(root, name, bot))
    return problems


def check_one_forward_bot(root: Path, name: str, bot: Dict[str, str]) -> List[str]:
    lock_rel = str(bot.get("lock"))
    lock_path = root / lock_rel
    if not lock_path.is_file():
        return [f"forward bot {name}: lock {lock_rel} missing"]
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    problems = []
    # A second bot for the same strategy (e.g. the Bitget experiment) uses its own
    # BOTS.json key and names the strategy explicitly.
    strategy = bot.get("strategy", name)
    if name and lock.get("strategy") != strategy:
        problems.append(f"{lock_rel}: strategy {lock.get('strategy')!r} != BOTS.json strategy {strategy!r}")
    if name:
        compose = root / str(bot.get("compose"))
        text = compose.read_text(encoding="utf-8") if compose.is_file() else ""
        if f'"--strategy", "{strategy}"' not in text or f"name: {bot.get('project')}\n" not in text:
            problems.append(
                f"forward bot {name}: {bot.get('compose')} must run --strategy {strategy} "
                f"as compose project {bot.get('project')}"
            )
        if not str(bot.get("project", "")).startswith("cql-forward") or not str(
            bot.get("runtime", "")
        ).startswith("forward/"):
            problems.append(f"forward bot {name}: project must be cql-forward*, runtime under forward/")
    strategies = (root / str(lock.get("strategy_file"))).parent
    locked = {lock.get("strategy_file"): "sha256", lock.get("config"): "config_sha256"}
    if strategies.is_dir():
        for p in sorted(strategies.iterdir()):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not p.name.startswith(".") and rel not in locked:
                problems.append(f"{rel} is not part of the locked forward-test strategy")
    for rel, key in locked.items():
        path = root / str(rel)
        if not rel or not path.is_file():
            problems.append(f"locked forward-test file {rel} missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != lock.get(key):
            problems.append(f"{rel} sha256 does not match {lock_rel} {key} (frozen version modified)")
    cfg_path = root / str(lock.get("config"))
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        api = cfg.get("api_server") or {}
        if api.get("enabled"):
            problems.extend(check_forward_api(root, name, bot, str(lock.get("config")), api))
    run_json = root / "research" / "runs" / str(lock.get("source_run_id")) / "run.json"
    verdict = json.loads(run_json.read_text(encoding="utf-8")).get("verdict") if run_json.is_file() else None
    if verdict is None:
        problems.append(f"{lock_rel} source_run_id {lock.get('source_run_id')} has no run record")
    elif verdict != lock.get("research_verdict"):
        problems.append(f"{lock_rel} research_verdict {lock.get('research_verdict')!r} != run {verdict!r}")
    if lock.get("promotion_eligible") and verdict != "PASS":
        problems.append(f"{lock_rel} promotion_eligible requires a PASS source run")
    return problems


def check_forward_api(root: Path, name: str, bot: Dict[str, str], cfg_rel: str, api: Dict) -> List[str]:
    """A forward bot's API (FreqUI) may only be reachable on 127.0.0.1:<ui_port>, with secrets from EC2."""
    port = bot.get("ui_port")
    compose = root / str(bot.get("compose"))
    text = compose.read_text(encoding="utf-8") if compose.is_file() else ""
    problems = []
    if not name or not isinstance(port, int):
        problems.append(f"{cfg_rel}: api_server needs a registered bot with ui_port in forward/BOTS.json")
    elif f'"127.0.0.1:{port}:8080"' not in text:
        problems.append(f"{bot.get('compose')}: must publish the API only as 127.0.0.1:{port}:8080")
    if api.get("listen_port") != 8080 or not api.get("username"):
        problems.append(f"{cfg_rel}: api_server must listen on 8080 inside the container and set a username")
    if "- ./forward/runtime/api.env" not in text:
        problems.append(
            f"{bot.get('compose')}: API secrets must come from env_file ./forward/runtime/api.env"
        )
    return problems


def run_checks(root: Path) -> List[str]:
    root = Path(root).resolve()
    problems: List[str] = []
    for path in iter_files(root):
        rel = path.relative_to(root).as_posix()
        name = path.name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            problems.append(f"{rel}: env files must not be committed")
            continue
        if path.suffix not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"{rel}: possible {label}")
        if path.suffix == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                problems.append(f"{rel}: invalid JSON ({e})")
                continue
            if is_freqtrade_config(data):
                problems.extend(check_config(rel, data))
        if path.suffix == ".py" and "strategies" in path.relative_to(root).parts:
            problems.extend(check_strategy_leverage(rel, text))
        if name.startswith(("docker-compose", "compose")) and path.suffix in (".yml", ".yaml"):
            problems.extend(check_compose(rel, text))
    problems.extend(check_paper_lock(root))
    problems.extend(check_forward_lock(root))
    return problems


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    problems = run_checks(root)
    for p in problems:
        print(f"FAIL  {p}")
    print("safety check: " + ("PASS" if not problems else f"FAIL ({len(problems)} problems)"))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
