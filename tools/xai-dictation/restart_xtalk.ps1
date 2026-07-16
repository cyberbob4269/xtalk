# Restart xTalk (single instance). Prefer source build with latest fixes.
$ErrorActionPreference = "SilentlyContinue"
Get-CimInstance Win32_Process | Where-Object {
  $_.Name -eq "xtalk.exe" -or $_.CommandLine -match "dictation_bar"
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start-Sleep -Seconds 1

$py = "C:\Users\Vera-at-home\projects\vera-home\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $py)) {
  $py = "C:\Users\Vera-at-home\projects\vera-home\.venv\Scripts\python.exe"
}
$bar = "C:\Users\Vera-at-home\projects\vera-home\tools\xai-dictation\dictation_bar.py"
$wd = "C:\Users\Vera-at-home\projects\vera-home"

# Detached — no parent PowerShell that can tear the child down.
Start-Process -FilePath $py -ArgumentList "`"$bar`"" -WorkingDirectory $wd

Start-Sleep -Seconds 2
$alive = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "dictation_bar" })
if ($alive.Count -eq 0) {
  Write-Host "FAILED to start"
  exit 1
}
# Kill non-venv duplicates only
$alive | ForEach-Object {
  if ($_.CommandLine -notmatch "\.venv") {
    Stop-Process -Id $_.ProcessId -Force
    Write-Host "killed duplicate $($_.ProcessId)"
  } else {
    Write-Host "OK pid=$($_.ProcessId)"
  }
}
