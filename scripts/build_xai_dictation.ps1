#Requires -Version 5.1
<#
.SYNOPSIS
  Build xTalk (Talk to Your Computer) standalone exe + optional Inno Setup installer.

.DESCRIPTION
  1) PyInstaller one-file windowed app to dist/xai-dictation/app/xtalk.exe
  2) Optionally Authenticode-sign xtalk.exe when signing env vars are set
  3) If ISCC (Inno Setup) is on PATH, compile xTalk-Setup.exe (signed when configured)
  4) Optionally post-sign xTalk-Setup.exe

  Signing is OPTIONAL. Without cert env vars, builds work as unsigned (SmartScreen
  "Unknown publisher" expected). See docs/xai-dictation/SMARTSCREEN.md

  Env (any one of Subject / Thumbprint / PFX enables signing):
    XTALK_SIGNTOOL              — signtool.exe path (else Windows Kits discovery)
    XTALK_SIGN_SUBJECT          — /n "Company Name" (e.g. Netwrx Solutions Limited)
    XTALK_SIGN_CERT_THUMBPRINT  — /sha1 <thumbprint> (USB token / store cert)
    XTALK_SIGN_PFX              — path to .pfx (if CA allows file-based export)
    XTALK_SIGN_PFX_PASSWORD     — PFX password (prefer secret store; not committed)
    XTALK_SIGN_TIMESTAMP_URL    — default http://timestamp.digicert.com

.PARAMETER SkipInno
  Only build the PyInstaller exe.

.PARAMETER SkipSign
  Force unsigned even if signing env vars are set.

.PARAMETER Python
  Python executable (default: py -3.12 or python).
#>
param(
  [switch]$SkipInno,
  [switch]$SkipSign,
  [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function Resolve-Python {
  if ($Python -and (Get-Command $Python -ErrorAction SilentlyContinue)) { return $Python }
  foreach ($c in @("py -3.12", "py -3", "python")) {
    try {
      $parts = $c -split " ", 2
      if ($parts.Count -eq 1) {
        & $parts[0] -c "import sys; print(sys.executable)" | Out-Null
        if ($LASTEXITCODE -eq 0) { return $parts[0] }
      } else {
        & $parts[0] $parts[1] -c "import sys; print(sys.executable)" | Out-Null
        if ($LASTEXITCODE -eq 0) { return $c }
      }
    } catch {}
  }
  throw "Python not found. Pass -Python path."
}

function Find-SignTool {
  if ($env:XTALK_SIGNTOOL -and (Test-Path $env:XTALK_SIGNTOOL)) {
    return $env:XTALK_SIGNTOOL
  }
  $cmd = Get-Command "signtool.exe" -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  $kitsRoot = "${env:ProgramFiles(x86)}\Windows Kits\10\bin"
  if (Test-Path $kitsRoot) {
    $found = Get-ChildItem -Path $kitsRoot -Filter "signtool.exe" -Recurse -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -match '\\x64\\signtool\.exe$' } |
      Sort-Object FullName -Descending |
      Select-Object -First 1
    if ($found) { return $found.FullName }
  }
  return $null
}

function Test-SigningConfigured {
  if ($SkipSign) { return $false }
  return [bool](
    $env:XTALK_SIGN_SUBJECT -or
    $env:XTALK_SIGN_CERT_THUMBPRINT -or
    $env:XTALK_SIGN_PFX
  )
}

function Get-SignToolArgs {
  param([Parameter(Mandatory)][string]$FilePath)
  $ts = if ($env:XTALK_SIGN_TIMESTAMP_URL) { $env:XTALK_SIGN_TIMESTAMP_URL } else { "http://timestamp.digicert.com" }
  $args = @("sign", "/fd", "sha256", "/td", "sha256", "/tr", $ts)
  if ($env:XTALK_SIGN_PFX) {
    if (-not (Test-Path $env:XTALK_SIGN_PFX)) {
      throw "XTALK_SIGN_PFX not found: $($env:XTALK_SIGN_PFX)"
    }
    $args += @("/f", $env:XTALK_SIGN_PFX)
    if ($env:XTALK_SIGN_PFX_PASSWORD) {
      $args += @("/p", $env:XTALK_SIGN_PFX_PASSWORD)
    }
  } elseif ($env:XTALK_SIGN_CERT_THUMBPRINT) {
    $thumb = ($env:XTALK_SIGN_CERT_THUMBPRINT -replace '\s', '')
    $args += @("/sha1", $thumb)
  } elseif ($env:XTALK_SIGN_SUBJECT) {
    $args += @("/n", $env:XTALK_SIGN_SUBJECT)
  } else {
    $args += "/a"
  }
  $args += $FilePath
  return $args
}

function Invoke-AuthenticodeSign {
  param([Parameter(Mandatory)][string]$FilePath)
  if (-not (Test-SigningConfigured)) {
    Write-Host "Signing skipped (no XTALK_SIGN_* env, or -SkipSign)."
    return $false
  }
  $tool = Find-SignTool
  if (-not $tool) {
    Write-Warning "Signing env set but signtool.exe not found. Install Windows SDK, or set XTALK_SIGNTOOL. Leaving unsigned."
    return $false
  }
  if (-not (Test-Path $FilePath)) { throw "Cannot sign missing file: $FilePath" }
  Write-Host "Signing: $FilePath"
  $signArgs = Get-SignToolArgs -FilePath $FilePath
  & $tool @signArgs
  if ($LASTEXITCODE -ne 0) { throw "signtool failed for $FilePath (exit $LASTEXITCODE)" }
  Write-Host "Signed OK: $FilePath"
  return $true
}

function Get-InnoSignToolDefine {
  <#
    Returns ISCC /Sxtalksign=... string when signing is configured, else $null.
    Inno replaces $f with the file path to sign.
  #>
  if (-not (Test-SigningConfigured)) { return $null }
  $tool = Find-SignTool
  if (-not $tool) { return $null }
  $ts = if ($env:XTALK_SIGN_TIMESTAMP_URL) { $env:XTALK_SIGN_TIMESTAMP_URL } else { "http://timestamp.digicert.com" }
  $parts = @("`"$tool`"", "sign", "/fd", "sha256", "/td", "sha256", "/tr", "`"$ts`"")
  if ($env:XTALK_SIGN_PFX) {
    $parts += @("/f", "`"$($env:XTALK_SIGN_PFX)`"")
    if ($env:XTALK_SIGN_PFX_PASSWORD) {
      $parts += @("/p", "`"$($env:XTALK_SIGN_PFX_PASSWORD)`"")
    }
  } elseif ($env:XTALK_SIGN_CERT_THUMBPRINT) {
    $thumb = ($env:XTALK_SIGN_CERT_THUMBPRINT -replace '\s', '')
    $parts += @("/sha1", $thumb)
  } elseif ($env:XTALK_SIGN_SUBJECT) {
    $parts += @("/n", "`"$($env:XTALK_SIGN_SUBJECT)`"")
  } else {
    $parts += "/a"
  }
  $parts += "`$f"
  return ("/Sxtalksign=" + ($parts -join " "))
}

$PyCmd = Resolve-Python
Write-Host "Using Python: $PyCmd"

$OutDir = Join-Path $Root "dist\xai-dictation"
$AppDir = Join-Path $OutDir "app"
New-Item -ItemType Directory -Force -Path $AppDir | Out-Null

Write-Host "Installing build deps (pyinstaller + runtime)..."

# Prefer venv if present
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (Test-Path $VenvPy) {
  $PyExe = $VenvPy
} else {
  if ($PyCmd -match "^py ") {
    $ver = ($PyCmd -split " ", 2)[1]
    $PyExe = (& py $ver -c "import sys; print(sys.executable)").Trim()
  } else {
    $PyExe = (& $PyCmd -c "import sys; print(sys.executable)").Trim()
  }
}

& $PyExe -m pip install -q --upgrade pip
& $PyExe -m pip install -q pyinstaller
& $PyExe -m pip install -q -r (Join-Path $Root "tools\xai-dictation\requirements.txt")

$Spec = Join-Path $Root "tools\xai-dictation\packaging\xai_dictation.spec"
$Work = Join-Path $OutDir "build"
New-Item -ItemType Directory -Force -Path $Work | Out-Null

Write-Host "PyInstaller (xtalk.exe)..."
& $PyExe -m PyInstaller --noconfirm --clean --distpath $AppDir --workpath $Work $Spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$Exe = Join-Path $AppDir "xtalk.exe"
if (-not (Test-Path $Exe)) {
  $alt = Get-ChildItem -Path $AppDir -Filter "xtalk.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($alt) { $Exe = $alt.FullName }
}
if (-not (Test-Path $Exe)) { throw "Missing $Exe after build" }

Write-Host "Built: $Exe"
[void](Invoke-AuthenticodeSign -FilePath $Exe)

if ($SkipInno) {
  Write-Host "SkipInno set - done."
  exit 0
}

$Iscc = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
if (-not $Iscc) {
  $candidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
  )
  foreach ($c in $candidates) {
    if (Test-Path $c) { $Iscc = Get-Item $c; break }
  }
}

if (-not $Iscc) {
  Write-Warning "Inno Setup (ISCC) not found. Install from https://jrsoftware.org/isinfo.php then re-run."
  Write-Host "You can still ship/test the exe: $Exe"
  exit 0
}

$Iss = Join-Path $Root "tools\xai-dictation\packaging\xai-dictation.iss"
$IsccArgs = @($Iss)
$signDefine = Get-InnoSignToolDefine
$innoSigned = $false
if ($signDefine) {
  Write-Host "Inno Setup with SignTool (xtalksign)..."
  $IsccArgs = @("/DSIGNING", $signDefine) + $IsccArgs
  $innoSigned = $true
} else {
  Write-Host "Inno Setup (unsigned xTalk-Setup.exe)..."
}
& $Iscc.FullName @IsccArgs
if ($LASTEXITCODE -ne 0) { throw "ISCC failed" }

$Setup = Join-Path $OutDir "xTalk-Setup.exe"
if (-not (Test-Path $Setup)) { throw "Missing installer: $Setup" }
# Only post-sign if Inno did not already SignTool the Setup.exe
if (-not $innoSigned) {
  [void](Invoke-AuthenticodeSign -FilePath $Setup)
}
Write-Host "Installer: $Setup"
if (-not (Test-SigningConfigured)) {
  Write-Host "Note: unsigned build - Windows SmartScreen will show Unknown publisher. See docs/xai-dictation/SMARTSCREEN.md"
}
