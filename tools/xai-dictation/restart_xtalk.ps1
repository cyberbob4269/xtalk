# Restart xTalk — single instance only (no post-start "dup kill" race).
$ErrorActionPreference = "SilentlyContinue"
Get-CimInstance Win32_Process | Where-Object {
  $_.Name -eq "xtalk.exe" -or $_.CommandLine -match "dictation_bar"
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep -Seconds 2

$py = "C:\Users\Vera-at-home\projects\vera-home\.venv\Scripts\python.exe"
$bar = "C:\Users\Vera-at-home\projects\vera-home\tools\xai-dictation\dictation_bar.py"
$wd = "C:\Users\Vera-at-home\projects\vera-home"
Start-Process -FilePath $py -ArgumentList "`"$bar`"" -WorkingDirectory $wd
Start-Sleep -Seconds 3
$alive = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "dictation_bar" })
if ($alive.Count -eq 0) { Write-Host "FAILED"; exit 1 }
$alive | ForEach-Object { Write-Host "OK pid=$($_.ProcessId)" }
if ($alive.Count -gt 1) {
  Write-Host "WARNING: multiple copies — leave them; use gear Quit then re-run this script"
}
