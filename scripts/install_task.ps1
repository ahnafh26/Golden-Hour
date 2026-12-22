# Registers a Windows scheduled task that runs the live collector every 3 minutes.
# It exits instantly outside sunset windows, so the cost is negligible.
#   powershell -ExecutionPolicy Bypass -File scripts\install_task.ps1
param(
    [string]$Python = "$env:USERPROFILE\golden-hour-data\.venv\Scripts\pythonw.exe"
)
$script = Join-Path $PSScriptRoot "collect_once.py"
$action = New-ScheduledTaskAction -Execute $Python -Argument "`"$script`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 3)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "GoldenHourCollect" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Golden Hour: save webcam frames around sunset" -Force | Out-Null
Write-Host "Installed GoldenHourCollect (every 3 min)."

# Daily pipeline: new archive frames, forecasts, labels, retrain, predict (10:47 local)
$daily = Join-Path $PSScriptRoot "daily.py"
$action2 = New-ScheduledTaskAction -Execute $Python -Argument "`"$daily`""
$trigger2 = New-ScheduledTaskTrigger -Daily -At "10:47"
$settings2 = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "GoldenHourDaily" -Action $action2 -Trigger $trigger2 -Settings $settings2 `
    -Description "Golden Hour: daily data refresh, retrain and forecast" -Force | Out-Null
Write-Host "Installed GoldenHourDaily (10:47 every day)."
