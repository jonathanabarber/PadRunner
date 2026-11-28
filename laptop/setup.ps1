# PadRunner laptop setup. Right-click this file > Run with PowerShell (once).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Installing the browser helper (one time, ~2 minutes)..."
py -m pip install --upgrade playwright
py -m playwright install chromium
if (-not (Test-Path "$here\token.txt")) {
  $t = Read-Host "Paste your GitHub token (starts with github_pat_)"
  Set-Content -Path "$here\token.txt" -Value $t.Trim() -NoNewline
}
Write-Host "Test run (downloads today's RRC file and uploads it)..."
py "$here\padrunner_sync.py"
$action  = New-ScheduledTaskAction -Execute "py" -Argument "`"$here\padrunner_sync.py`"" -WorkingDirectory $here
$trigger = New-ScheduledTaskTrigger -Daily -At 12:20am
$set     = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "PadRunner RRC update" -Action $action -Trigger $trigger -Settings $set -Force | Out-Null
Write-Host ""
Write-Host "Done. Every night at 12:20 AM the laptop (asleep is OK, plugged in) sends the RRC file to PadRunner."
Write-Host "Log: $here\sync_log.txt"
Read-Host "Press Enter to close"
