# Cruise Logs Sync Tool - Essential Files

This document lists all the essential programs and files needed to run the Cruise Logs sync tool.

## 📁 CORE SYNC APPLICATION FILES

### Required Files (Must Have)
```
cruise_logs_sync.py          # Main sync application (Python)
db_config.py                 # Shared cross-platform DB path/config (imported by the .py tools)
sync_cruise_logs.sh          # Shell launcher script (Bash - macOS/Linux/Git Bash/WSL)
sync_cruise_logs.bat         # Launcher script (Windows Command Prompt)
sync_cruise_logs.ps1         # Launcher script (Windows PowerShell)
```

### Optional Diagnostic Files (Recommended)
```
sync_diagnostic.py           # Diagnostic tool for troubleshooting
show_table_columns.py        # Quick table/column inspector
```

## 🐍 PYTHON DEPENDENCIES

### Required Python Packages
Install these via pip:
```bash
pip install pymysql
```

### Built-in Python Modules (No Installation Required)
```
sqlite3      # SQLite database access
hashlib      # MD5 checksum generation
json         # JSON parsing and formatting
datetime     # Date/time handling
decimal      # Decimal number precision
getpass      # Secure password input
argparse     # Command line argument parsing
pathlib      # Path handling
sys, os      # System operations
```

## 🖥️ SYSTEM REQUIREMENTS

### Operating System
- **Linux** (fully supported)
- **macOS** (fully supported)
- **Windows** (fully supported - use `sync_cruise_logs.bat` or `sync_cruise_logs.ps1`,
  or call `python cruise_logs_sync.py` directly; no Bash required)

### Required System Programs
```bash
python3      # Python 3.6+ interpreter (on Windows, the "python" command)
bash         # Only needed if using sync_cruise_logs.sh (macOS/Linux/Git Bash/WSL)
```

## 📊 DATABASE REQUIREMENTS

### SQLite Database
- **Location**: resolved automatically by `db_config.py` per machine:
  - macOS/Linux default: `~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db`
  - Windows default: `~\Cruise_Logs\Cruise_Logs.db` (e.g. `C:\Users\lake\Cruise_Logs\Cruise_Logs.db`)
  - Override anytime with the `CRUISE_LOGS_DB_PATH` environment variable or `--db-path`
- **Required**: Must exist and be readable
- **Version**: Any SQLite3 compatible version

### MariaDB Database
- **Server**: `cutter.pmel.noaa.gov:3306`
- **Database**: `Cruise_Logs`
- **User**: `atlas_adm` with appropriate permissions
- **Required Permissions**: SELECT, INSERT, UPDATE, DELETE, CREATE, DROP

## 🚀 QUICK SETUP

### 1. Create Sync Directory
```bash
mkdir ~/cruise-sync
cd ~/cruise-sync
```

### 2. Copy Essential Files
```bash
# Copy these files to your sync directory (db_config.py is required -
# all the .py tools import the shared path/config logic from it):
cruise_logs_sync.py
db_config.py
sync_cruise_logs.sh         # macOS/Linux/Git Bash/WSL
sync_cruise_logs.bat        # Windows Command Prompt
sync_cruise_logs.ps1        # Windows PowerShell
sync_diagnostic.py          # optional but recommended
show_table_columns.py       # optional but recommended
```

### 3. Install Dependencies
```bash
pip install pymysql
```

### 4. Make Scripts Executable
```bash
chmod +x cruise_logs_sync.py
chmod +x sync_cruise_logs.sh
```

### 5. Test the Setup
```bash
./sync_cruise_logs.sh status
```

## 📋 USAGE EXAMPLES

### Basic Operations (macOS/Linux)
```bash
# Check sync status
./sync_cruise_logs.sh status

# Preview changes (safe)
./sync_cruise_logs.sh dry-run

# Perform actual sync
./sync_cruise_logs.sh sync

# Sync specific tables only
./sync_cruise_logs.sh sync --tables spool_inventory Cruise_Info
```

### Basic Operations (Windows)
```cmd
REM Command Prompt
sync_cruise_logs.bat status
sync_cruise_logs.bat dry-run
sync_cruise_logs.bat sync
sync_cruise_logs.bat sync --tables spool_inventory Cruise_Info

REM PowerShell
.\sync_cruise_logs.ps1 status
.\sync_cruise_logs.ps1 dry-run
.\sync_cruise_logs.ps1 sync

REM Direct Python (works on any OS)
python cruise_logs_sync.py status
python cruise_logs_sync.py sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"
```

### Diagnostic Operations
```bash
# Diagnose sync differences
python3 sync_diagnostic.py [table_name]

# Inspect table/column structure
python3 show_table_columns.py
```

## 🗂️ FILE DESCRIPTIONS

### `cruise_logs_sync.py`
- **Purpose**: Main sync application
- **Language**: Python 3
- **Features**: Bidirectional sync, checksums, data type conversion
- **Size**: ~620 lines
- **Dependencies**: pymysql, sqlite3, hashlib

### `db_config.py`
- **Purpose**: Shared, cross-platform database path/config resolution
- **Language**: Python 3
- **Features**: Resolves `SQLITE_DB_PATH` (env var → OS default) and holds `MARIADB_CONFIG`
- **Dependencies**: None (standard library only)
- **Used by**: `cruise_logs_sync.py`, `sync_diagnostic.py`, `show_table_columns.py`

### `sync_cruise_logs.sh`
- **Purpose**: User-friendly shell launcher (macOS/Linux/Git Bash/WSL)
- **Language**: Bash
- **Features**: Command validation, help system, error checking
- **Dependencies**: bash, python3

### `sync_cruise_logs.bat` / `sync_cruise_logs.ps1`
- **Purpose**: Native Windows launchers, functionally equivalent to `sync_cruise_logs.sh`
- **Language**: Batch / PowerShell
- **Features**: Command validation, help system, error checking - no Bash required
- **Dependencies**: `python` on PATH

### `sync_diagnostic.py`
- **Purpose**: Troubleshoot sync issues
- **Language**: Python 3
- **Features**: Sample difference analysis, data type comparison
- **Dependencies**: Same as main sync tool

## 🔧 CONFIGURATION

### Database Paths (in db_config.py)
```python
def get_default_db_path() -> str:
    env_path = os.environ.get('CRUISE_LOGS_DB_PATH')
    if env_path:
        return os.path.expanduser(os.path.expandvars(env_path))

    if platform.system() == 'Windows':
        return os.path.expanduser(os.path.join('~', 'Cruise_Logs', 'Cruise_Logs.db'))

    return os.path.expanduser(os.path.join('~', 'NOAA-GitHub', 'GTMBA-Cruise_Logs', 'Cruise_Logs.db'))

SQLITE_DB_PATH = get_default_db_path()

# MariaDB connection settings
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}
```

`cruise_logs_sync.py` imports both of these from `db_config.py`, and also accepts a
`--db-path` command-line flag that overrides everything else for a single run.

### Tables to Sync (in cruise_logs_sync.py)
```python
SYNC_TABLES = [
    'Cruise_Info',
    'spool_inventory',
    'nylon_inventory',
    'release_inventory',
    'deployments_normalized',
    'recoveries_normalized',
    'releases',
    'repair_normalized',
    'nylon_deployment',
    'nylon_recovery',
    'adcp_dep',
    'adcp_rec',
    'adcp_rec2',
    'db_version'
]
```

## 📝 CUSTOMIZATION

### To Use with Different Databases
1. Set the `CRUISE_LOGS_DB_PATH` environment variable (preferred), or pass `--db-path`,
   or edit `get_default_db_path()` in `db_config.py` if you want to change the defaults
2. Edit the `MARIADB_CONFIG` in `db_config.py`
3. Update the `SYNC_TABLES` list in `cruise_logs_sync.py` as needed

### To Add New Features
- The sync tool is modular and well-documented
- Key methods: `get_table_checksum()`, `sync_table_to_mariadb()`, `normalize_value_with_type()`
- Add new normalization rules in `normalize_value_with_type()` and `convert_value_for_insertion()`

## ⚠️ IMPORTANT NOTES

### Security
- Database passwords are entered securely (not stored in files)
- The tool uses `getpass` for password input
- No hardcoded credentials in any files

### Data Safety
- Always test with `--dry-run` first
- The tool includes atomic transactions with rollback
- Comprehensive logging of all operations
- No data is deleted without explicit conflicts

### Performance
- Checksum-based change detection (only syncs differences)
- Batch processing for large datasets
- Connection pooling and efficient queries

## 🎯 MINIMUM VIABLE SETUP

For the absolute minimum working setup, you only need:
1. `cruise_logs_sync.py`
2. `db_config.py`
3. A launcher - `sync_cruise_logs.sh` (macOS/Linux) **or** `sync_cruise_logs.bat`/`sync_cruise_logs.ps1` (Windows) - or just call `python cruise_logs_sync.py` directly
4. `pymysql` Python package
5. Access to both SQLite and MariaDB databases

This gives you full sync functionality with dry-run, status checking, and data synchronization capabilities, on macOS, Linux, or Windows.