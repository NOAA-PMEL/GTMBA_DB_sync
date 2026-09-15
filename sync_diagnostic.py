#!/usr/bin/env python3
"""
Cruise Logs Sync Diagnostic Tool
===============================

This tool helps diagnose what differences the sync tool is detecting
between your SQLite and MariaDB databases. It shows sample differences
to help you understand why rows appear to need updating.

Usage:
    python sync_diagnostic.py [table_name] [--samples N]
"""

import sys
import os
import sqlite3
import pymysql
import json
from getpass import getpass
from datetime import datetime, date
from decimal import Decimal

# Configuration
SQLITE_DB_PATH = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}

# Tables that showed differences in dry-run
TABLES_WITH_DIFFS = [
    'spool_inventory',
    'deployments_normalized',
    'recoveries_normalized',
    'releases',
    'repair_normalized',
    'nylon_deployment'
]

def normalize_value(value, is_sqlite=True):
    """Normalize values for consistent comparison (same as sync tool)"""
    if value is None:
        return 'NULL'

    # Handle datetime/date objects
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    elif isinstance(value, date):
        return value.strftime('%Y-%m-%d')

    # Handle numeric types with precision normalization
    if isinstance(value, (float, Decimal)):
        normalized = round(float(value), 6)
        if normalized == int(normalized):
            return str(int(normalized))
        return f"{normalized:.6f}".rstrip('0').rstrip('.')

    # Handle boolean types
    if isinstance(value, bool):
        return '1' if value else '0'

    # Handle JSON strings
    str_val = str(value).strip()
    if str_val.startswith(('{', '[')) and len(str_val) > 1:
        try:
            parsed = json.loads(str_val)
            return json.dumps(parsed, sort_keys=True, separators=(',', ':'))
        except json.JSONDecodeError:
            pass

    # Handle empty strings and None representations
    if str_val.lower() in ('none', 'null', ''):
        return ''

    # Normalize whitespace
    return ' '.join(str_val.split())

def get_sample_differences(sqlite_conn, mariadb_conn, table, sample_size=3):
    """Get sample rows that show differences between databases"""
    print(f"\n🔍 ANALYZING TABLE: {table}")
    print("=" * 60)

    # Get column information
    sqlite_cursor = sqlite_conn.cursor()
    mariadb_cursor = mariadb_conn.cursor()

    sqlite_cursor.execute(f"PRAGMA table_info([{table}])")
    columns = [row[1] for row in sqlite_cursor.fetchall()]

    if not columns:
        print("❌ No columns found!")
        return

    print(f"📋 Columns: {len(columns)}")
    for i, col in enumerate(columns):
        print(f"   {i+1:2d}. {col}")

    # Get sample data
    column_list = ', '.join([f'`{col}`' for col in columns])

    # Get first few rows from both databases
    sqlite_cursor.execute(f"SELECT {column_list} FROM `{table}` ORDER BY `{columns[0]}` LIMIT {sample_size}")
    sqlite_rows = sqlite_cursor.fetchall()

    print(f"\n🔄 COMPARING {len(sqlite_rows)} SAMPLE ROWS:")
    print("-" * 60)

    differences_found = 0

    for i, sqlite_row in enumerate(sqlite_rows):
        row_key = sqlite_row[0]

        # Get corresponding MariaDB row
        mariadb_cursor.execute(f"SELECT {column_list} FROM `{table}` WHERE `{columns[0]}` = %s", (row_key,))
        mariadb_row = mariadb_cursor.fetchone()

        if not mariadb_row:
            print(f"\n❌ Row {row_key} not found in MariaDB")
            continue

        print(f"\n📊 ROW {i+1}: {columns[0]} = {row_key}")
        print("-" * 40)

        row_has_diffs = False

        for col_idx, col_name in enumerate(columns):
            sqlite_val = sqlite_row[col_idx]
            mariadb_val = mariadb_row[col_idx]

            # Raw comparison
            if sqlite_val != mariadb_val:
                # Check if normalized values are different
                sqlite_norm = normalize_value(sqlite_val, True)
                mariadb_norm = normalize_value(mariadb_val, False)

                if sqlite_norm != mariadb_norm:
                    if not row_has_diffs:
                        row_has_diffs = True
                        differences_found += 1

                    print(f"  🔸 {col_name}:")
                    print(f"     SQLite:  {repr(sqlite_val)} ({type(sqlite_val).__name__})")
                    print(f"     MariaDB: {repr(mariadb_val)} ({type(mariadb_val).__name__})")
                    print(f"     Normalized SQLite:  {repr(sqlite_norm)}")
                    print(f"     Normalized MariaDB: {repr(mariadb_norm)}")
                elif sqlite_val != mariadb_val:
                    # Raw different but normalized same - show why
                    print(f"  ✓ {col_name}: Different raw, same normalized")
                    print(f"     SQLite:  {repr(sqlite_val)} → {repr(sqlite_norm)}")
                    print(f"     MariaDB: {repr(mariadb_val)} → {repr(mariadb_norm)}")

        if not row_has_diffs:
            print("  ✅ All columns match after normalization")

    print(f"\n📈 SUMMARY for {table}:")
    print(f"   Rows analyzed: {len(sqlite_rows)}")
    print(f"   Rows with real differences: {differences_found}")

    # Show checksum comparison for first row
    if sqlite_rows and mariadb_row:
        print(f"\n🔐 CHECKSUM COMPARISON (Row 1):")

        # Raw checksum
        import hashlib
        sqlite_raw = '|'.join(str(val) if val is not None else 'NULL' for val in sqlite_rows[0])
        mariadb_raw = '|'.join(str(val) if val is not None else 'NULL' for val in mariadb_row)

        sqlite_checksum = hashlib.md5(sqlite_raw.encode()).hexdigest()[:16]
        mariadb_checksum = hashlib.md5(mariadb_raw.encode()).hexdigest()[:16]

        print(f"   Raw checksums: {sqlite_checksum} vs {mariadb_checksum}")

        # Normalized checksum
        sqlite_norm_str = '|'.join(normalize_value(val, True) for val in sqlite_rows[0])
        mariadb_norm_str = '|'.join(normalize_value(val, False) for val in mariadb_row)

        sqlite_norm_checksum = hashlib.md5(sqlite_norm_str.encode()).hexdigest()[:16]
        mariadb_norm_checksum = hashlib.md5(mariadb_norm_str.encode()).hexdigest()[:16]

        print(f"   Normalized checksums: {sqlite_norm_checksum} vs {mariadb_norm_checksum}")

        if sqlite_norm_checksum != mariadb_norm_checksum:
            print(f"   🔸 Checksums differ even after normalization!")
            print(f"   SQLite string:  {sqlite_norm_str[:100]}...")
            print(f"   MariaDB string: {mariadb_norm_str[:100]}...")

    sqlite_cursor.close()
    mariadb_cursor.close()

def analyze_data_types(sqlite_conn, mariadb_conn, table):
    """Analyze data type differences between databases"""
    print(f"\n📋 DATA TYPE ANALYSIS: {table}")
    print("-" * 40)

    # SQLite schema
    sqlite_cursor = sqlite_conn.cursor()
    sqlite_cursor.execute(f"PRAGMA table_info([{table}])")
    sqlite_schema = {row[1]: row[2] for row in sqlite_cursor.fetchall()}

    # MariaDB schema
    mariadb_cursor = mariadb_conn.cursor()
    mariadb_cursor.execute(f"DESCRIBE `{table}`")
    mariadb_schema = {row[0]: row[1] for row in mariadb_cursor.fetchall()}

    print(f"{'Column':<25} {'SQLite Type':<20} {'MariaDB Type':<20} {'Match'}")
    print("-" * 75)

    for col in sqlite_schema:
        if col in mariadb_schema:
            sqlite_type = sqlite_schema[col] or 'TEXT'
            mariadb_type = mariadb_schema[col]
            match = "✓" if sqlite_type.upper() in mariadb_type.upper() else "✗"
            print(f"{col:<25} {sqlite_type:<20} {mariadb_type:<20} {match}")

    sqlite_cursor.close()
    mariadb_cursor.close()

def main():
    print("🔍 CRUISE LOGS SYNC DIAGNOSTIC TOOL")
    print("=" * 50)

    # Parse arguments
    table_filter = None
    sample_size = 3

    if len(sys.argv) > 1:
        table_filter = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == '--samples':
        sample_size = int(sys.argv[3]) if len(sys.argv) > 3 else 3

    # Check SQLite database
    if not os.path.exists(SQLITE_DB_PATH):
        print(f"❌ SQLite database not found: {SQLITE_DB_PATH}")
        return 1

    # Get MariaDB password
    mariadb_config = MARIADB_CONFIG.copy()
    mariadb_config['password'] = getpass("Enter MariaDB password: ")

    try:
        # Connect to databases
        print("\n🔗 Connecting to databases...")
        sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
        mariadb_conn = pymysql.connect(**mariadb_config)
        print("✅ Connected successfully!")

        # Determine tables to analyze
        tables_to_check = [table_filter] if table_filter else TABLES_WITH_DIFFS

        print(f"\n🎯 ANALYZING TABLES WITH DETECTED DIFFERENCES:")
        if table_filter:
            print(f"   Focus: {table_filter}")
        else:
            print(f"   Tables: {', '.join(TABLES_WITH_DIFFS)}")

        for table in tables_to_check:
            if table not in TABLES_WITH_DIFFS and not table_filter:
                continue

            try:
                get_sample_differences(sqlite_conn, mariadb_conn, table, sample_size)
                analyze_data_types(sqlite_conn, mariadb_conn, table)
            except Exception as e:
                print(f"❌ Error analyzing {table}: {e}")

        print(f"\n" + "=" * 60)
        print("🎉 DIAGNOSTIC COMPLETE")
        print(f"\n💡 COMMON CAUSES OF DIFFERENCES:")
        print("   • Data type conversions (INT ↔ TINYINT, FLOAT ↔ DOUBLE)")
        print("   • Boolean representations (0/1 ↔ true/false)")
        print("   • Timestamp formats and timezones")
        print("   • Floating point precision differences")
        print("   • Empty string vs NULL handling")
        print("   • JSON formatting differences")

        print(f"\n🔧 RECOMMENDATION:")
        print("   Run: python cruise_logs_sync.py sync")
        print("   This will update MariaDB to match SQLite exactly.")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        if 'sqlite_conn' in locals():
            sqlite_conn.close()
        if 'mariadb_conn' in locals():
            mariadb_conn.close()

    return 0

if __name__ == "__main__":
    sys.exit(main())
