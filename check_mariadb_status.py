#!/usr/bin/env python3
"""
Check MariaDB table status and compare with SQLite source
"""

import pymysql
import sqlite3
import os
from getpass import getpass

def check_sqlite_tables():
    """Check SQLite database tables and row counts"""
    db_path = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")
    if not os.path.exists(db_path):
        print(f"SQLite database not found: {db_path}")
        return {}

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]

    sqlite_counts = {}
    for table in tables:
        if table == 'sqlite_sequence':
            continue
        cursor.execute(f'SELECT COUNT(*) FROM [{table}]')
        count = cursor.fetchone()[0]
        sqlite_counts[table] = count

    conn.close()
    return sqlite_counts

def check_mariadb_tables(password):
    """Check MariaDB database tables and row counts"""
    try:
        conn = pymysql.connect(
            host='cutter.pmel.noaa.gov',
            user='atlas_adm',
            password=password,
            database='Cruise_Logs',
            charset='utf8mb4'
        )
        cursor = conn.cursor()
        cursor.execute('SHOW TABLES')
        tables = [row[0] for row in cursor.fetchall()]

        mariadb_counts = {}
        for table in tables:
            cursor.execute(f'SELECT COUNT(*) FROM `{table}`')
            count = cursor.fetchone()[0]
            mariadb_counts[table] = count

        conn.close()
        return mariadb_counts

    except Exception as e:
        print(f"Error connecting to MariaDB: {e}")
        return {}

def main():
    print("🔍 CHECKING DATABASE STATUS")
    print("=" * 50)

    # Check SQLite
    print("📊 SQLite Database (Source)")
    print("-" * 30)
    sqlite_counts = check_sqlite_tables()
    total_sqlite = 0
    for table, count in sorted(sqlite_counts.items()):
        print(f"  {table}: {count:,} rows")
        total_sqlite += count
    print(f"  TOTAL: {total_sqlite:,} rows")
    print()

    # Check MariaDB
    password = getpass("Enter MariaDB password for atlas_adm@cutter.pmel.noaa.gov: ")
    print("\n🗄️  MariaDB Database (Target)")
    print("-" * 30)
    mariadb_counts = check_mariadb_tables(password)

    if not mariadb_counts:
        print("  No tables found or connection failed")
        return

    total_mariadb = 0
    for table, count in sorted(mariadb_counts.items()):
        print(f"  {table}: {count:,} rows")
        total_mariadb += count
    print(f"  TOTAL: {total_mariadb:,} rows")
    print()

    # Comparison
    print("📋 COMPARISON")
    print("-" * 20)
    success_count = 0
    empty_count = 0
    missing_count = 0

    all_tables = set(sqlite_counts.keys()) | set(mariadb_counts.keys())

    for table in sorted(all_tables):
        sqlite_count = sqlite_counts.get(table, 0)
        mariadb_count = mariadb_counts.get(table, 0)

        if table not in mariadb_counts:
            print(f"  ❌ {table}: MISSING from MariaDB (should have {sqlite_count:,} rows)")
            missing_count += 1
        elif mariadb_count == 0 and sqlite_count > 0:
            print(f"  ⚠️  {table}: EMPTY in MariaDB (should have {sqlite_count:,} rows)")
            empty_count += 1
        elif mariadb_count == sqlite_count:
            print(f"  ✅ {table}: MATCH ({mariadb_count:,} rows)")
            success_count += 1
        else:
            print(f"  🔄 {table}: MISMATCH (SQLite: {sqlite_count:,}, MariaDB: {mariadb_count:,})")

    print()
    print("📊 SUMMARY")
    print("-" * 15)
    print(f"  ✅ Successful: {success_count}")
    print(f"  ⚠️  Empty/Failed: {empty_count}")
    print(f"  ❌ Missing: {missing_count}")
    print(f"  📈 Data Coverage: {total_mariadb:,} / {total_sqlite:,} rows ({(total_mariadb/total_sqlite*100):.1f}%)")

    if empty_count > 0 or missing_count > 0:
        print()
        print("🔧 RECOMMENDED ACTIONS:")
        if empty_count > 0:
            print("  • Tables exist but are empty - likely data type/format issues during migration")
            print("  • Check the migration report for specific errors")
            print("  • May need to fix column definitions and re-run migration")
        if missing_count > 0:
            print("  • Some tables are completely missing - migration may have failed early")
            print("  • Re-run the migration script to create missing tables")

if __name__ == "__main__":
    main()
