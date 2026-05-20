$ErrorActionPreference = "Stop"

$baseDir = "<LOCAL_MX_DATA_PATH>"
$pythonExe = "C:\Python314\python.exe"
$scriptPath = Join-Path $baseDir "run_preopen_update.ps1"

if (-not (Test-Path $scriptPath)) {
    throw "Script not found: $scriptPath"
}

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""

$triggerPreAuction = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:15AM
$triggerPreAuction2 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:20AM
$triggerPreopen = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:25AM
$triggerOpen = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:31AM
$triggerFollow = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 9:35AM
$triggerConfirm = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 10:00AM
$triggerAfternoon = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 2:30PM
$triggerLateAfternoon = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 2:45PM
$triggerCloseReview = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 3:05PM

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest

Register-ScheduledTask `
    -TaskName "MX-Chip-Preopen-Update" `
    -Action $action `
    -Trigger $triggerPreAuction, $triggerPreAuction2, $triggerPreopen, $triggerOpen, $triggerFollow, $triggerConfirm, $triggerAfternoon, $triggerLateAfternoon, $triggerCloseReview `
    -Settings $settings `
    -Principal $principal `
    -Description "MX chip monitor auto refresh at 09:15 / 09:20 / 09:25 / 09:31 / 09:35 / 10:00 / 14:30 / 14:45 / 15:05" `
    -Force | Out-Null

Write-Host "Scheduled task registered: MX-Chip-Preopen-Update"
Write-Host "Run time: weekdays 09:15 / 09:20 / 09:25 / 09:31 / 09:35 / 10:00 / 14:30 / 14:45 / 15:05"


