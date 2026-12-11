#!/bin/bash
# Cruise Logs Sync Launcher Script
# Simple wrapper for the Python sync application

set -e

# Configuration
SYNC_SCRIPT="cruise_logs_sync.py"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/$SYNC_SCRIPT"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
print_banner() {
    echo -e "${BLUE}================================${NC}"
    echo -e "${BLUE}🚢 CRUISE LOGS SYNC TOOL 🚢${NC}"
    echo -e "${BLUE}================================${NC}"
    echo ""
}

print_help() {
    cat << EOF
Usage: $0 [COMMAND] [OPTIONS]

COMMANDS:
    status              Show current sync status
    sync                Sync SQLite to MariaDB (default)
    dry-run             Preview changes without applying
    help                Show this help message

OPTIONS:
    --tables TABLE...   Sync only specific tables

EXAMPLES:
    $0                          # Full sync
    $0 status                   # Check status
    $0 dry-run                  # Preview changes
    $0 sync --tables Cruise_Info spool_inventory

DATABASE PATH:
    Resolved automatically (see db_config.py). Set CRUISE_LOGS_DB_PATH to
    override it, or pass --db-path directly to cruise_logs_sync.py.
    Default on macOS/Linux: ~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db
    Default on Windows:     ~\Cruise_Logs\Cruise_Logs.db

    Remote: atlas_adm@cutter.pmel.noaa.gov/Cruise_Logs

The sync tool keeps your local SQLite database synchronized with
the MariaDB database on PMEL's cutter server.
EOF
}

check_requirements() {
    # Check if Python script exists
    if [[ ! -f "$PYTHON_SCRIPT" ]]; then
        echo -e "${RED}❌ Error: $SYNC_SCRIPT not found in $SCRIPT_DIR${NC}"
        echo "Make sure you're running this from the correct directory."
        exit 1
    fi

    # Check if SQLite database exists (honor CRUISE_LOGS_DB_PATH override,
    # same as db_config.py does for the Python tools)
    if [[ -n "$CRUISE_LOGS_DB_PATH" ]]; then
        SQLITE_DB="$CRUISE_LOGS_DB_PATH"
    else
        SQLITE_DB="$HOME/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db"
    fi
    if [[ ! -f "$SQLITE_DB" ]]; then
        echo -e "${YELLOW}⚠️  Warning: SQLite database not found at $SQLITE_DB${NC}"
        echo "Make sure the Cruise_Logs repository is cloned and the database exists,"
        echo "or set CRUISE_LOGS_DB_PATH to the correct location."
        echo ""
    fi

    # Check Python dependencies (basic check)
    if ! python3 -c "import pymysql, sqlite3" 2>/dev/null; then
        echo -e "${YELLOW}⚠️  Warning: Required Python packages may not be installed${NC}"
        echo "You may need to install: pymysql"
        echo "  pip install pymysql"
        echo ""
    fi
}

# Main script logic
main() {
    print_banner

    # Parse command
    COMMAND="sync"
    if [[ $# -gt 0 && ! "$1" =~ ^-- ]]; then
        COMMAND="$1"
        shift
    fi

    case "$COMMAND" in
        "help" | "-h" | "--help")
            print_help
            exit 0
            ;;
        "status")
            check_requirements
            echo -e "${BLUE}📊 Checking database status...${NC}"
            echo ""
            python3 "$PYTHON_SCRIPT" status "$@"
            ;;
        "sync")
            check_requirements
            echo -e "${GREEN}🚀 Starting synchronization...${NC}"
            echo ""
            python3 "$PYTHON_SCRIPT" sync "$@"
            ;;
        "dry-run")
            check_requirements
            echo -e "${YELLOW}🔍 Running in preview mode (no changes will be made)...${NC}"
            echo ""
            python3 "$PYTHON_SCRIPT" sync --dry-run "$@"
            ;;
        *)
            echo -e "${RED}❌ Unknown command: $COMMAND${NC}"
            echo ""
            print_help
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"
