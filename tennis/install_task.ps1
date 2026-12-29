# Creates (or removes) one Windows scheduled task for the tennis paper desk. Touches no other task. Paper only: it cannot place a bet.
#   powershell -ExecutionPolicy Bypass -File install_task.ps1            start
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -Remove    stop
param([switch]$Remove, [string]$Python = '')
$ErrorActionPreference = 'Stop'
$name = 'GenesisTennis-Desk'
if ($Remove) { Unregister-ScheduledTask -TaskName $name -Confirm:$false; return }
if (-not $Python) { $Python = (Get-Command pythonw.exe).Source }
$start = (Get-Date).AddMinutes(1)
$trigger = New-ScheduledTaskTrigger -Once -At $start -RepetitionInterval (New-TimeSpan -Minutes 10) -RepetitionDuration (New-TimeSpan -Days 180)
$action = New-ScheduledTaskAction -Execute $Python -Argument ('-B "{0}\desk.py" run 1' -f $PSScriptRoot) -WorkingDirectory $PSScriptRoot
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 100)
$who = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Trigger $trigger -Action $action -Settings $set -Principal $who -Force -Description 'Genesis Tennis (paper only): prices, forecasts, sealed paper bets, settlement' | Out-Null
Get-ScheduledTask -TaskName $name | Select-Object TaskName, State
