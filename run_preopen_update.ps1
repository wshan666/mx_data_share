$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"

$baseDir = "<LOCAL_MX_DATA_PATH>"
Set-Location $baseDir

$now = Get-Date
$hhmm = $now.ToString("HH:mm")
$session = "manual_intraday"
$skipAlert = $true

if ($hhmm -ge "09:10" -and $hhmm -lt "09:20") {
    $session = "preopen_0915"
    $skipAlert = $true
} elseif ($hhmm -ge "09:20" -and $hhmm -lt "09:25") {
    $session = "preopen_0920"
    $skipAlert = $true
} elseif ($hhmm -ge "09:25" -and $hhmm -lt "09:30") {
    $session = "preopen_0925"
    $skipAlert = $true
} elseif ($hhmm -ge "09:30" -and $hhmm -lt "09:40") {
    $session = "open_0931"
    $skipAlert = $false
} elseif ($hhmm -ge "09:40" -and $hhmm -lt "09:50") {
    $session = "open_0935"
    $skipAlert = $false
} elseif ($hhmm -ge "09:55" -and $hhmm -lt "10:10") {
    $session = "open_1000"
    $skipAlert = $false
} elseif ($hhmm -ge "14:25" -and $hhmm -lt "14:40") {
    $session = "pm_1430"
    $skipAlert = $true
} elseif ($hhmm -ge "14:40" -and $hhmm -lt "14:55") {
    $session = "pm_1445"
    $skipAlert = $true
} elseif ($hhmm -ge "15:00" -and $hhmm -lt "15:15") {
    $session = "close_1505"
    $skipAlert = $true
}

$args = @("daily_update.py", "--force-today", "--session", $session)
if ($skipAlert) {
    $args += "--skip-alert"
}

Write-Host "[$session] start $($now.ToString('yyyy-MM-dd HH:mm:ss'))"
python @args
Write-Host "[$session] done  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"


