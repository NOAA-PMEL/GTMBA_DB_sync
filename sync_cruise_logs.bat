@echo off
REM Cruise Logs Sync Launcher Script (Windows)
REM Simple wrapper for the Python sync application

setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
set "PYTHON_SCRIPT=%SCRIPT_DIR%cruise_logs_sync.py"

REM Determine command (default: sync)
set "COMMAND=sync"
set "ARGS="

if "%~1"=="" goto :run
set "FIRST=%~1"
if "%FIRST:~0,2%"=="--" (
    set "ARGS=%*"
    goto :run
)
set "COMMAND=%FIRST%"
shift
:collect_args
if "%~1"=="" goto :run
set "ARGS=%ARGS% %1"
shift
goto :collect_args

:run
echo ================================
echo  CRUISE LOGS SYNC TOOL (Windows)
echo ================================
echo.

if not exist "%PYTHON_SCRIPT%" (
    echo [ERROR] cruise_logs_sync.py not found in %SCRIPT_DIR%
    echo Make sure you're running this from the correct directory.
    exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH. Install Python 3 and try again.
    exit /b 1
)

if /i "%COMMAND%"=="help"    goto :help
if /i "%COMMAND%"=="-h"      goto :help
if /i "%COMMAND%"=="--help"  goto :help
if /i "%COMMAND%"=="status"  goto :status
if /i "%COMMAND%"=="sync"    goto :sync
if /i "%COMMAND%"=="dry-run" goto :dryrun

echo [ERROR] Unknown command: %COMMAND%
echo.
goto :help

:help
echo Usage: %~nx0 [COMMAND] [OPTIONS]
echo.
echo COMMANDS:
echo     status              Show current sync status
echo     sync                Sync SQLite to MariaDB (default)
echo     dry-run             Preview changes without applying
echo     help                Show this help message
echo.
echo OPTIONS:
echo     --tables TABLE...   Sync only specific tables
echo     --db-path PATH      Override the SQLite database path
echo.
echo EXAMPLES:
echo     %~nx0                          Full sync
echo     %~nx0 status                   Check status
echo     %~nx0 dry-run                  Preview changes
echo     %~nx0 sync --tables Cruise_Info spool_inventory
echo     %~nx0 sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"
echo.
echo DATABASE PATH:
echo     Resolved automatically - see db_config.py for the rules, or set
echo     the CRUISE_LOGS_DB_PATH environment variable to override it.
echo.
echo     Remote: atlas_adm@cutter.pmel.noaa.gov/Cruise_Logs
exit /b 0

:status
echo Checking database status...
echo.
python "%PYTHON_SCRIPT%" status %ARGS%
exit /b %errorlevel%

:sync
echo Starting synchronization...
echo.
python "%PYTHON_SCRIPT%" sync %ARGS%
exit /b %errorlevel%

:dryrun
echo Running in preview mode (no changes will be made)...
echo.
python "%PYTHON_SCRIPT%" sync --dry-run %ARGS%
exit /b %errorlevel%
