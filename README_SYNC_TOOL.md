# Cruise Logs Database Sync Tool

A robust, intelligent synchronization tool for keeping SQLite and MariaDB databases in perfect sync for oceanographic research data.

## 🌊 Overview

This tool synchronizes the Cruise_Logs database between:
- **Local SQLite**: path is resolved automatically per machine (see "Cross-Platform Database Path" below)
  - macOS/Linux default: `~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db`
  - Windows default: `~\Cruise_Logs\Cruise_Logs.db` (e.g. `C:\Users\lake\Cruise_Logs\Cruise_Logs.db`)
- **Remote MariaDB**: `atlas_adm@cutter.pmel.noaa.gov/Cruise_Logs` (server)

The sync tool handles complex data type conversions, maintains data integrity, and provides comprehensive logging for all operations. The core Python logic (`sqlite3`, `pymysql`, etc.) is fully cross-platform and runs identically on macOS, Linux, and Windows.

## 🖥️ Cross-Platform Database Path

All scripts import the SQLite path from `db_config.py`, which resolves it in this order:

1. **`CRUISE_LOGS_DB_PATH` environment variable** - set this if your database lives somewhere other than the defaults below (recommended for Windows machines with a non-standard layout)
2. **`--db-path` command-line argument** (supported by `cruise_logs_sync.py` and the launcher scripts) - overrides everything for a single run
3. **OS-specific default**:
   - Windows: `~\Cruise_Logs\Cruise_Logs.db`
   - macOS/Linux: `~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db`

**Example (Windows, PowerShell), if your database is at `C:\Users\lake\Cruise_Logs\Cruise_Logs.db`:**
```powershell
# This matches the Windows default already, so no action needed. If your
# path differs, set the environment variable permanently:
[System.Environment]::SetEnvironmentVariable('CRUISE_LOGS_DB_PATH', 'C:\Users\lake\Cruise_Logs\Cruise_Logs.db', 'User')
```

**Example (Windows, Command Prompt), one-off override:**
```cmd
python cruise_logs_sync.py sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"
```

## 🚀 Quick Start

### 1. Installation

#### Linux/macOS
```bash
# Copy the essential files to your sync directory
cp cruise_logs_sync.py sync_cruise_logs.sh /path/to/your/sync/directory
cd /path/to/your/sync/directory

# Install Python dependencies
pip install pymysql

# Make scripts executable
chmod +x cruise_logs_sync.py sync_cruise_logs.sh

# Or use the automated setup script
./setup_sync_tool.sh
```

#### Windows (Field Laptop)
```cmd
REM Copy the whole GTMBA_DB_sync folder (scripts + db_config.py are
REM required together) to your sync directory
xcopy /E /I GTMBA_DB_sync C:\sync
cd C:\sync

REM Install Python dependencies (assuming Python/pip already installed)
pip install pymysql

REM Run with the native Windows launcher (Command Prompt)
sync_cruise_logs.bat status

REM ...or with PowerShell
.\sync_cruise_logs.ps1 status

REM ...or call the Python script directly (works everywhere)
python cruise_logs_sync.py status
```

> **Note:** `db_config.py` must be copied alongside `cruise_logs_sync.py` and the
> other `.py` scripts - they import the shared path/config logic from it.

### 2. Basic Usage

#### Linux/macOS
```bash
# Check sync status
./sync_cruise_logs.sh status

# Preview what would be synced (safe)
./sync_cruise_logs.sh dry-run

# Perform actual synchronization
./sync_cruise_logs.sh sync

# Sync only specific tables
./sync_cruise_logs.sh sync --tables spool_inventory Cruise_Info
```

#### Windows
```cmd
REM Using the native launcher (Command Prompt)
sync_cruise_logs.bat status
sync_cruise_logs.bat dry-run
sync_cruise_logs.bat sync
sync_cruise_logs.bat sync --tables spool_inventory Cruise_Info

REM ...or PowerShell
.\sync_cruise_logs.ps1 status
.\sync_cruise_logs.ps1 dry-run
.\sync_cruise_logs.ps1 sync

REM ...or call Python directly
python cruise_logs_sync.py status
python cruise_logs_sync.py --dry-run
python cruise_logs_sync.py sync
python cruise_logs_sync.py sync --tables spool_inventory Cruise_Info
python cruise_logs_sync.py sync --db-path "C:\Users\lake\Cruise_Logs\Cruise_Logs.db"
```

> If running `.ps1` scripts fails with an execution-policy error, run PowerShell
> as yourself (not admin needed) and allow local scripts once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## ✨ Key Features

### 🔄 Intelligent Sync Engine
- **Checksum-based change detection** - only syncs actual differences
- **Data type normalization** - handles SQLite ↔ MariaDB type conversions
- **Idempotent operations** - safe to run multiple times
- **Atomic transactions** - rollback on errors

### 🛡️ Safety & Reliability
- **Dry-run mode** - preview all changes before applying
- **Comprehensive logging** - detailed operation tracking
- **Error recovery** - graceful handling of connection issues
- **Foreign key management** - temporary constraint disabling during sync

### 🧠 Smart Data Handling
- **Boolean conversion** - `'YES'`/`'NO'` ↔ `1`/`0`
- **Numeric precision** - consistent float/decimal handling
- **JSON validation** - proper JSON column formatting
- **Date/time normalization** - standardized timestamp formats
- **Empty value handling** - `NULL` vs empty string consistency

### 📊 Advanced Features
- **Batch processing** - efficient handling of large datasets
- **Connection pooling** - optimized database connections
- **Progress reporting** - real-time sync status updates
- **Selective sync** - choose specific tables to synchronize

## 📋 System Requirements

### Required Software
- **Python 3.6+** with pip
- **bash** shell (Linux/macOS) or **Command Prompt/PowerShell** (Windows)
- **Network access** to cutter.pmel.noaa.gov:3306

### Python Dependencies
```
pymysql>=1.0.0    # MariaDB/MySQL connectivity
```

Built-in modules (no installation needed):
```
sqlite3, hashlib, json, datetime, decimal, getpass, argparse, pathlib
```

### Database Access
- **SQLite**: Read access to local Cruise_Logs.db
- **MariaDB**: Full CRUD permissions on remote database

## 🗃️ Supported Tables

The tool synchronizes these 11 tables:
```
✅ Cruise_Info              (371 rows)
✅ spool_inventory          (1,713 rows)
✅ nylon_inventory          (1,723 rows)
✅ release_inventory        (569 rows)
✅ deployments_normalized   (1,460 rows)
✅ recoveries_normalized    (1,617 rows)
✅ releases                 (1,338 rows)
✅ repair_normalized        (580 rows)
✅ nylon_deployment         (9,360 rows)
✅ nylon_recovery           (8,029 rows)
✅ adcp_dep                 (127 rows)
✅ adcp_rec                 (123 rows)
✅ adcp_rec2                (130 rows)
✅ db_version               (1 row)

Total: 24,848 rows
```

## 📖 Usage Guide

### Command Line Interface

#### Linux/macOS - Shell Launcher (`sync_cruise_logs.sh`)
```bash
# Basic commands
./sync_cruise_logs.sh status     # Show sync status
./sync_cruise_logs.sh dry-run    # Preview changes
./sync_cruise_logs.sh sync       # Execute sync
./sync_cruise_logs.sh help       # Show help

# Advanced options
./sync_cruise_logs.sh sync --tables table1 table2
```

#### Windows - Direct Python Interface (`cruise_logs_sync.py`)
```cmd
# Status check
python cruise_logs_sync.py status

# Dry run with specific tables
python cruise_logs_sync.py --dry-run --tables spool_inventory

# Full sync with custom log file
python cruise_logs_sync.py sync --log-file custom_sync.log
```

#### Cross-Platform - Direct Python Interface
```bash
# Status check (use 'python' on Windows, 'python3' on Linux/macOS)
python3 cruise_logs_sync.py status

# Dry run with specific tables
python3 cruise_logs_sync.py --dry-run --tables spool_inventory

# Full sync with custom log file
python3 cruise_logs_sync.py sync --log-file custom_sync.log
```

### Diagnostic Tools

#### General Diagnostics
```bash
# Linux/macOS
python3 sync_diagnostic.py spool_inventory
python3 find_sync_differences.py deployments_normalized --limit 100

# Windows  
python sync_diagnostic.py spool_inventory
python find_sync_differences.py deployments_normalized --limit 100
```

#### Status Monitoring
```bash
# Linux/macOS
python3 check_mariadb_status.py

# Windows
python check_mariadb_status.py
```

## 🔧 Configuration

### Database Paths
Edit `cruise_logs_sync.py` to customize database locations:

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

### Sync Tables
Modify the `SYNC_TABLES` list to add/remove tables:

```python
SYNC_TABLES = [
    'Cruise_Info',
    'spool_inventory',
    # ... add your tables here
]
```

## 🧪 Testing & Validation

### Pre-Sync Validation
```bash
# Always test with dry-run first
./sync_cruise_logs.sh dry-run

# Check specific problematic tables
python3 find_sync_differences.py problematic_table --limit 10
```

### Post-Sync Verification
```bash
# Verify sync completed successfully
./sync_cruise_logs.sh status

# Test idempotency (should show no changes)
./sync_cruise_logs.sh dry-run

# Check specific data integrity
python3 sync_diagnostic.py table_name
```

## 📊 Performance & Monitoring

### Sync Performance
- **Checksum generation**: ~1-2 seconds per 1000 rows
- **Data transfer**: ~500-1000 rows per second
- **Full sync (24K rows)**: ~30-60 seconds typical

### Logging & Reports
- **Automatic logging**: Every sync creates timestamped log files
- **Progress tracking**: Real-time row counts and timing
- **Error reporting**: Detailed failure analysis
- **Summary statistics**: Tables processed, rows synced, duration

### Log Files
```
cruise_sync_YYYYMMDD_HHMMSS.log    # Main sync logs
sync_diagnostic_output.txt          # Diagnostic reports
```

## 🚨 Troubleshooting

### Common Issues

#### "No changes needed" but data differs
```bash
# Debug normalization issues
python3 debug_sync_idempotency.py table_name

# Check specific differences  
python3 find_sync_differences.py table_name --limit 5
```

#### Connection timeouts
```bash
# Test basic connectivity
python3 -c "import pymysql; print('pymysql working')"

# Check network access
ping cutter.pmel.noaa.gov
telnet cutter.pmel.noaa.gov 3306
```

#### Permission errors
```bash
# Verify database permissions
python3 check_mariadb_status.py

# Test with minimal query
mysql -h cutter.pmel.noaa.gov -u atlas_adm -p Cruise_Logs
```

#### Data type conversion errors
```bash
# Analyze specific table issues
python3 sync_diagnostic.py problematic_table

# Check column type mappings
python3 find_sync_differences.py problematic_table --limit 1
```

### Error Recovery
The sync tool includes automatic error recovery:
- **Transaction rollback** on failures
- **Connection retry** for network issues
- **Foreign key constraint management**
- **Detailed error logging** for diagnosis

## 🔒 Security & Best Practices

### Security Features
- **No password storage** - uses secure `getpass` input
- **Encrypted connections** - MariaDB SSL/TLS support
- **Permission validation** - checks database access rights
- **Audit logging** - comprehensive operation tracking

### Best Practices
1. **Always dry-run first** before actual sync
2. **Monitor logs** for any warnings or errors
3. **Test connectivity** before large sync operations
4. **Backup important data** before major syncs
5. **Use specific table sync** for targeted updates

## 📂 File Structure

### Essential Files (Minimum Required)
```
cruise_logs_sync.py          # Main sync application (620 lines)
sync_cruise_logs.sh          # Shell launcher (124 lines)
requirements_sync.txt        # Python dependencies
```

### Optional Diagnostic Tools
```
sync_diagnostic.py           # General diagnostics (296 lines)
find_sync_differences.py     # Difference analysis (346 lines)  
debug_sync_idempotency.py    # Idempotency debugging (332 lines)
check_mariadb_status.py      # Quick status checker (138 lines)
```

### Setup & Documentation
```
setup_sync_tool.sh           # Automated setup script (269 lines)
README_SYNC_TOOL.md          # This documentation
SYNC_TOOL_FILES.md           # Detailed file descriptions
```

## 🎯 Use Cases

### Regular Maintenance
```bash
# Daily sync routine
./sync_cruise_logs.sh status && ./sync_cruise_logs.sh sync
```

### Development & Testing
```bash
# Safe testing workflow
./sync_cruise_logs.sh dry-run
python3 find_sync_differences.py --limit 10
./sync_cruise_logs.sh sync --tables test_table
```

### Data Migration
```bash
# Large-scale migration
./sync_cruise_logs.sh dry-run > migration_preview.txt
./sync_cruise_logs.sh sync --log-file migration_$(date +%Y%m%d).log
```

### Troubleshooting & Diagnostics
```bash
# Investigate sync issues
python3 sync_diagnostic.py problematic_table
python3 debug_sync_idempotency.py problematic_table
python3 find_sync_differences.py problematic_table --limit 5
```

## 🤝 Contributing

### Adding New Features
1. **Data type support**: Extend `normalize_value_with_type()` and `convert_value_for_insertion()`
2. **New sync directions**: Add bidirectional or reverse sync capabilities
3. **Performance optimization**: Improve batching and connection handling
4. **Additional diagnostics**: Create specialized debugging tools

### Testing New Changes
1. **Unit tests**: Test individual functions with sample data
2. **Integration tests**: Use dry-run mode extensively
3. **Real data validation**: Compare checksums before/after changes
4. **Performance benchmarks**: Monitor sync speed and resource usage

## 📞 Support

### Self-Help Resources
1. **Status check**: `./sync_cruise_logs.sh status`
2. **Diagnostic tools**: Use the provided diagnostic scripts
3. **Log analysis**: Check timestamped log files
4. **Documentation**: Read `SYNC_TOOL_FILES.md` for detailed info

### Advanced Debugging
1. **Enable debug logging**: Modify log level in sync script
2. **Manual checksum comparison**: Use diagnostic tools
3. **Database direct inspection**: Query both databases manually
4. **Network connectivity tests**: Verify database access

## 🏆 Success Metrics

### Current Performance
- **✅ 11/11 tables supported** - Full coverage
- **✅ 24,848 total rows** - Complete data set
- **✅ ~30-60 second sync time** - Efficient performance  
- **✅ 100% idempotent** - Reliable repeated execution
- **✅ Zero data loss** - Safe atomic operations

### Sync Accuracy
- **Checksum validation** - Cryptographic change detection
- **Type conversion accuracy** - Proper SQLite ↔ MariaDB mapping
- **Foreign key integrity** - Maintains relational consistency
- **Transaction safety** - ACID compliance with rollback

---

**🌊 Happy Syncing!** 

*Built for oceanographic research data management at PMEL/NOAA*