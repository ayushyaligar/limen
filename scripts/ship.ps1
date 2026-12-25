<#
.SYNOPSIS
  One command after a code change: install, test, refresh data, score, commit, push.

.DESCRIPTION
  From the repo root:
      powershell -ExecutionPolicy Bypass -File scripts\ship.ps1 "commit message"

  Stops at the first failure and commits nothing in that case. Everything is
  also written to logs\ship-latest.log.

  Note: keep this file ASCII-only (see daily.ps1).
#>

param([Parameter(Mandatory = $true)][string]$Message)

$ErrorActionPreference = "Continue"
$Repo = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Repo "apps\api\.venv\Scripts\python.exe"
$Log = Join-Path $Repo "logs\ship-latest.log"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Content -Path $Log -Value "ship: $Message" -Encoding UTF8

function Step([string]$Name, [string]$Folder, [string]$Exe, [string[]]$Arguments, [int[]]$Allowed = @(0)) {
    Write-Host ""
    Write-Host "=== $Name" -ForegroundColor Cyan
    Add-Content -Path $Log -Value "=== $Name" -Encoding UTF8
    Push-Location (Join-Path $Repo $Folder)
    & $Exe @Arguments 2>&1 | ForEach-Object {
        Write-Host "$_"
        Add-Content -Path $Log -Value "$_" -Encoding UTF8
    }
    $code = $LASTEXITCODE
    Pop-Location
    Add-Content -Path $Log -Value "exit $code" -Encoding UTF8
    if ($Allowed -notcontains $code) {
        Write-Host "STOPPED at '$Name' (exit $code). Nothing was committed." -ForegroundColor Red
        exit 1
    }
}

Step "Install" "." $Python @("-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "apps\api\requirements-dev.txt")
Step "Tests" "." $Python @("-m", "pytest", "pipelines", "db", "ml", "-q")
Step "API tests" "apps\api" $Python @("-m", "pytest", "-q")
Step "Web check" "apps\web" "npm.cmd" @("run", "lint")
Step "Migrate" "." $Python @("db\migrate.py")
Step "PPP factors" "." $Python @("-m", "pipelines.ppp")
Step "Daily refresh" "." "powershell.exe" @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "scripts\daily.ps1") @(0, 1)    # 1 = a few boards failed, the rest are in
Step "Score the models" "." $Python @("-m", "ml.training.evaluate")
Step "Commit" "." "git" @("add", "-A")
Step "Commit message" "." "git" @("commit", "-m", $Message)
Step "Push" "." "git" @("push")
Write-Host ""
Write-Host "Shipped." -ForegroundColor Green
Add-Content -Path $Log -Value "SHIPPED" -Encoding UTF8
