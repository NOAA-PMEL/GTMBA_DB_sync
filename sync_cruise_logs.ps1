#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Cruise Logs Sync Launcher Script (Windows PowerShell / PowerShell Core)

.DESCRIPTION
    Simple wrapper for the Python sync application. Works with both
    Windows PowerShell 5.1 and PowerShell 7+ (pwsh), on Windows.

.EXAMPLE
    ./sync_cruise_logs.ps1
    ./sync_cruise_logs.ps1 status
    ./sync_cruise_logs.ps1 dry-run
    ./sync_cruise_logs.ps1 sync --tables Cruise_Info spool_inventory
    ./sync_cruise_logs.ps1 sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"
#>

param(
    [Parameter(Position = 0)]
    [string]$Command = "sync",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest = @()
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonScript = Join-Path $ScriptDir "cruise_logs_sync.py"

function Print-Banner {
    Write-Host "================================" -ForegroundColor Cyan
    Write-Host " CRUISE LOGS SYNC TOOL (Windows)" -ForegroundColor Cyan
    Write-Host "================================" -ForegroundColor Cyan
    Write-Host ""
}

function Print-Help {
    @"
Usage: sync_cruise_logs.ps1 [COMMAND] [OPTIONS]

COMMANDS:
    status              Show current sync status
    sync                Sync SQLite to MariaDB (default)
    dry-run             Preview changes without applying
    help                Show this help message

OPTIONS:
    --tables TABLE...   Sync only specific tables
    --db-path PATH      Override the SQLite database path

EXAMPLES:
    ./sync_cruise_logs.ps1                          # Full sync
    ./sync_cruise_logs.ps1 status                   # Check status
    ./sync_cruise_logs.ps1 dry-run                  # Preview changes
    ./sync_cruise_logs.ps1 sync --tables Cruise_Info spool_inventory
    ./sync_cruise_logs.ps1 sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"

DATABASE PATH:
    Resolved automatically (see db_config.py). Override with the
    CRUISE_LOGS_DB_PATH environment variable or --db-path.

    Remote: atlas_adm@cutter.pmel.noaa.gov/Cruise_Logs
"@
}

function Test-Requirements {
    if (-not (Test-Path $PythonScript)) {
        Write-Host "[ERROR] cruise_logs_sync.py not found in $ScriptDir" -ForegroundColor Red
        exit 1
    }

    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        $pythonCmd = Get-Command python3 -ErrorAction SilentlyContinue
    }
    if (-not $pythonCmd) {
        Write-Host "[ERROR] Python was not found on PATH. Install Python 3 and try again." -ForegroundColor Red
        exit 1
    }

    $script:PythonExe = $pythonCmd.Source
}

Print-Banner

switch ($Command.ToLower()) {
    { $_ -in @("help", "-h", "--help") } {
        Print-Help
        exit 0
    }
    "status" {
        Test-Requirements
        Write-Host "Checking database status..." -ForegroundColor Cyan
        Write-Host ""
        & $PythonExe $PythonScript status @Rest
        exit $LASTEXITCODE
    }
    "sync" {
        Test-Requirements
        Write-Host "Starting synchronization..." -ForegroundColor Green
        Write-Host ""
        & $PythonExe $PythonScript sync @Rest
        exit $LASTEXITCODE
    }
    "dry-run" {
        Test-Requirements
        Write-Host "Running in preview mode (no changes will be made)..." -ForegroundColor Yellow
        Write-Host ""
        & $PythonExe $PythonScript sync --dry-run @Rest
        exit $LASTEXITCODE
    }
    default {
        Write-Host "[ERROR] Unknown command: $Command" -ForegroundColor Red
        Write-Host ""
        Print-Help
        exit 1
    }
}
