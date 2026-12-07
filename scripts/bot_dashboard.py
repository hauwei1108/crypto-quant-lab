#!/usr/bin/env python3
"""Terminal dashboard of the forward (dry-run) bots on this machine. Read-only.

    python scripts/bot_dashboard.py              # one snapshot
    python scripts/bot_dashboard.py --watch      # redraw every 30 s (Ctrl+C to leave)
    python scripts/bot_dashboard.py --watch 10
    python scripts/bot_dashboard.py --json

Standard library only (Python >= 3.9). On Windows (the Owner's laptop) it asks
`wsl.exe -l -v` whether the distribution cql-crypto is running, and only then
runs its own collector inside it (this file is piped to `python3 -`, so nothing
has to be deployed to the host). It never wakes a stopped distribution: a wake
that is followed by the session ending restarts every bot (2026-12-07). On Linux
(inside cql-crypto or on EC2) it reads the repository it is given directly.

What it reads per bot of forward/BOTS.json: GET /api/v1/ping on 127.0.0.1 (no
login), <runtime>/logs/freqtrade.log (start / stop / heartbeat / ERROR lines) and
the trade database (opened read-only). Memory comes from /proc of the freqtrade
processes; the default user cannot tell which process belongs to which bot (no
Docker access), so memory is shown per process, not per bot. It reads no secret:
not api.env, not a process environment. It starts, stops and changes nothing.

A bot is "running" when the API answers and the log has a heartbeat with
state='RUNNING' since the last start that is at most 16 minutes old (the rule of
scripts/live_heartbeat.py). Profit is realized profit of closed trades only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

DISTRO = "cql-crypto"
HOST_REPO = "/opt/crypto-quant-lab/repo"
KEEPALIVE_TASK = "cql-crypto keep running"
HEARTBEAT_MAX_AGE = timedelta(minutes=16)
START_GRACE = timedelta(minutes=3)
RECENT = timedelta(hours=24)

# Windows: child processes get no console window (matters under pythonw, the desktop app). 0 elsewhere.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

LOG_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\S* - (\S+) - (\w+) - (.*)$")
BEAT_STATE = re.compile(r"state='(\w+)'")
MARKS = (" - ERROR - ", " - CRITICAL - ", "Verbosity set to", "SIGINT received", "Bot heartbeat")


# --------------------------------------------------------------------------- collector (on the host)


def parse_ts(text: Optional[str]) -> Optional[datetime]:
    """UTC time of a freqtrade log stamp or an ISO string; None when it is not one."""
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(str(text).strip().replace("T", " ").replace("Z", "+00:00")[:32])
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def iso(ts: Optional[datetime]) -> Optional[str]:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None


def scan_file(path: Path) -> Tuple[Optional[datetime], Optional[datetime], List[Tuple[datetime, str, str]]]:
    """(first stamp, last stamp, events) of one log file; events are (time, kind, text)."""
    first = last = None
    events: List[Tuple[datetime, str, str]] = []
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line[:2] == "20" and line[10:11] == " ":
                last = line[:19]
                if first is None:
                    first = last
            if not any(mark in line for mark in MARKS):
                continue
            m = LOG_LINE.match(line.rstrip("\n"))
            ts = parse_ts(m.group(1)) if m else None
            if ts is None:
                continue
            logger, level, msg = m.group(2), m.group(3), m.group(4)
            if level in ("ERROR", "CRITICAL"):
                events.append((ts, "error", f"{logger}: {msg[:200]}"))
            elif "Verbosity set to" in msg:
                events.append((ts, "start", ""))
            elif "SIGINT received" in msg:
                events.append((ts, "stop", ""))
            elif "Bot heartbeat" in msg:
                state = BEAT_STATE.search(msg)
                events.append((ts, "beat", state.group(1) if state else "?"))
    return parse_ts(first), parse_ts(last), events


def scan_log(log_dir: Path, now: datetime) -> Dict[str, Any]:
    """Last start / stop / heartbeat and the ERROR + CRITICAL counts of a bot's log.

    The rotated freqtrade.log.1 is read too when the current file does not reach back
    24 hours or holds no start line.
    """
    current, rotated = log_dir / "freqtrade.log", log_dir / "freqtrade.log.1"
    if not current.is_file():
        return {"log_error": "no freqtrade.log"}
    try:
        first, last, events = scan_file(current)
        has_start = any(kind == "start" for _, kind, _ in events)
        if rotated.is_file() and (first is None or first > now - RECENT or not has_start):
            old_first, old_last, old_events = scan_file(rotated)
            events = old_events + events
            first, last = old_first or first, last or old_last
    except OSError as exc:
        return {"log_error": str(exc)}

    def newest(kind: str) -> Optional[Tuple[datetime, str]]:
        hits = [(ts, text) for ts, k, text in events if k == kind]
        return hits[-1] if hits else None

    start, stop, beat, error = newest("start"), newest("stop"), newest("beat"), newest("error")
    errors = [ts for ts, kind, _ in events if kind == "error"]
    # time without heartbeats in the last 24 hours (or since the log begins, if that is later)
    edge = max(now - RECENT, first) if first else now - RECENT
    marks = [edge] + [ts for ts, kind, _ in events if kind == "beat" and edge < ts <= now] + [now]
    quiet = sum(((b - a).total_seconds() for a, b in zip(marks, marks[1:]) if b - a > HEARTBEAT_MAX_AGE), 0.0)
    return {
        "last_start": iso(start[0]) if start else None,
        "last_stop": iso(stop[0]) if stop else None,
        "last_line": iso(last),
        "heartbeat": iso(beat[0]) if beat else None,
        "heartbeat_state": beat[1] if beat else None,
        "errors_since_start": sum(1 for ts in errors if ts >= start[0]) if start else None,
        "errors_24h": sum(1 for ts in errors if ts >= now - RECENT),
        "down_24h_minutes": round(quiet / 60),
        "last_error": {"ts": iso(error[0]), "text": error[1]} if error else None,
    }


def read_trades(db: Path) -> Dict[str, Any]:
    """Open / closed trade counts and realized profit; the database is opened read-only."""
    if not db.is_file():
        return {"db_error": "no trade database"}
    try:
        con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
        try:
            closed, profit, last_close = con.execute(
                "SELECT COUNT(*), COALESCE(SUM(close_profit_abs), 0), MAX(close_date) "
                "FROM trades WHERE is_open = 0"
            ).fetchone()
            pairs = [
                r[0] for r in con.execute("SELECT pair FROM trades WHERE is_open = 1 ORDER BY open_date")
            ]
        finally:
            con.close()
    except sqlite3.Error as exc:
        return {"db_error": str(exc)}
    return {
        "open_trades": len(pairs),
        "open_pairs": pairs,
        "closed_trades": int(closed),
        "profit_abs": float(profit),
        "last_close": iso(parse_ts(last_close)),
    }


def ping(port: int) -> bool:
    """True when the bot's API answers /api/v1/ping (the one endpoint without a login)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/ping", timeout=3) as resp:
            return resp.status == 200
    except (OSError, ValueError):
        return False


def bot_processes(proc: Path = Path("/proc")) -> List[int]:
    """Resident memory (MiB) of every `freqtrade trade` process this user can see, smallest first."""
    sizes = []
    for entry in proc.glob("[0-9]*"):
        try:
            argv = (entry / "cmdline").read_bytes().split(b"\x00")
            if not any(a.endswith(b"freqtrade") for a in argv[:3]) or b"trade" not in argv:
                continue
            for line in (entry / "status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    sizes.append(int(line.split()[1]) // 1024)
        except (OSError, ValueError):
            continue
    return sorted(sizes)


def mem_limit_mib(compose: Path) -> Optional[int]:
    try:
        m = re.search(r"^\s*mem_limit:\s*(\d+)m\s*$", compose.read_text(encoding="utf-8"), flags=re.MULTILINE)
    except OSError:
        return None
    return int(m.group(1)) if m else None


def mem_available_mib() -> Optional[int]:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError):
        pass
    return None


def collect(
    repo: Path,
    now: datetime,
    ping_of: Callable[[int], bool] = ping,
    processes_of: Callable[[], List[int]] = bot_processes,
) -> Dict[str, Any]:
    """Everything the dashboard shows, as plain JSON types."""
    registry = json.loads((repo / "forward" / "BOTS.json").read_text(encoding="utf-8"))
    bots = []
    for name, bot in registry.items():
        row: Dict[str, Any] = {
            "name": name,
            "strategy": bot.get("strategy", name),
            "port": bot.get("ui_port"),
        }
        db_file = "tradesv3.forward.sqlite"
        try:
            lock = json.loads((repo / bot["lock"]).read_text(encoding="utf-8"))
            config = json.loads((repo / lock["config"]).read_text(encoding="utf-8"))
            db_file = lock.get("db_file", db_file)
            row.update(
                hypothesis=lock.get("hypothesis"),
                exchange=config.get("exchange", {}).get("name"),
                trading_mode=config.get("trading_mode", "spot"),
                wallet=config.get("dry_run_wallet"),
                stake_currency=config.get("stake_currency"),
                max_open_trades=config.get("max_open_trades"),
                dry_run=config.get("dry_run"),
            )
        except (OSError, ValueError, KeyError) as exc:
            row["config_error"] = str(exc)
        runtime = repo / bot["runtime"]
        started = runtime / "started_at"
        row["forward_started"] = iso(parse_ts(started.read_text())) if started.is_file() else None
        row["ping"] = bool(ping_of(row["port"])) if row["port"] else False
        row["mem_limit_mib"] = mem_limit_mib(repo / bot.get("compose", ""))
        row.update(scan_log(runtime / "logs", now))
        row.update(read_trades(runtime / db_file))
        bots.append(row)
    role = repo.parent / "etc" / "role"
    return {
        "now": iso(now),
        "repo": str(repo),
        "role": role.read_text().strip() if role.is_file() else None,
        "mem_available_mib": mem_available_mib(),
        "process_rss_mib": processes_of(),
        "bots": bots,
    }


# --------------------------------------------------------------------------- status rules


def ago(delta: timedelta) -> str:
    minutes = max(0, int(delta.total_seconds() // 60))
    if minutes < 1:
        return "剛剛"
    if minutes < 120:
        return f"{minutes} 分前"
    if minutes < 48 * 60:
        return f"{minutes / 60:.1f} 時前"
    return f"{minutes // 1440} 天前"


def classify(bot: Dict[str, Any], now: datetime) -> Tuple[str, str, str]:
    """(code, label, reason). code: ok / starting / bad / stopped_recent / stopped."""
    start, stop = parse_ts(bot.get("last_start")), parse_ts(bot.get("last_stop"))
    beat, state = parse_ts(bot.get("heartbeat")), bot.get("heartbeat_state")
    stopped_after_start = bool(stop and (start is None or stop >= start))
    fresh = bool(beat and (start is None or beat >= start))
    starting = bool(start and now - start <= START_GRACE and not stopped_after_start)

    if bot.get("ping"):
        if fresh and state != "RUNNING":
            return "bad", "異常", f"bot 自己回報的狀態是 {state}，不是 RUNNING"
        if fresh and now - beat <= HEARTBEAT_MAX_AGE:
            return "ok", "運作中", ""
        if not fresh and starting:
            return "starting", "啟動中", "API 已回應，還沒有這次啟動後的心跳"
        if fresh:
            return "bad", "異常", f"API 有回應，但最後一次心跳是 {ago(now - beat)}（超過 16 分鐘）"
        return "bad", "異常", "API 有回應，但這次啟動後 log 裡沒有心跳"

    if starting:
        return "starting", "啟動中", "行程剛啟動，API 還沒回應"
    if fresh and not stopped_after_start and state == "RUNNING" and now - beat <= HEARTBEAT_MAX_AGE:
        return "bad", "異常", "log 還有心跳，但 API 不回應"
    when = stop if stopped_after_start else parse_ts(bot.get("last_line"))
    if when is None:
        return "stopped", "停止", "沒有 log 可以判斷什麼時候停的"
    what = "收到停止訊號" if stopped_after_start else "log 最後一行"
    reason = f"{what}在 {local(when, True)}（{ago(now - when)}）"
    return ("stopped_recent" if now - when <= RECENT else "stopped"), "停止", reason


# --------------------------------------------------------------------------- Windows side


def parse_wsl_list(raw: bytes) -> Dict[str, str]:
    """`wsl.exe -l -v` output (UTF-16LE unless WSL_UTF8 is set) -> {distribution: state}."""
    text = raw.replace(b"\x00", b"").decode("utf-8", "replace")
    states = {}
    for line in text.splitlines():
        parts = line.replace("*", " ").split()
        if len(parts) >= 3 and parts[-1].isdigit():
            states[parts[0]] = parts[1]
    return states


def distro_state(distro: str) -> str:
    try:
        raw = subprocess.run(
            ["wsl.exe", "-l", "-v"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=30,
            creationflags=NO_WINDOW,
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unknown ({exc.__class__.__name__})"
    return parse_wsl_list(raw).get(distro, "not installed")


def task_state(task: str) -> str:
    """State of the Windows scheduled task that holds the distribution open."""
    command = f"(Get-ScheduledTask -TaskName '{task}' -ErrorAction Stop).State"
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else "not found"


def collect_in_distro(distro: str, repo: str) -> Dict[str, Any]:
    """Run this file's collector inside a running distribution; the source goes in on stdin."""
    source = Path(__file__).read_bytes()
    out = subprocess.run(
        ["wsl.exe", "-d", distro, "--", "python3", "-", "--collect", "--repo", repo],
        input=source,
        capture_output=True,
        timeout=120,
        creationflags=NO_WINDOW,
    )
    if out.returncode != 0:
        detail = (out.stderr or out.stdout).replace(b"\x00", b"").decode("utf-8", "replace").strip()
        raise RuntimeError(f"collector exited {out.returncode}: {detail[-400:]}")
    return json.loads(out.stdout.decode("utf-8"))


def on_windows() -> bool:
    return os.name == "nt"


def snapshot(args: argparse.Namespace) -> Dict[str, Any]:
    """{"host": ..., "data": collector output or None, "error": text or None}."""
    now = datetime.now(timezone.utc)
    if not on_windows():
        repo = Path(args.repo) if args.repo else Path(__file__).resolve().parents[1]
        return {"host": {"kind": "linux"}, "data": collect(repo, now), "error": None}
    state = distro_state(args.distro)
    host = {"kind": "windows", "distro": args.distro, "distro_state": state, "task": KEEPALIVE_TASK}
    host["task_state"] = task_state(KEEPALIVE_TASK)
    if state != "Running":
        return {"host": host, "data": None, "error": None}
    try:
        return {"host": host, "data": collect_in_distro(args.distro, args.repo or HOST_REPO), "error": None}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        return {"host": host, "data": None, "error": str(exc)}


# --------------------------------------------------------------------------- rendering

COLORS = {"ok": "32", "starting": "33", "bad": "31", "stopped_recent": "31", "stopped": "90", "warn": "33"}


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def pad(text: str, size: int, right: bool = False) -> str:
    fill = " " * max(0, size - width(text))
    return fill + text if right else text + fill


def clip(text: str, size: int) -> str:
    if width(text) <= size:
        return text
    out = ""
    for ch in text:
        if width(out + ch) > size - 3:
            break
        out += ch
    return out + "..."


def paint(text: str, code: Optional[str], color: bool) -> str:
    return f"\x1b[{COLORS[code]}m{text}\x1b[0m" if color and code in COLORS else text


def local(ts: Optional[datetime], year: bool = False) -> str:
    if ts is None:
        return "-"
    return ts.astimezone().strftime("%Y-%m-%d %H:%M" if year else "%m-%d %H:%M")


MODES = {"spot": "現貨", "futures": "永續"}


def statuses(data: Dict[str, Any], now: datetime) -> List[Tuple[str, str, str]]:
    """classify() for every bot, plus one rule that needs the whole picture.

    A freqtrade process takes about 20 s before it writes its first log line. In that
    window a bot looks stopped. When there are at least as many freqtrade processes
    that no bot accounts for as there are bots that stopped within 24 hours, those
    bots are starting. Processes cannot be matched to bots, hence the counting.
    """
    out = [classify(bot, now) for bot in data["bots"]]
    accounted = sum(1 for code, _, _ in out if code in ("ok", "starting", "bad"))
    spare = len(data.get("process_rss_mib") or []) - accounted
    waiting = [i for i, (code, _, _) in enumerate(out) if code == "stopped_recent"]
    if waiting and spare >= len(waiting):
        for i in waiting:
            out[i] = ("starting", "啟動中", "freqtrade 行程已經在跑，還沒寫出啟動紀錄，API 也還沒回應")
    return out


def bot_row(
    bot: Dict[str, Any], status: Tuple[str, str, str], now: datetime
) -> Tuple[List[Tuple[str, Optional[str]]], str, str]:
    """Table cells as (text, colour code) plus the status code and reason of one bot."""
    code, label, reason = status
    last_start = parse_ts(bot.get("last_start"))
    if code == "starting" and not (last_start and now - last_start <= START_GRACE):
        last_start = None  # the start line of this run is not in the log yet
    alive = code in ("ok", "starting", "bad") and last_start is not None
    beat = parse_ts(bot.get("heartbeat"))
    mode = bot.get("trading_mode")
    profit, wallet = bot.get("profit_abs"), bot.get("wallet")
    since_start, day = bot.get("errors_since_start"), bot.get("errors_24h")
    down = None if code == "stopped" else bot.get("down_24h_minutes")
    started = parse_ts(bot.get("forward_started"))
    cells: List[Tuple[str, Optional[str]]] = [
        (str(bot["name"]), None),
        (str(bot.get("port") or "-"), None),
        (
            f"{bot.get('exchange') or '?'} {MODES.get(mode, mode or '?')}",
            None,
        ),
        (label, code),
        (local(last_start) if alive else "-", None),
        (ago(now - beat) if beat else "-", None if code == "ok" else code),
        ("-" if "db_error" in bot else f"{bot['open_trades']}/{bot.get('max_open_trades', '?')}", None),
        ("-" if "db_error" in bot else str(bot["closed_trades"]), None),
        (f"{profit / wallet * 100:+.2f}%" if profit is not None and wallet else "-", None),
        (
            "-" if since_start is None or not alive else str(since_start),
            "warn" if alive and since_start else None,
        ),
        ("-" if day is None else str(day), "warn" if day else None),
        (f"{(now - started).total_seconds() / 86400:.1f}" if started else "-", None),
        ("-" if down is None else f"{down / 60:.1f}h" if down else "0", "warn" if down else None),
    ]
    return cells, code, reason


def memory_line(data: Dict[str, Any], color: bool) -> str:
    """Memory of the freqtrade processes against the compose limit (not attributable per bot)."""
    sizes = data.get("process_rss_mib") or []
    limits = [b["mem_limit_mib"] for b in data["bots"] if b.get("mem_limit_mib")]
    limit = min(limits) if limits else None
    answering = sum(1 for b in data["bots"] if b.get("ping"))
    if not sizes:
        return f"行程  看不到 freqtrade 行程（API 有回應的 bot: {answering} 個）"
    span = f"{sizes[0]} MiB" if sizes[0] == sizes[-1] else f"{sizes[0]} - {sizes[-1]} MiB"
    text = f"行程  freqtrade {len(sizes)} 個（API 有回應的 bot: {answering} 個），每個佔 {span}"
    text += f"，上限 {limit} MiB" if limit else ""
    high = bool(limit and sizes[-1] > 0.85 * limit)
    return paint(text + ("，最大的那個已超過上限的 85%" if high else ""), "warn" if high else None, color)


def build_notes(data: Dict[str, Any], status: List[Tuple[str, str, str]]) -> List[Tuple[str, str]]:
    """(colour code, text) lines under the table: why a bot is not running, read errors, last ERROR."""
    notes = []
    for bot, (code, _, reason) in zip(data["bots"], status):
        if reason:
            notes.append((code, f"{bot['name']}: {reason}"))
        for key, label in (
            ("config_error", "設定讀不到"),
            ("log_error", "log 讀不到"),
            ("db_error", "交易資料庫讀不到"),
        ):
            if bot.get(key):
                notes.append(("warn", f"{bot['name']}: {label}（{bot[key]}）"))
        error = bot.get("last_error")
        if error and bot.get("errors_24h"):
            text = f"{bot['name']}: 最近一筆錯誤 {local(parse_ts(error['ts']))}  {error['text']}"
            notes.append(("warn", text))
        if bot.get("dry_run") is not True and "config_error" not in bot:
            notes.append(("bad", f"{bot['name']}: 設定檔的 dry_run 不是 true"))
    return notes


# "24h" = ERROR lines in the last 24 hours; "停機24h" = hours without a heartbeat in that time
HEADERS = ["Bot", "埠", "交易所", "狀態", "本次啟動", "心跳", "持倉", "已平", "已實現", "錯誤", "24h", "天數"]
HEADERS += ["停機24h"]
RIGHT = {1, 6, 7, 8, 9, 10, 11, 12}


def render(
    snap: Dict[str, Any], color: bool = False, columns: int = 120, now: Optional[datetime] = None
) -> str:
    now = now or datetime.now(timezone.utc)
    host, data = snap["host"], snap["data"]
    lines = [f"crypto-quant-lab forward bot 狀態    {local(now, True)}（本機時間）"]

    if host["kind"] == "windows":
        running = host["distro_state"] == "Running"
        held = host["task_state"] == "Running"
        lines.append(
            f"主機  WSL {host['distro']}: {paint(host['distro_state'], 'ok' if running else 'bad', color)}"
            f"    撐住它的排程工作: {paint(host['task_state'], 'ok' if held else 'warn', color)}"
            + (
                f"    可用記憶體: {data['mem_available_mib']:,} MiB"
                if data and data.get("mem_available_mib")
                else ""
            )
        )
        if not running:
            lines += [
                "",
                paint(f"{host['distro']} 沒在跑，所以每個 bot 都是停的。", "bad", color),
                "這個畫面不會自己叫醒它：叫醒之後如果沒有東西撐住，它會再停一次，bot 就多重開一次。",
                f"要啟動，在 PowerShell 執行：  Start-ScheduledTask -TaskName '{host['task']}'",
            ]
            return "\n".join(lines)
        if not held:
            lines.append(
                paint(
                    f"注意：排程工作沒在跑。現在撐住 {host['distro']} 的是別的視窗，那個視窗一關 bot 就全停。"
                    f"  Start-ScheduledTask -TaskName '{host['task']}'",
                    "warn",
                    color,
                )
            )
    elif data:
        mem = data.get("mem_available_mib")
        lines.append(f"主機  role={data.get('role') or '?'}    可用記憶體: {f'{mem:,} MiB' if mem else '-'}")
    if snap.get("error"):
        return "\n".join(lines + ["", paint(f"讀不到 bot 資料：{snap['error']}", "bad", color)])
    lines.append(memory_line(data, color))

    rows = [bot_row(bot, status, now) for bot, status in zip(data["bots"], statuses(data, now))]
    sizes = [max([width(h)] + [width(r[0][i][0]) for r in rows]) for i, h in enumerate(HEADERS)]
    lines += ["", "  ".join(pad(h, sizes[i], i in RIGHT) for i, h in enumerate(HEADERS))]
    lines.append("  ".join("-" * size for size in sizes))
    for cells, _, _ in rows:
        lines.append(
            "  ".join(
                paint(pad(text, sizes[i], i in RIGHT), code, color) for i, (text, code) in enumerate(cells)
            )
        )

    counts: Dict[str, int] = {}
    for _, code, _ in rows:
        counts[code] = counts.get(code, 0) + 1
    recent = counts.get("stopped_recent", 0)
    summary = [f"運作中 {counts.get('ok', 0)}", f"啟動中 {counts.get('starting', 0)}"]
    summary += [
        f"異常 {counts.get('bad', 0)}",
        f"停止 {recent + counts.get('stopped', 0)}（其中 24 小時內停的 {recent}）",
    ]
    lines += ["", "合計 " + str(len(rows)) + " 個：" + "、".join(summary)]

    notes = build_notes(data, [(code, "", reason) for _, code, reason in rows])
    if notes:
        lines.append("")
        lines += [paint(clip("  " + text, columns), code, color) for code, text in notes]

    lines += [
        "",
        "欄位：錯誤 = 本次啟動後的 ERROR/CRITICAL 行數；24h = 最近 24 小時；已實現 = 已平倉損益 / 起始資金；"
        "天數 = forward 起算至今；停機24h = 最近 24 小時沒有心跳的時數（16 分鐘以內的中斷不算）。",
        "FreqUI：http://localhost:<埠>（只在本機）。全部都是 dry-run。",
    ]
    return "\n".join(lines)


def exit_code(snap: Dict[str, Any], now: Optional[datetime] = None) -> int:
    """0 = nothing to look at, 1 = a bot is abnormal or stopped within 24 hours, 2 = could not read."""
    if snap.get("error"):
        return 2
    if snap["data"] is None:
        return 1
    now = now or datetime.now(timezone.utc)
    codes = {code for code, _, _ in statuses(snap["data"], now)}
    return 1 if codes & {"bad", "stopped_recent"} else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Terminal dashboard of the forward bots on this machine (read-only)."
    )
    ap.add_argument(
        "--watch", nargs="?", type=int, const=30, metavar="SECONDS", help="redraw every N seconds (30)"
    )
    ap.add_argument("--json", action="store_true", help="print the raw snapshot as JSON")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--distro", default=DISTRO, help="WSL distribution that runs the bots (Windows only)")
    ap.add_argument("--repo", help=f"repository on the host (Windows: {HOST_REPO}; Linux: this checkout)")
    ap.add_argument("--collect", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    if args.collect:  # inside the distribution, started by collect_in_distro()
        print(json.dumps(collect(Path(args.repo or HOST_REPO), datetime.now(timezone.utc))))
        return 0

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    color = sys.stdout.isatty() and not args.no_color and not args.json
    if color and on_windows():
        os.system("")  # switches the Windows console to ANSI escape processing

    while True:
        snap = snapshot(args)
        if args.json:
            text = json.dumps(snap, ensure_ascii=False, indent=2)
        else:
            text = render(snap, color, shutil.get_terminal_size((120, 30)).columns)
        if args.watch and not args.json:
            footer = f"\n\n每 {args.watch} 秒更新一次，Ctrl+C 離開。"
            sys.stdout.write("\x1b[2J\x1b[H" + text + footer + "\n")
            sys.stdout.flush()
            try:
                time.sleep(max(5, args.watch))
            except KeyboardInterrupt:
                return exit_code(snap)
            continue
        print(text)
        return exit_code(snap)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
