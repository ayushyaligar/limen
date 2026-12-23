<#
.SYNOPSIS
  Limen daily refresh: fetch today's job boards, then load them into Postgres.

.DESCRIPTION
  Run by Windows Task Scheduler (see register-daily-task.ps1), or by hand from
  anywhere:
      powershell -ExecutionPolicy Bypass -File scripts\daily.ps1

  Steps: make sure Docker and the limen-db container are up, run the fetch,
  apply any new database migrations, then load. Everything is written to logs\daily-YYYY-MM-DD.log.

  Exit codes: 0 = all good, 1 = done but some boards failed to fetch,
  2 = nothing loaded (Docker, database or loader problem).

  Note: keep this file ASCII-only. Windows PowerShell 5.1 misreads UTF-8
  characters (like em dashes) in scripts saved without a BOM.
#>

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Repo "apps\api\.venv\Scripts\python.exe"
$LogDir = Join-Path $Repo "logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null
$Log = Join-Path $LogDir ("daily-{0}.log" -f (Get-Date -Format "yyyy-MM-dd"))

# Python output in UTF-8, so company names with accents don't break the log.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
# Print each line as it happens. When output goes to a pipe (as here) rather
# than a terminal, Python otherwise buffers it and shows everything at the end.
$env:PYTHONUNBUFFERED = "1"

function Write-Log([string]$Message) {
    $line = "{0}  {1}" -f (Get-Date -Format "HH:mm:ss"), $Message
    Add-Content -Path $Log -Value $line -Encoding UTF8
    Write-Host $line
}

# Run a native command, send its output to the log, return its exit code.
# ErrorActionPreference is relaxed here because PowerShell 5.1 turns anything a
# program writes to stderr (even a harmless warning) into a terminating error.
function Invoke-Logged([string]$Exe, [string[]]$Arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $Exe @Arguments 2>&1 | ForEach-Object { Write-Log "    $_" }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previous
    return $code
}

# Is the Docker engine answering? `docker info` can hang (not fail) while
# Docker Desktop is half-started or the laptop is waking up, so it gets
# 20 seconds and is then treated as "not running".
function Test-Docker {
    $out = [System.IO.Path]::GetTempFileName()
    $err = [System.IO.Path]::GetTempFileName()
    try {
        $p = Start-Process -FilePath "docker" -ArgumentList "info" -NoNewWindow -PassThru `
            -RedirectStandardOutput $out -RedirectStandardError $err
        if (-not $p.WaitForExit(20000)) {
            $p.Kill()
            Write-Log "docker info timed out after 20 s"
            return $false
        }
        return ($p.ExitCode -eq 0)
    } catch {
        return $false
    } finally {
        Remove-Item $out, $err -ErrorAction SilentlyContinue
    }
}

function Start-DockerIfNeeded {
    if (Test-Docker) { return }
    $desktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $desktop)) { throw "Docker is not running and Docker Desktop was not found at $desktop" }
    Write-Log "Docker is not running; starting Docker Desktop"
    Start-Process $desktop
    for ($i = 0; $i -lt 36; $i++) {        # up to 3 minutes
        Start-Sleep -Seconds 5
        if (Test-Docker) { Write-Log "Docker is up"; return }
    }
    throw "Docker did not start within 3 minutes"
}

function Wait-Database {
    Push-Location $Repo
    try {
        if ((Invoke-Logged "docker" @("compose", "up", "-d", "db")) -ne 0) { throw "docker compose up failed" }
    } finally { Pop-Location }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        for ($i = 0; $i -lt 24; $i++) {    # up to 2 minutes
            $status = docker inspect -f "{{.State.Health.Status}}" limen-db 2>$null
            if ($status -eq "healthy") { Write-Log "Database is healthy"; return }
            Start-Sleep -Seconds 5
        }
    } finally { $ErrorActionPreference = $previous }
    throw "limen-db did not become healthy within 2 minutes"
}

# ---------------------------------------------------------------- main
Write-Log "=== Limen daily refresh ==="
$exitCode = 0
try {
    if (-not (Test-Path $Python)) { throw "Python venv not found at $Python" }
    Write-Log "Checking Docker"
    Start-DockerIfNeeded
    Wait-Database

    Push-Location $Repo
    try {
        Write-Log "Fetch"
        $fetch = Invoke-Logged $Python @("-m", "pipelines.run", "fetch")
        if ($fetch -ne 0) {
            # Some boards failed; the loader only loads the ones that worked.
            Write-Log "WARNING: fetch exit code $fetch (some boards failed); loading the rest"
            $exitCode = 1
        }

        # New code may expect tables this database lacks. After the fetch, so a
        # broken migration never costs us the day's raw snapshot.
        Write-Log "Migrate"
        $migrate = Invoke-Logged $Python @("db\migrate.py")
        if ($migrate -ne 0) { throw "migration failed with exit code $migrate" }

        Write-Log "Load"
        $load = Invoke-Logged $Python @("-m", "pipelines.run", "load")
        if ($load -ne 0) { throw "load failed with exit code $load" }
    } finally { Pop-Location }

    Write-Log "Done"
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    $exitCode = 2
}

# Keep two months of logs.
Get-ChildItem $LogDir -Filter "daily-*.log" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-60) } |
    Remove-Item -ErrorAction SilentlyContinue

exit $exitCode
