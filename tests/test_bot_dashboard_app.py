"""bot_dashboard_app.py: what the window shows and the shortcut it installs (no window is opened here)."""

from pathlib import Path

import bot_dashboard_app as app
from test_bot_dashboard import NOW, ago, beat, collect, error, make_repo, start, windows_host


def test_view_of_running_bots_has_rows_counts_and_no_start_button(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + error(ago(hours=3)) + beat(ago(minutes=4)))
    shown = app.view({"host": windows_host(), "data": collect(repo), "error": None}, NOW)
    assert shown["counts"] == {"ok": 1, "starting": 0, "bad": 0, "stopped": 0}
    assert shown["can_start"] is False and shown["message"] is None
    row = shown["rows"][0]
    assert (row["name"], row["port"], row["code"]) == ("TsMomentumV3", 8082, "ok")
    assert len(row["cells"]) == len(app.bd.HEADERS)
    assert ("WSL cql-crypto", "Running", "ok") in shown["host"]
    assert shown["process_line"].startswith("freqtrade 1 個")
    assert any("最近一筆錯誤" in text for _, text in shown["notes"])


def test_view_of_a_stopped_distribution_offers_start_and_reads_nothing():
    shown = app.view({"host": windows_host("Stopped", "Ready"), "data": None, "error": None}, NOW)
    assert shown["can_start"] is True and shown["rows"] == []
    assert shown["message"][0] == "bad" and "啟動 bot" in shown["message"][1]


def test_view_offers_start_when_nothing_holds_the_distribution_open(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=4)) + beat(ago(minutes=4)))
    shown = app.view({"host": windows_host("Running", "Ready"), "data": collect(repo), "error": None}, NOW)
    assert shown["can_start"] is True and shown["message"][0] == "warn"
    assert shown["counts"]["ok"] == 1


def test_view_counts_both_kinds_of_stopped_together(tmp_path):
    repo = make_repo(tmp_path, start(ago(hours=6)) + beat(ago(hours=3)))
    shown = app.view(
        {"host": windows_host(), "data": collect(repo, ping=False, processes=()), "error": None}, NOW
    )
    assert shown["rows"][0]["code"] == "stopped_recent" and shown["counts"]["stopped"] == 1


def test_view_shows_a_collector_error():
    shown = app.view({"host": windows_host(), "data": None, "error": "collector exited 1"}, NOW)
    assert shown["message"] == ("bad", "讀不到 bot 資料：collector exited 1")


def test_start_action_starts_only_the_keep_running_task(monkeypatch):
    seen = []
    monkeypatch.setattr(app, "powershell", lambda command: (seen.append(command), (0, ""))[1])
    assert app.start_keepalive() is None
    assert seen == ["Start-ScheduledTask -TaskName 'cql-crypto keep running' -ErrorAction Stop"]
    monkeypatch.setattr(app, "powershell", lambda command: (1, "The system cannot find the file specified."))
    assert "cannot find" in app.start_keepalive()


def test_shortcut_runs_this_file_without_a_console_and_quotes_paths():
    script = Path("C:/it's here/repo/scripts/bot_dashboard_app.py")
    text = app.shortcut_script(Path("C:/py/pythonw.exe"), script)
    assert "GetFolderPath('Desktop')" in text and "crypto-quant-lab bots.lnk" in text
    assert f"$link.TargetPath = '{Path('C:/py/pythonw.exe')}'" in text
    assert "it''s here" in text  # a quote in a path cannot end the PowerShell string
    assert f'"{script}"'.replace("'", "''") in text
