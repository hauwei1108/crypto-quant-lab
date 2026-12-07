#!/usr/bin/env python3
r"""Desktop window of the forward (dry-run) bots on the Owner's laptop: bot_dashboard.py with buttons.

    python scripts\bot_dashboard_app.py --install-shortcut   # once: "crypto-quant-lab bots" on the Desktop
    (then double-click the shortcut; it runs this file with pythonw, so no console window)

Standard library only (tkinter). The window shows what `bot_dashboard.py` prints, redraws
by itself (every 60 s, every 15 s while a bot is starting), and has three actions:

- "立即更新": read again now.
- "啟動 bot": `Start-ScheduledTask 'cql-crypto keep running'`, the Owner's scheduled task
  that holds the WSL distribution open (deploy/home/windows-setup.ps1). Docker then starts
  every bot whose container was left running. Offered only while the distribution is
  stopped or the task is not running. This is the one thing the window changes.
- double-click a bot: open its FreqUI at http://localhost:<port> in the browser.

It has no stop button, reads no secret, and like bot_dashboard.py it never enters a
stopped distribution to read data.
"""

from __future__ import annotations

import argparse
import queue
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_dashboard as bd  # noqa: E402

TITLE = "crypto-quant-lab bots"
REFRESH_SECONDS = 60
FAST_SECONDS = 15
FAST_WINDOW_SECONDS = 180  # after "啟動 bot": the bots need about a minute to answer

BG, PANEL, LINE = "#12151a", "#1b2028", "#2a313c"
TEXT, DIM = "#e3e8ef", "#7f8a9a"
PALETTE = {
    "ok": "#3ecf8e",
    "starting": "#e8b64c",
    "warn": "#e8b64c",
    "bad": "#ff5d62",
    "stopped_recent": "#ff5d62",
    "stopped": DIM,
}
FONT = "Microsoft JhengHei UI"


# --------------------------------------------------------------------------- what the window shows


def view(snap: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    """The snapshot of bot_dashboard.snapshot() as plain values for the widgets."""
    host, data = snap["host"], snap["data"]
    out: Dict[str, Any] = {
        "updated": bd.local(now, True),
        "host": [],
        "process_line": "",
        "message": None,
        "can_start": False,
        "rows": [],
        "notes": [],
        "counts": {"ok": 0, "starting": 0, "bad": 0, "stopped": 0},
    }
    if host["kind"] == "windows":
        running, held = host["distro_state"] == "Running", host["task_state"] == "Running"
        out["host"] = [
            (f"WSL {host['distro']}", host["distro_state"], "ok" if running else "bad"),
            ("撐住它的排程工作", host["task_state"], "ok" if held else "warn"),
        ]
        out["can_start"] = not (running and held)
        if not running:
            out["message"] = (
                "bad",
                f"{host['distro']} 沒在跑，所以每個 bot 都是停的。按右上角的「啟動 bot」。",
            )
        elif not held:
            out["message"] = (
                "warn",
                f"排程工作沒在跑：現在撐住 {host['distro']} 的是別的視窗，那個視窗一關 bot 就全停。"
                "按「啟動 bot」讓排程工作接手。",
            )
    if snap.get("error"):
        out["message"] = ("bad", f"讀不到 bot 資料：{snap['error']}")
    if not data:
        return out

    if data.get("mem_available_mib"):
        out["host"].append(("可用記憶體", f"{data['mem_available_mib']:,} MiB", None))
    out["process_line"] = bd.memory_line(data, False).replace("行程  ", "", 1)
    status = bd.statuses(data, now)
    for bot, state in zip(data["bots"], status):
        cells, code, _ = bd.bot_row(bot, state, now)
        out["rows"].append({"name": bot["name"], "port": bot.get("port"), "code": code, "cells": cells})
        out["counts"]["stopped" if code.startswith("stopped") else code] += 1
    out["notes"] = bd.build_notes(data, status)
    return out


# --------------------------------------------------------------------------- actions


def powershell(command: str) -> Tuple[int, str]:
    out = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=90,
        creationflags=bd.NO_WINDOW,
    )
    return out.returncode, (out.stdout + out.stderr).strip()


def start_keepalive(task: str = bd.KEEPALIVE_TASK) -> Optional[str]:
    """Start the scheduled task that holds the distribution open. None when accepted, else the error."""
    try:
        code, text = powershell(f"Start-ScheduledTask -TaskName '{task}' -ErrorAction Stop")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)
    return None if code == 0 else (text[-300:] or f"powershell exited {code}")


def shortcut_script(pythonw: Path, script: Path) -> str:
    """PowerShell that writes the Desktop shortcut and prints its path."""

    def quoted(value: object) -> str:
        return "'" + str(value).replace("'", "''") + "'"

    return (
        "$desktop = [Environment]::GetFolderPath('Desktop'); "
        f"$path = Join-Path $desktop {quoted(TITLE + '.lnk')}; "
        "$link = (New-Object -ComObject WScript.Shell).CreateShortcut($path); "
        f"$link.TargetPath = {quoted(pythonw)}; "
        f"$link.Arguments = {quoted(chr(34) + str(script) + chr(34))}; "
        f"$link.WorkingDirectory = {quoted(script.parents[1])}; "
        "$link.IconLocation = (Join-Path $env:SystemRoot 'System32\\taskmgr.exe') + ',0'; "
        "$link.Description = 'crypto-quant-lab forward bot status (dry-run)'; "
        "$link.Save(); $path"
    )


def install_shortcut() -> int:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    code, text = powershell(
        shortcut_script(pythonw if pythonw.is_file() else Path(sys.executable), Path(__file__).resolve())
    )
    print(text if text else f"powershell exited {code}")
    return 0 if code == 0 else 1


# --------------------------------------------------------------------------- window


class App:
    def __init__(self, tk: Any, args: argparse.Namespace) -> None:
        self.tk, self.args = tk, args
        self.results: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
        self.busy = False
        self.timer: Optional[str] = None
        self.fast_until = 0.0
        self.notice: Optional[Tuple[str, str]] = None

        root = self.root = tk.Tk()
        root.title(TITLE)
        root.configure(bg=BG)
        root.geometry("1180x600")
        root.minsize(980, 420)

        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(top, text="forward bot 狀態", font=(FONT, 15, "bold"), fg=TEXT, bg=BG).pack(side="left")
        tk.Label(top, text="   全部 dry-run", font=(FONT, 10), fg=DIM, bg=BG).pack(side="left", pady=(5, 0))
        self.start_button = self.button(top, "啟動 bot", self.start, PALETTE["ok"], "#0c1a13")
        self.refresh_button = self.button(top, "立即更新", self.refresh, PANEL, TEXT)
        self.refresh_button.pack(side="right", padx=(8, 0))
        self.updated = tk.Label(top, text="讀取中 ...", font=(FONT, 10), fg=DIM, bg=BG)
        self.updated.pack(side="right", padx=(0, 6))

        self.cards = tk.Frame(root, bg=BG)
        self.cards.pack(fill="x", padx=18, pady=(4, 2))
        self.host = tk.Frame(root, bg=BG)
        self.host.pack(fill="x", padx=18, pady=(4, 0))
        self.message = tk.Label(
            root, text="", font=(FONT, 10, "bold"), fg=TEXT, bg=BG, anchor="w", justify="left"
        )
        self.message.pack(fill="x", padx=18, pady=(6, 0))

        self.table = tk.Frame(root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        self.table.pack(fill="x", padx=18, pady=(8, 8))

        self.notes = tk.Text(
            root, height=7, wrap="none", font=(FONT, 9), fg=DIM, bg=BG, bd=0, highlightthickness=0, padx=2
        )
        self.notes.pack(fill="both", expand=True, padx=18)
        for code, colour in PALETTE.items():
            self.notes.tag_configure(code, foreground=colour)
        self.notes.configure(state="disabled")

        hint = (
            "雙擊一列開啟該 bot 的 FreqUI。錯誤 = 本次啟動後的 ERROR 行數；24h = 最近 24 小時；"
            "已實現 = 已平倉損益 / 起始資金；停機24h = 最近 24 小時沒有心跳的時數。F5 = 立即更新。"
        )
        tk.Label(root, text=hint, font=(FONT, 9), fg=DIM, bg=BG, anchor="w").pack(
            fill="x", padx=18, pady=(4, 10)
        )

        root.bind("<F5>", lambda _event: self.refresh())
        root.after(100, self.refresh)
        root.after(150, self.poll)

    def button(self, parent: Any, text: str, command: Any, bg: str, fg: str) -> Any:
        return self.tk.Button(
            parent,
            text=text,
            command=command,
            font=(FONT, 10, "bold"),
            bg=bg,
            fg=fg,
            activebackground=LINE,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            padx=14,
            pady=5,
            cursor="hand2",
        )

    # ---- work happens off the UI thread; results come back through the queue

    def run(self, job: str) -> None:
        if self.busy:
            return
        self.busy = True
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.updated.configure(text="啟動中 ..." if job == "start" else "讀取中 ...")
        threading.Thread(target=self.work, args=(job,), daemon=True).start()

    def work(self, job: str) -> None:
        try:
            failed = start_keepalive() if job == "start" else None
            if job == "start" and not failed:
                time.sleep(5)  # the task needs a moment before the distribution reports Running
            self.results.put(("done", (job, failed, bd.snapshot(self.args))))
        except Exception as exc:  # shown in the window; under pythonw there is no console
            self.results.put(("error", f"{exc.__class__.__name__}: {exc}"))

    def refresh(self) -> None:
        self.run("refresh")

    def start(self) -> None:
        self.run("start")

    def poll(self) -> None:
        try:
            kind, payload = self.results.get_nowait()
        except queue.Empty:
            self.root.after(150, self.poll)
            return
        self.busy = False
        now = datetime.now(timezone.utc)
        seconds = REFRESH_SECONDS
        if kind == "error":
            self.message.configure(text=f"更新失敗：{payload}", fg=PALETTE["bad"])
            self.updated.configure(text="更新失敗")
        else:
            job, failed, snap = payload
            shown = view(snap, now)
            if job == "start" and failed:
                self.notice = ("bad", f"啟動失敗：{failed}")
            elif job == "start":
                self.fast_until = now.timestamp() + FAST_WINDOW_SECONDS
                self.notice = ("ok", "已啟動排程工作，bot 大約 1 分鐘後開始回應。")
            elif self.notice and (shown["counts"]["ok"] or now.timestamp() > self.fast_until):
                self.notice = None  # the bots answer, or the wait is over: show the real state
            self.draw(shown)
            if shown["counts"]["starting"] or now.timestamp() < self.fast_until:
                seconds = FAST_SECONDS
        self.timer = self.root.after(seconds * 1000, self.refresh)
        self.root.after(150, self.poll)

    # ---- drawing

    def draw(self, shown: Dict[str, Any]) -> None:
        tk = self.tk
        self.updated.configure(text=f"更新於 {shown['updated']}")
        if shown["can_start"]:
            self.start_button.pack(side="right", padx=(8, 0))
        else:
            self.start_button.pack_forget()

        for frame in (self.cards, self.host, self.table):
            for child in frame.winfo_children():
                child.destroy()

        counts = shown["counts"]
        for label, key, code in (
            ("運作中", "ok", "ok"),
            ("啟動中", "starting", "starting"),
            ("異常", "bad", "bad"),
            ("停止", "stopped", "stopped"),
        ):
            card = tk.Frame(self.cards, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
            card.pack(side="left", padx=(0, 10))
            colour = PALETTE[code] if counts[key] else DIM
            tk.Label(card, text=str(counts[key]), font=(FONT, 20, "bold"), fg=colour, bg=PANEL, width=3).pack(
                side="left", padx=(8, 0), pady=6
            )
            tk.Label(card, text=label, font=(FONT, 10), fg=TEXT if counts[key] else DIM, bg=PANEL).pack(
                side="left", padx=(0, 16)
            )

        for label, value, code in shown["host"]:
            tk.Label(self.host, text=label, font=(FONT, 9), fg=DIM, bg=BG).pack(side="left")
            tk.Label(
                self.host, text=f" {value}", font=(FONT, 9, "bold"), fg=PALETTE.get(code, TEXT), bg=BG
            ).pack(side="left", padx=(0, 18))
        if shown["process_line"]:
            warn = "85%" in shown["process_line"]
            tk.Label(
                self.host,
                text=shown["process_line"],
                font=(FONT, 9),
                fg=PALETTE["warn"] if warn else DIM,
                bg=BG,
            ).pack(side="left")

        code, text = self.notice or shown["message"] or (None, "")
        self.message.configure(text=text, fg=PALETTE.get(code, TEXT))

        self.draw_table(shown["rows"])

        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        for code, text in shown["notes"]:
            self.notes.insert("end", text + "\n", code if code in PALETTE else ())
        self.notes.configure(state="disabled")

    def draw_table(self, rows: List[Dict[str, Any]]) -> None:
        tk = self.tk
        for column, header in enumerate(bd.HEADERS):
            self.table.grid_columnconfigure(column, weight=3 if column == 0 else 1)
            tk.Label(
                self.table,
                text=header,
                font=(FONT, 9),
                fg=DIM,
                bg=PANEL,
                anchor="e" if column in bd.RIGHT else "w",
                padx=10,
                pady=7,
            ).grid(row=0, column=column, sticky="nsew")
        tk.Frame(self.table, bg=LINE, height=1).grid(row=1, column=0, columnspan=len(bd.HEADERS), sticky="ew")
        for index, row in enumerate(rows):
            base = DIM if row["code"] == "stopped" else TEXT
            for column, (text, code) in enumerate(row["cells"]):
                status = column == 3
                cell = tk.Label(
                    self.table,
                    text=("●  " + text) if status else text,
                    font=(FONT, 10, "bold") if status or column == 0 else (FONT, 10),
                    fg=PALETTE.get(code, base),
                    bg=PANEL,
                    anchor="e" if column in bd.RIGHT else "w",
                    padx=10,
                    pady=6,
                    cursor="hand2",
                )
                cell.grid(row=index + 2, column=column, sticky="nsew")
                cell.bind("<Double-Button-1>", lambda _event, port=row["port"]: self.open_ui(port))

    def open_ui(self, port: Optional[int]) -> None:
        if port:
            webbrowser.open(f"http://localhost:{port}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Desktop window of the forward bots (Windows).")
    ap.add_argument(
        "--install-shortcut", action="store_true", help="put a shortcut to this window on the Desktop"
    )
    ap.add_argument("--distro", default=bd.DISTRO)
    ap.add_argument("--repo", default=None, help=f"repository on the host (default {bd.HOST_REPO})")
    args = ap.parse_args(argv)
    if args.install_shortcut:
        return install_shortcut()

    import tkinter as tk

    try:  # sharp text on scaled displays
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    App(tk, args).root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
