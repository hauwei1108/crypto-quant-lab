# Windows side of the crypto forward-bot home host (deploy/home/README.md).
# The Owner's laptop has no administrator rights, so everything here runs as the
# Owner's own account, in a normal PowerShell window:
#   powershell -ExecutionPolicy Bypass -File windows-setup.ps1
# It installs the WSL distribution cql-crypto (Ubuntu 24.04, never the default) and
# wakes it when the Owner logs in to Windows. It leaves the AI Quant Lab
# distribution aiql-paper, the power settings and %USERPROFILE%\.wslconfig (one
# VM shared by every distribution, already 12 GB) as they are. It reads no secret.
#   ... -File windows-setup.ps1 -TaskOnly    # only (re)register the keep-running task
param([switch]$TaskOnly)
$ErrorActionPreference = 'Stop'
$distro = 'cql-crypto'

if (-not $TaskOnly) {
    $wslconfig = Join-Path $env:USERPROFILE '.wslconfig'
    if (-not (Test-Path $wslconfig)) {
        Write-Warning "$wslconfig is missing; the bots need [wsl2] memory=12GB and vmIdleTimeout=-1 (see the AI Quant Lab setup)."
    }

    $existing = (wsl --list --quiet) -replace "`0", '' | Where-Object { $_ -ne '' }
    if ($existing -notcontains $distro) {
        wsl --install Ubuntu-24.04 --name $distro --no-launch
    }
}

# The task holds the distribution open: WSL stops a distribution 15 s after its last
# session ends, and Docker with every bot goes down with it.
# - conhost --headless gives wsl.exe a console that has no window. Until 2026-12-07 the
#   action was "powershell -WindowStyle Hidden": with the default terminal set to "let
#   Windows decide" that console is handed to Windows Terminal and shows up as a minimized
#   window titled ...powershell.exe. Closing the window ended the task (0xC000013A) and
#   stopped every bot; it happened twice that day.
# - Two triggers: at logon, and every 5 minutes. While an instance runs the repeat is
#   ignored (MultipleInstances IgnoreNew), so the repeat only matters after the holder
#   died or the logon start did not last (after the crash reboot of 2026-12-07 the
#   instance started at logon ended 63 s later).
$action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless wsl.exe -d $distro --exec sleep infinity"
$triggers = @(
    (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"),
    (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'cql-crypto keep running' -Action $action -Trigger $triggers -Settings $settings -Force | Out-Null

if ($TaskOnly) {
    Write-Host "Task 'cql-crypto keep running' registered. Start it with: Start-ScheduledTask -TaskName 'cql-crypto keep running'"
} else {
    Write-Host ''
    Write-Host "Next: run 'wsl -d $distro' once and create your Linux user and password when asked."
}
