# Cruise Logs Sync Tool - Essential Files

This document lists all the essential programs and files needed to run the Cruise Logs sync tool.

## 📁 CORE SYNC APPLICATION FILES

### Required Files (Must Have)
```
cruise_logs_sync.py          # Main sync application (Python)
sync_cruise_logs.sh          # Shell launcher script (Bash)
```

### Optional Diagnostic Files (Recommended)
```
sync_diagnostic.py           # Diagnostic tool for troubleshooting
find_sync_differences.py     # Tool to identify specific sync differences
debug_sync_idempotency.py    # Tool to debug idempotency issues
check_mariadb_status.py      # Quick status checker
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
- **Linux** (primary support)
- **macOS** (tested and working)
- **Windows** (should work with minor modifications)

### Required System Programs
```bash
python3      # Python 3.6+ interpreter
bash         # Bash shell (for launcher script)
```

## 📊 DATABASE REQUIREMENTS

### SQLite Database
- **Location**: `~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db`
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
# Copy these files to your sync directory:
cruise_logs_sync.py
sync_cruise_logs.sh
sync_diagnostic.py          # optional but recommended
find_sync_differences.py    # optional but recommended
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

### Basic Operations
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

### Diagnostic Operations
```bash
# Diagnose sync differences
python3 sync_diagnostic.py [table_name]

# Find specific differences
python3 find_sync_differences.py [table_name] --limit 100

# Debug idempotency issues
python3 debug_sync_idempotency.py [table_name]
```

## 🗂️ FILE DESCRIPTIONS

### `cruise_logs_sync.py`
- **Purpose**: Main sync application
- **Language**: Python 3
- **Features**: Bidirectional sync, checksums, data type conversion
- **Size**: ~620 lines
- **Dependencies**: pymysql, sqlite3, hashlib

### `sync_cruise_logs.sh`
- **Purpose**: User-friendly shell launcher
- **Language**: Bash
- **Features**: Command validation, help system, error checking
- **Size**: ~124 lines
- **Dependencies**: bash, python3

### `sync_diagnostic.py`
- **Purpose**: Troubleshoot sync issues
- **Language**: Python 3
- **Features**: Sample difference analysis, data type comparison
- **Size**: ~296 lines
- **Dependencies**: Same as main sync tool

### `find_sync_differences.py`
- **Purpose**: Identify all sync differences
- **Language**: Python 3
- **Features**: Full table analysis, mismatch reporting
- **Size**: ~346 lines
- **Dependencies**: Same as main sync tool

## 🔧 CONFIGURATION

### Database Paths (in cruise_logs_sync.py)
```python
# SQLite database location
SQLITE_DB_PATH = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")

# MariaDB connection settings
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}
```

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
1. Edit the `SQLITE_DB_PATH` in `cruise_logs_sync.py`
2. Edit the `MARIADB_CONFIG` in `cruise_logs_sync.py`
3. Update the `SYNC_TABLES` list as needed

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
2. `sync_cruise_logs.sh`
3. `pymysql` Python package
4. Access to both SQLite and MariaDB databases

This gives you full sync functionality with dry-run, status checking, and data synchronization capabilities.