<#
.SYNOPSIS
  Registers "Limen daily refresh" in Windows Task Scheduler.

.DESCRIPTION
  Runs scripts\daily.ps1 every day at the given time (default 21:00) while you
  are logged in. It runs as you, not as a service, because Docker Desktop lives
  in your user session.

  StartWhenAvailable: if the PC was off or asleep at 21:00, the task runs as
  soon as it is back on, so a missed evening is caught up the next time you
  use the laptop.

  Usage (normal PowerShell, no admin needed):
      powershell -ExecutionPolicy Bypass -File scripts\register-daily-task.ps1
      powershell -ExecutionPolicy Bypass -File scripts\register-daily-task.ps1 -At 08:30

  Check it:   Get-ScheduledTask -TaskName "Limen daily refresh" | Get-ScheduledTaskInfo
  Run now:    Start-ScheduledTask -TaskName "Limen daily refresh"
  Remove it:  Unregister-ScheduledTask -TaskName "Limen daily refresh" -Confirm:$false
#>

param([string]$At = "21:00")

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $PSScriptRoot "daily.ps1"

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Script`"" `
    -WorkingDirectory $Repo
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

Register-ScheduledTask `
    -TaskName "Limen daily refresh" `
    -Description "Fetch job boards and load them into the Limen database (scripts\daily.ps1)" `
    -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null

Write-Host "Registered 'Limen daily refresh' to run daily at $At."
Get-ScheduledTask -TaskName "Limen daily refresh" | Get-ScheduledTaskInfo |
    Select-Object LastRunTime, LastTaskResult, NextRunTime | Format-List
