#!/usr/bin/env python3
"""Repository safety gate (stdlib only). Run by CI and before every research run.

Enforces the non-negotiables from CLAUDE.md:
  * every freqtrade config is dry_run=true, spot or 1x isolated futures, with no
    exchange keys; a strategy that overrides leverage() may only return 1
  * no secrets committed (credential patterns, non-empty password/token fields)
  * docker compose files publish no ports except on 127.0.0.1 and only mount
    paths inside this repo (never /opt/freqtrade, AI Quant Lab, docker.sock)
  * the paper-trading strategy matches paper/PAPER_LOCK.json

Usage: python3 scripts/check_safety.py [repo_root]
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import List

SKIP_DIRS = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules",
    "data", "backtest_results", "hyperopt_results", "logs", "plot",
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
        if re.search(r"network_mode\s*:\s*[\"']?host", stripped):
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


def run_checks(root: Path) -> List[str]:
    root = Path(root).resolve()
    problems: List[str] = []
    for path in iter_files(root):
        rel = str(path.relative_to(root))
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
