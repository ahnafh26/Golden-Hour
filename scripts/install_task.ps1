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
