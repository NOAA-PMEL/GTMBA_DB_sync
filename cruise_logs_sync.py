#!/usr/bin/env python3
"""
Cruise Logs Database Sync Application
=====================================

Intelligent bidirectional sync between SQLite (laptop) and MariaDB (cutter.pmel.noaa.gov)
for the Cruise_Logs oceanographic research database.

Features:
- Bidirectional sync with conflict detection
- Checksum-based change detection
- Atomic transactions with rollback
- Detailed logging and reporting
- Dry-run mode for safe testing
- JSON column support
- Data type normalization
- Incremental sync for efficiency

Usage:
    python cruise_logs_sync.py [--dry-run] [--direction auto|to-mariadb|to-sqlite]
    python cruise_logs_sync.py status
    python cruise_logs_sync.py --help

Author: Lake Database Sync Tool
"""

import sys
import os
import sqlite3
import pymysql
import hashlib
import json
import argparse
from datetime import datetime, date, timezone
from decimal import Decimal
from getpass import getpass
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

from db_config import SQLITE_DB_PATH, MARIADB_CONFIG

# Tables to sync (order matters for foreign key dependencies)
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

# Formats we've seen in the source SQLite data for date/datetime columns.
# Tried in order; the first one that parses successfully wins.
_DATETIME_INPUT_FORMATS = [
    '%Y-%m-%d %H:%M:%S.%f',
    '%Y-%m-%dT%H:%M:%S.%f',
    '%Y-%m-%d %H:%M:%S',
    '%Y-%m-%dT%H:%M:%S',
    '%Y-%m-%d',
    '%m/%d/%Y %H:%M:%S',
    '%m/%d/%Y %H:%M',
    '%m/%d/%Y',
    '%m-%d-%Y',
]


def parse_flexible_datetime(value) -> Optional[datetime]:
    """Parse a date/datetime value that may arrive in several different
    textual formats (ISO with 'T' or space separator, with or without
    fractional seconds or a UTC offset/'Z' suffix, or US-style MM/DD/YYYY)
    into a naive (timezone-less) datetime object.

    MariaDB DATE/DATETIME/TIMESTAMP columns don't store timezone info, so
    any timezone-aware value is converted to UTC and then stripped of its
    tzinfo, matching what MariaDB will actually store.

    Returns None if the value can't be confidently parsed - callers should
    treat that as "leave the value alone / skip it" rather than guessing,
    since MySQL will otherwise silently store an invalid value like
    '0000-00-00 00:00:00' for unparseable date strings (e.g. when a
    MM/DD/YYYY string is sent to it without reformatting).
    """
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)

    str_val = str(value).strip()
    if not str_val or str_val.lower() in ('none', 'null'):
        return None

    # Try full ISO 8601 first - this is the only parser here that
    # understands UTC offsets (e.g. '+00:00') and a trailing 'Z', which
    # show up in some exported/migrated timestamp data.
    iso_candidate = str_val[:-1] + '+00:00' if str_val.endswith('Z') else str_val
    try:
        parsed = datetime.fromisoformat(iso_candidate)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except ValueError:
        pass

    for fmt in _DATETIME_INPUT_FORMATS:
        try:
            return datetime.strptime(str_val, fmt)
        except ValueError:
            continue

    return None


class CruiseLogsSyncError(Exception):
    """Custom exception for sync operations"""
    pass

class CruiseLogsSync:
    """Main sync application class"""

    def __init__(self, dry_run: bool = False, log_file: Optional[str] = None):
        self.dry_run = dry_run
        self.log_file = log_file or f"cruise_sync_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        self.stats = {
            'tables_processed': 0,
            'rows_synchronized': 0,
            'conflicts_detected': 0,
            'errors_encountered': 0,
            'sync_duration': 0
        }

        # Ensure log directory exists
        os.makedirs(os.path.dirname(os.path.abspath(self.log_file)), exist_ok=True)

    def log(self, message: str, level: str = 'INFO'):
        """Log message to console and file"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        level_char = {
            'INFO': 'ℹ️',
            'SUCCESS': '✅',
            'WARNING': '⚠️',
            'ERROR': '❌',
            'DEBUG': '🔍'
        }.get(level, 'ℹ️')

        log_entry = f"[{timestamp}] {level_char} {message}"
        print(log_entry)

        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry + '\n')

    def normalize_value(self, value: Any, is_sqlite: bool = True) -> str:
        """Normalize values for consistent comparison across databases (deprecated - use normalize_value_with_type)"""
        # This method is kept for backward compatibility but should use normalize_value_with_type
        return self.normalize_value_with_type(value, 'TEXT', is_sqlite)

    def get_table_checksum(self, conn, table: str, is_sqlite: bool = True, mariadb_schema: Dict[str, str] = None) -> Dict[str, str]:
        """Generate checksums for all rows in a table with column-type-aware normalization"""
        checksums = {}
        cursor = None

        try:
            cursor = conn.cursor()

            # Get column information - use MariaDB schema for type reference
            if is_sqlite:
                cursor.execute(f"PRAGMA table_info([{table}])")
                columns = [row[1] for row in cursor.fetchall()]
                # Only include columns that also exist in MariaDB. Columns
                # present only in SQLite (schema drift) must be excluded
                # here, not given a fallback type - otherwise the SQLite
                # row string ends up with more fields than the MariaDB row
                # string and the checksums can never match, no matter what
                # the actual shared data looks like.
                column_info = {}
                for col in columns:
                    if mariadb_schema is None:
                        column_info[col] = {'type': 'TEXT', 'name': col}
                    elif col in mariadb_schema:
                        column_info[col] = {'type': mariadb_schema[col], 'name': col}
                    # else: column doesn't exist in MariaDB - skip it
            else:
                cursor.execute(f"DESCRIBE `{table}`")
                column_info = {}
                for row in cursor.fetchall():
                    column_info[row[0]] = {'type': row[1], 'name': row[0]}

            columns = list(column_info.keys())
            if not columns:
                self.log(f"Warning: No columns found for table {table}", 'WARNING')
                return checksums

            # Get all data ordered by primary key
            column_list = ', '.join([f'`{col}`' for col in columns])
            cursor.execute(f"SELECT {column_list} FROM `{table}` ORDER BY `{columns[0]}`")

            rows = cursor.fetchall()
            for row_idx, row in enumerate(rows):
                # Use first column (assumed to be primary key) as the key
                row_key = str(row[0])

                # Create normalized row string with column-type awareness
                normalized_values = []
                for i, val in enumerate(row):
                    col_name = columns[i]
                    col_type = column_info[col_name]['type']
                    normalized_val = self.normalize_value_with_type(val, col_type, is_sqlite)
                    normalized_values.append(normalized_val)

                row_string = '|'.join(normalized_values)

                # Generate MD5 checksum
                checksum = hashlib.md5(row_string.encode('utf-8')).hexdigest()
                checksums[row_key] = checksum

        except Exception as e:
            self.log(f"Error getting checksums for {table}: {e}", 'ERROR')
            raise CruiseLogsSyncError(f"Failed to get checksums for {table}: {e}")
        finally:
            if cursor:
                cursor.close()

        return checksums

    def normalize_value_with_type(self, value, column_type: str, is_sqlite: bool = True) -> str:
        """Normalize value based on destination column type"""
        if value is None:
            return 'NULL'

        # Handle datetime/date objects
        if isinstance(value, datetime):
            return value.strftime('%Y-%m-%d %H:%M:%S')
        elif isinstance(value, date):
            return value.strftime('%Y-%m-%d')

        column_type_upper = column_type.upper()

        # Handle DATE/DATETIME/TIMESTAMP columns specially. SQLite stores
        # these as free-form text (ISO with 'T', US MM/DD/YYYY, with or
        # without fractional seconds, etc.), while MariaDB always returns a
        # real datetime/date object truncated to whole seconds. Parsing the
        # source string here and re-formatting it the same way MariaDB will
        # store it keeps the checksum comparison honest - otherwise rows
        # with these columns never match and get "re-synced" forever.
        if any(t in column_type_upper for t in ['DATE', 'DATETIME', 'TIMESTAMP']):
            parsed = parse_flexible_datetime(value)
            if parsed is None:
                # Unparseable text - compare as plain normalized text instead
                # of silently treating it as NULL or a valid date.
                str_val = str(value).strip()
                return ' '.join(str_val.split())
            if column_type_upper == 'DATE':
                return parsed.strftime('%Y-%m-%d')
            return parsed.strftime('%Y-%m-%d %H:%M:%S')

        # Handle boolean/tinyint columns specially
        if 'TINYINT' in column_type_upper or 'BOOLEAN' in column_type_upper:
            str_val = str(value).strip().lower()
            if str_val == '' or str_val == 'none' or str_val == 'null':
                return '0'
            elif str_val in ('yes', 'true', '1'):
                return '1'
            elif str_val in ('no', 'false', '0'):
                return '0'
            elif isinstance(value, (int, bool)):
                return '1' if bool(value) else '0'
            else:
                return '0'  # Default to false for unknown values

        # Handle numeric types
        if any(t in column_type_upper for t in ['INT', 'DECIMAL', 'FLOAT', 'DOUBLE', 'NUMERIC']):
            if isinstance(value, (float, Decimal)):
                normalized = round(float(value), 6)
                if normalized == int(normalized):
                    return str(int(normalized))
                return f"{normalized:.6f}".rstrip('0').rstrip('.')
            elif isinstance(value, (int, bool)):
                return str(int(value))
            else:
                str_val = str(value).strip()
                if str_val == '' or str_val.lower() in ('none', 'null'):
                    return '0'
                try:
                    return str(int(float(str_val)))
                except:
                    return '0'

        # Handle JSON columns
        if 'JSON' in column_type_upper:
            str_val = str(value).strip()
            if str_val.startswith(('{', '[')) and len(str_val) > 1:
                try:
                    parsed = json.loads(str_val)
                    return json.dumps(parsed, sort_keys=True, separators=(',', ':'))
                except json.JSONDecodeError:
                    pass

        # Handle text/varchar columns
        str_val = str(value).strip()
        if str_val.lower() in ('none', 'null'):
            return ''

        # Normalize whitespace
        return ' '.join(str_val.split())

    def convert_value_for_insertion(self, value, column_type):
        """Convert SQLite value to appropriate format for MariaDB insertion"""
        if value is None:
            return None

        column_type_upper = column_type.upper()

        # Handle DATE/DATETIME/TIMESTAMP columns - reformat the source value
        # (which may be US-style MM/DD/YYYY, ISO with 'T', etc.) into the
        # YYYY-MM-DD[ HH:MM:SS] form MariaDB expects. Without this, MySQL's
        # lenient (non-strict) date parser silently stores an invalid value
        # like MM/DD/YYYY as '0000-00-00 00:00:00' instead of raising an
        # error - permanently corrupting the data and causing endless
        # re-sync since the corrupted row never matches the source again.
        if any(t in column_type_upper for t in ['DATE', 'DATETIME', 'TIMESTAMP']):
            parsed = parse_flexible_datetime(value)
            if parsed is None:
                self.log(
                    f"Warning: could not parse date/time value {value!r} for a "
                    f"{column_type} column - leaving it NULL instead of risking "
                    f"an invalid '0000-00-00' write",
                    'WARNING'
                )
                return None
            if column_type_upper == 'DATE':
                return parsed.strftime('%Y-%m-%d')
            return parsed.strftime('%Y-%m-%d %H:%M:%S')

        # Handle boolean/tinyint columns - convert to proper integer
        if 'TINYINT' in column_type_upper or 'BOOLEAN' in column_type_upper:
            str_val = str(value).strip().lower()
            if str_val == '' or str_val == 'none' or str_val == 'null':
                return 0
            elif str_val in ('yes', 'true', '1'):
                return 1
            elif str_val in ('no', 'false', '0'):
                return 0
            elif isinstance(value, (int, bool)):
                return 1 if bool(value) else 0
            else:
                return 0

        # Handle numeric types - convert to proper numeric values
        if any(t in column_type_upper for t in ['INT', 'DECIMAL', 'FLOAT', 'DOUBLE', 'NUMERIC']):
            if isinstance(value, (float, int, bool)):
                return value
            else:
                str_val = str(value).strip()
                if str_val == '' or str_val.lower() in ('none', 'null'):
                    return 0
                try:
                    if 'FLOAT' in column_type_upper or 'DOUBLE' in column_type_upper:
                        return float(str_val)
                    else:
                        return int(float(str_val))
                except:
                    return 0

        # For all other types, return as string
        return str(value) if value is not None else None

    def get_common_columns(self, sqlite_conn, mariadb_conn, table: str) -> List[str]:
        """Get columns that exist in both databases"""
        try:
            # SQLite columns
            sqlite_cursor = sqlite_conn.cursor()
            sqlite_cursor.execute(f"PRAGMA table_info([{table}])")
            sqlite_cols = {row[1].lower(): row[1] for row in sqlite_cursor.fetchall()}
            sqlite_cursor.close()

            # MariaDB columns
            mariadb_cursor = mariadb_conn.cursor()
            mariadb_cursor.execute(f"DESCRIBE `{table}`")
            mariadb_cols = {row[0].lower(): row[0] for row in mariadb_cursor.fetchall()}
            mariadb_cursor.close()

            # Find common columns (case-insensitive) preserving SQLite case
            common_lower = set(sqlite_cols.keys()) & set(mariadb_cols.keys())
            common_ordered = [sqlite_cols[col.lower()] for col in sqlite_cols.keys() if col in common_lower]

            return common_ordered

        except Exception as e:
            self.log(f"Error getting common columns for {table}: {e}", 'ERROR')
            raise CruiseLogsSyncError(f"Failed to get common columns for {table}: {e}")

    def detect_conflicts(self, table: str, sqlite_checksums: Dict[str, str],
                        mariadb_checksums: Dict[str, str]) -> Dict[str, List[str]]:
        """Detect sync conflicts and categorize changes"""
        conflicts = {
            'to_insert': [],      # Rows only in SQLite
            'to_update': [],      # Rows with different checksums
            'to_delete': [],      # Rows only in MariaDB
            'unchanged': []       # Rows with matching checksums
        }

        all_keys = set(sqlite_checksums.keys()) | set(mariadb_checksums.keys())

        for key in all_keys:
            if key in sqlite_checksums and key not in mariadb_checksums:
                conflicts['to_insert'].append(key)
            elif key not in sqlite_checksums and key in mariadb_checksums:
                conflicts['to_delete'].append(key)
            elif sqlite_checksums.get(key) != mariadb_checksums.get(key):
                conflicts['to_update'].append(key)
            else:
                conflicts['unchanged'].append(key)

        return conflicts

    def sync_table_to_mariadb(self, sqlite_conn, mariadb_conn, table: str,
                             conflicts: Dict[str, List[str]]) -> int:
        """Sync changes from SQLite to MariaDB"""
        changes_made = 0

        if not any(conflicts[action] for action in ['to_insert', 'to_update', 'to_delete']):
            return 0

        try:
            # Get common columns
            common_columns = self.get_common_columns(sqlite_conn, mariadb_conn, table)

            mariadb_cursor = mariadb_conn.cursor()
            sqlite_cursor = sqlite_conn.cursor()

            # Disable foreign key checks temporarily
            if not self.dry_run:
                mariadb_cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
                mariadb_cursor.execute("SET sql_mode = ''")  # Permissive mode

            # Handle inserts and updates
            keys_to_sync = conflicts['to_insert'] + conflicts['to_update']
            if keys_to_sync:
                # Get data from SQLite in batches
                batch_size = 100
                for i in range(0, len(keys_to_sync), batch_size):
                    batch_keys = keys_to_sync[i:i + batch_size]

                    # Query SQLite data
                    column_list = ', '.join([f'`{col}`' for col in common_columns])
                    placeholders = ','.join(['?' for _ in batch_keys])
                    query = f"SELECT {column_list} FROM `{table}` WHERE `{common_columns[0]}` IN ({placeholders})"

                    sqlite_cursor.execute(query, batch_keys)
                    rows_data = sqlite_cursor.fetchall()

                    if rows_data and not self.dry_run:
                        # Get MariaDB column types for normalization
                        mariadb_cursor_temp = mariadb_conn.cursor()
                        mariadb_cursor_temp.execute(f"DESCRIBE `{table}`")
                        column_types = {row[0]: row[1] for row in mariadb_cursor_temp.fetchall()}
                        mariadb_cursor_temp.close()

                        # Normalize data for MariaDB insertion
                        normalized_rows = []
                        for row in rows_data:
                            normalized_row = []
                            for i, value in enumerate(row):
                                col_name = common_columns[i]
                                col_type = column_types.get(col_name, 'TEXT')
                                # Convert using same normalization logic but get actual value for insertion
                                normalized_value = self.convert_value_for_insertion(value, col_type)
                                normalized_row.append(normalized_value)
                            normalized_rows.append(tuple(normalized_row))

                        # Use REPLACE to handle both INSERT and UPDATE
                        placeholders = ','.join(['%s' for _ in common_columns])
                        replace_query = f"REPLACE INTO `{table}` ({column_list}) VALUES ({placeholders})"
                        mariadb_cursor.executemany(replace_query, normalized_rows)

                changes_made += len(keys_to_sync)
                action_word = "Would sync" if self.dry_run else "Synced"
                self.log(f"  {action_word} {len(keys_to_sync)} rows ({len(conflicts['to_insert'])} inserts, {len(conflicts['to_update'])} updates)")

            # Handle deletes
            if conflicts['to_delete']:
                if not self.dry_run:
                    # Delete in batches
                    batch_size = 100
                    for i in range(0, len(conflicts['to_delete']), batch_size):
                        batch_keys = conflicts['to_delete'][i:i + batch_size]
                        placeholders = ','.join(['%s' for _ in batch_keys])
                        delete_query = f"DELETE FROM `{table}` WHERE `{common_columns[0]}` IN ({placeholders})"
                        mariadb_cursor.execute(delete_query, batch_keys)

                changes_made += len(conflicts['to_delete'])
                action_word = "Would delete" if self.dry_run else "Deleted"
                self.log(f"  {action_word} {len(conflicts['to_delete'])} rows")

            # Re-enable foreign key checks
            if not self.dry_run:
                mariadb_cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
                mariadb_cursor.execute("SET sql_mode = 'TRADITIONAL'")
                mariadb_conn.commit()

            sqlite_cursor.close()
            mariadb_cursor.close()

        except Exception as e:
            if not self.dry_run:
                mariadb_conn.rollback()
                # Re-enable foreign key checks on error
                try:
                    mariadb_cursor = mariadb_conn.cursor()
                    mariadb_cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
                    mariadb_cursor.close()
                except:
                    pass

            self.log(f"Error syncing {table} to MariaDB: {e}", 'ERROR')
            raise CruiseLogsSyncError(f"Failed to sync {table} to MariaDB: {e}")

        return changes_made

    def get_database_stats(self, sqlite_conn, mariadb_conn) -> Dict[str, Dict[str, int]]:
        """Get row counts for all tables in both databases"""
        stats = {}

        for table in SYNC_TABLES:
            table_stats = {'sqlite': 0, 'mariadb': 0}

            # SQLite count
            try:
                sqlite_cursor = sqlite_conn.cursor()
                sqlite_cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
                table_stats['sqlite'] = sqlite_cursor.fetchone()[0]
                sqlite_cursor.close()
            except Exception as e:
                self.log(f"Error counting SQLite rows in {table}: {e}", 'WARNING')

            # MariaDB count
            try:
                mariadb_cursor = mariadb_conn.cursor()
                mariadb_cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
                table_stats['mariadb'] = mariadb_cursor.fetchone()[0]
                mariadb_cursor.close()
            except Exception as e:
                self.log(f"Error counting MariaDB rows in {table}: {e}", 'WARNING')

            stats[table] = table_stats

        return stats

    def show_status(self):
        """Show current sync status without making changes"""
        self.log("📊 CRUISE LOGS SYNC STATUS", 'INFO')
        self.log("=" * 50)

        try:
            # Check database connections
            self.log("Checking database connections...")

            if not os.path.exists(SQLITE_DB_PATH):
                raise CruiseLogsSyncError(f"SQLite database not found: {SQLITE_DB_PATH}")

            # Get MariaDB password
            mariadb_config = MARIADB_CONFIG.copy()
            mariadb_config['password'] = getpass("Enter MariaDB password: ")

            # Connect to databases
            sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
            mariadb_conn = pymysql.connect(**mariadb_config)

            self.log("✅ Connected to both databases", 'SUCCESS')

            # Get statistics
            stats = self.get_database_stats(sqlite_conn, mariadb_conn)

            self.log("\n📋 TABLE STATUS")
            self.log("-" * 50)
            self.log(f"{'Table':<25} {'SQLite':<10} {'MariaDB':<10} {'Diff':<8} {'Status'}")
            self.log("-" * 50)

            total_sqlite = 0
            total_mariadb = 0
            tables_in_sync = 0

            for table, counts in stats.items():
                sqlite_count = counts['sqlite']
                mariadb_count = counts['mariadb']
                diff = sqlite_count - mariadb_count
                status = "✅ SYNC" if diff == 0 else "⚠️ DIFF"

                if diff == 0:
                    tables_in_sync += 1

                self.log(f"{table:<25} {sqlite_count:<10} {mariadb_count:<10} {diff:+<8} {status}")

                total_sqlite += sqlite_count
                total_mariadb += mariadb_count

            self.log("-" * 50)
            self.log(f"{'TOTAL':<25} {total_sqlite:<10} {total_mariadb:<10} {total_sqlite-total_mariadb:+<8}")

            # Summary
            self.log(f"\n📊 SUMMARY")
            self.log(f"Tables in sync: {tables_in_sync}/{len(SYNC_TABLES)}")
            self.log(f"Data coverage: {total_mariadb:,} / {total_sqlite:,} rows ({total_mariadb/max(total_sqlite,1)*100:.1f}%)")

            if tables_in_sync == len(SYNC_TABLES):
                self.log("✅ All tables are synchronized!", 'SUCCESS')
            else:
                self.log(f"⚠️ {len(SYNC_TABLES) - tables_in_sync} tables need synchronization", 'WARNING')

            sqlite_conn.close()
            mariadb_conn.close()

        except Exception as e:
            self.log(f"Status check failed: {e}", 'ERROR')
            return 1

        return 0

    def sync_to_mariadb(self):
        """Sync changes from SQLite to MariaDB"""
        self.log("🚀 STARTING SYNC: SQLite → MariaDB", 'INFO')

        if self.dry_run:
            self.log("🔍 DRY-RUN MODE: No changes will be made", 'INFO')

        self.log("=" * 60)

        start_time = datetime.now()

        try:
            # Check SQLite database
            if not os.path.exists(SQLITE_DB_PATH):
                raise CruiseLogsSyncError(f"SQLite database not found: {SQLITE_DB_PATH}")

            # Get MariaDB password
            mariadb_config = MARIADB_CONFIG.copy()
            mariadb_config['password'] = getpass("Enter MariaDB password: ")

            # Connect to databases
            self.log("Connecting to databases...")
            sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
            mariadb_conn = pymysql.connect(**mariadb_config)

            self.log("✅ Connected to both databases", 'SUCCESS')

            # Get initial stats
            initial_stats = self.get_database_stats(sqlite_conn, mariadb_conn)

            # Sync each table
            self.log("\n🔄 SYNCHRONIZING TABLES")
            self.log("-" * 40)

            total_changes = 0

            for table in SYNC_TABLES:
                self.log(f"Processing {table}...")
                self.stats['tables_processed'] += 1

                try:
                    # Get MariaDB schema first for consistent normalization
                    mariadb_cursor = mariadb_conn.cursor()
                    mariadb_cursor.execute(f"DESCRIBE `{table}`")
                    mariadb_schema = {row[0]: row[1] for row in mariadb_cursor.fetchall()}
                    mariadb_cursor.close()

                    # Get checksums using MariaDB schema for both databases
                    sqlite_checksums = self.get_table_checksum(sqlite_conn, table, True, mariadb_schema)
                    mariadb_checksums = self.get_table_checksum(mariadb_conn, table, False, mariadb_schema)

                    # Detect conflicts
                    conflicts = self.detect_conflicts(table, sqlite_checksums, mariadb_checksums)

                    # Show what will be done
                    total_conflicts = sum(len(conflicts[action]) for action in ['to_insert', 'to_update', 'to_delete'])

                    if total_conflicts == 0:
                        self.log(f"  ✅ No changes needed ({len(conflicts['unchanged'])} rows in sync)")
                    else:
                        self.log(f"  🔄 {total_conflicts} changes needed:")
                        if conflicts['to_insert']:
                            self.log(f"    • {len(conflicts['to_insert'])} rows to insert")
                        if conflicts['to_update']:
                            self.log(f"    • {len(conflicts['to_update'])} rows to update")
                        if conflicts['to_delete']:
                            self.log(f"    • {len(conflicts['to_delete'])} rows to delete")

                        # Perform sync
                        changes = self.sync_table_to_mariadb(sqlite_conn, mariadb_conn, table, conflicts)
                        total_changes += changes
                        self.stats['rows_synchronized'] += changes

                        if not self.dry_run:
                            self.log(f"  ✅ Synchronized {changes} changes", 'SUCCESS')

                except Exception as e:
                    self.log(f"  ❌ Error processing {table}: {e}", 'ERROR')
                    self.stats['errors_encountered'] += 1
                    continue

            # Final verification
            if not self.dry_run and total_changes > 0:
                self.log("\n🔍 VERIFYING SYNCHRONIZATION")
                self.log("-" * 30)
                final_stats = self.get_database_stats(sqlite_conn, mariadb_conn)

                verification_passed = True
                for table in SYNC_TABLES:
                    if final_stats[table]['sqlite'] != final_stats[table]['mariadb']:
                        self.log(f"  ⚠️ {table}: SQLite={final_stats[table]['sqlite']}, MariaDB={final_stats[table]['mariadb']}", 'WARNING')
                        verification_passed = False
                    else:
                        self.log(f"  ✅ {table}: {final_stats[table]['sqlite']} rows")

                if verification_passed:
                    self.log("✅ All tables verified successfully!", 'SUCCESS')
                else:
                    self.log("⚠️ Some tables may not have synchronized correctly", 'WARNING')

            # Cleanup connections
            sqlite_conn.close()
            mariadb_conn.close()

        except Exception as e:
            self.log(f"Sync failed: {e}", 'ERROR')
            self.stats['errors_encountered'] += 1
            return 1

        finally:
            # Calculate duration
            end_time = datetime.now()
            self.stats['sync_duration'] = (end_time - start_time).total_seconds()

            # Final summary
            self.log("\n" + "=" * 60)
            mode_text = "DRY-RUN COMPLETED" if self.dry_run else "SYNC COMPLETED"
            self.log(f"🎉 {mode_text}", 'SUCCESS')
            self.log(f"Duration: {self.stats['sync_duration']:.2f} seconds")
            self.log(f"Tables processed: {self.stats['tables_processed']}")

            if not self.dry_run:
                self.log(f"Rows synchronized: {self.stats['rows_synchronized']}")
            else:
                self.log(f"Changes detected: {total_changes}")

            if self.stats['errors_encountered'] > 0:
                self.log(f"Errors: {self.stats['errors_encountered']}", 'WARNING')

            self.log(f"Log saved to: {self.log_file}")

        return 0 if self.stats['errors_encountered'] == 0 else 1

def main():
    """Main command-line interface"""
    global SQLITE_DB_PATH

    parser = argparse.ArgumentParser(
        description='Cruise Logs Database Synchronization Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  %(prog)s status                    # Show sync status
  %(prog)s --dry-run                # Preview changes without applying
  %(prog)s                          # Sync SQLite to MariaDB
  %(prog)s --direction auto         # Auto-detect sync direction (future)
  %(prog)s --db-path "C:\\Users\\lake\\Cruise_Logs\\Cruise_Logs.db"

DATABASE PATH RESOLUTION (first match wins):
  1. --db-path command line argument
  2. CRUISE_LOGS_DB_PATH environment variable
  3. OS default:
       Windows:      ~\\Cruise_Logs\\Cruise_Logs.db
       macOS/Linux:  ~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db

  Current resolved path: {}

MariaDB: atlas_adm@cutter.pmel.noaa.gov/Cruise_Logs

The tool synchronizes oceanographic research data between your local SQLite
database and the remote MariaDB database on PMEL's cutter server.
        """.format(SQLITE_DB_PATH)
    )

    parser.add_argument('command', nargs='?', default='sync',
                      choices=['sync', 'status', 'help'],
                      help='Command to execute (default: sync)')

    parser.add_argument('--dry-run', action='store_true',
                      help='Preview changes without applying them')

    parser.add_argument('--direction', choices=['auto', 'to-mariadb', 'to-sqlite'],
                      default='to-mariadb',
                      help='Sync direction (default: to-mariadb)')

    parser.add_argument('--log-file',
                      help='Custom log file path')

    parser.add_argument('--tables', nargs='+',
                      help='Specific tables to sync (default: all)')

    parser.add_argument('--db-path',
                      help='Path to the SQLite database file (overrides CRUISE_LOGS_DB_PATH '
                           'env var and the OS-specific default)')

    args = parser.parse_args()

    if args.command == 'help':
        parser.print_help()
        return 0

    # Allow overriding the database path from the command line
    if args.db_path:
        SQLITE_DB_PATH = os.path.expanduser(os.path.expandvars(args.db_path))

    # Initialize sync application
    sync_app = CruiseLogsSync(dry_run=args.dry_run, log_file=args.log_file)

    # Override tables if specified
    if args.tables:
        global SYNC_TABLES
        SYNC_TABLES = [t for t in args.tables if t in SYNC_TABLES]
        if not SYNC_TABLES:
            sync_app.log("❌ No valid tables specified", 'ERROR')
            return 1

    # Execute command
    if args.command == 'status':
        return sync_app.show_status()
    elif args.command == 'sync':
        if args.direction != 'to-mariadb':
            sync_app.log("❌ Only SQLite → MariaDB sync is currently supported", 'ERROR')
            return 1
        return sync_app.sync_to_mariadb()

    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️ Sync interrupted by user (Ctrl+C)")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
