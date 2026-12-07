"""deploy/home/windows-setup.ps1: how the task that holds cql-crypto open is defined.

Text checks only (the script needs Windows and WSL to run). They pin the two things that
stopped every bot on 2026-12-07: a holder that shows up as a closable terminal window, and
no second start after the holder died.
"""

import re

import bot_dashboard
from conftest import REPO_ROOT

SETUP = (REPO_ROOT / "deploy" / "home" / "windows-setup.ps1").read_text(encoding="utf-8")
CODE = "\n".join(line for line in SETUP.splitlines() if not line.lstrip().startswith("#"))


def test_holder_has_no_window_that_can_be_closed():
    action = re.search(r"New-ScheduledTaskAction -Execute '([^']+)' -Argument \"([^\"]+)\"", CODE)
    assert action, "the keep-running action is not where this test expects it"
    assert action.group(1) == "conhost.exe"
    assert action.group(2) == "--headless wsl.exe -d $distro --exec sleep infinity"
    assert "powershell.exe" not in CODE and "WindowStyle" not in CODE


def test_holder_is_started_again_after_it_died():
    assert "New-ScheduledTaskTrigger -AtLogOn" in CODE
    assert re.search(
        r"New-ScheduledTaskTrigger -Once .*-RepetitionInterval \(New-TimeSpan -Minutes 5\)", CODE
    )
    assert "-MultipleInstances IgnoreNew" in CODE  # the repeat must not stack holders
    assert "-ExecutionTimeLimit 0" in CODE  # Task Scheduler's default would end it after 72 hours


def test_task_name_is_the_one_the_dashboard_starts():
    assert f"-TaskName '{bot_dashboard.KEEPALIVE_TASK}'" in CODE
    assert "$distro = 'cql-crypto'" in CODE and bot_dashboard.DISTRO == "cql-crypto"
