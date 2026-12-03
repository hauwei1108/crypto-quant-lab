# Windows side of the crypto forward-bot home host (deploy/home/README.md).
# The Owner's laptop has no administrator rights, so everything here runs as the
# Owner's own account, in a normal PowerShell window:
#   powershell -ExecutionPolicy Bypass -File windows-setup.ps1
# It installs the WSL distribution cql-crypto (Ubuntu 24.04, never the default) and
# wakes it when the Owner logs in to Windows. It leaves the AI Quant Lab
# distribution aiql-paper, the power settings and %USERPROFILE%\.wslconfig (one
# VM shared by every distribution, already 12 GB) as they are. It reads no secret.
$ErrorActionPreference = 'Stop'
$distro = 'cql-crypto'

$wslconfig = Join-Path $env:USERPROFILE '.wslconfig'
if (-not (Test-Path $wslconfig)) {
    Write-Warning "$wslconfig is missing; the bots need [wsl2] memory=12GB and vmIdleTimeout=-1 (see the AI Quant Lab setup)."
}

$existing = (wsl --list --quiet) -replace "`0", '' | Where-Object { $_ -ne '' }
if ($existing -notcontains $distro) {
    wsl --install Ubuntu-24.04 --name $distro --no-launch
}

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -Command wsl.exe -d $distro --exec sleep infinity"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName 'cql-crypto keep running' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null

Write-Host ''
Write-Host "Next: run 'wsl -d $distro' once and create your Linux user and password when asked."
