#!/usr/bin/env python3
"""Check for PI1-22-TH cruise in both databases"""

import sqlite3
import pymysql
from getpass import getpass
import os

# Configuration
SQLITE_DB_PATH = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}

def check_sqlite():
    """Check SQLite database for PI1-22-TH"""
    print("\n🔍 Checking LOCAL SQLite database...")
    print(f"Database: {SQLITE_DB_PATH}")
    
    if not os.path.exists(SQLITE_DB_PATH):
        print(f"❌ Database not found at {SQLITE_DB_PATH}")
        return None
    
    conn = sqlite3.connect(SQLITE_DB_PATH)
    cursor = conn.cursor()
    
    # Get all columns
    cursor.execute("PRAGMA table_info(Cruise_Info)")
    columns = [col[1] for col in cursor.fetchall()]
    print(f"Columns: {', '.join(columns)}")
    
    # Search for the cruise
    cursor.execute("SELECT * FROM Cruise_Info WHERE Cruise LIKE '%PI1-22-TH%'")
    result = cursor.fetchone()
    
    if result:
        print("\n✅ Found in SQLite:")
        for col, val in zip(columns, result):
            print(f"  {col}: {val}")
    else:
        print("\n❌ NOT found in SQLite")
    
    # Count total rows
    cursor.execute("SELECT COUNT(*) FROM Cruise_Info")
    total = cursor.fetchone()[0]
    print(f"\nTotal Cruise_Info rows in SQLite: {total}")
    
    conn.close()
    return result

def check_mariadb():
    """Check MariaDB database for PI1-22-TH"""
    print("\n\n🔍 Checking REMOTE MariaDB database...")
    print(f"Server: {MARIADB_CONFIG['host']}")
    
    password = getpass("Enter MariaDB password: ")
    
    conn = pymysql.connect(
        host=MARIADB_CONFIG['host'],
        user=MARIADB_CONFIG['user'],
        password=password,
        database=MARIADB_CONFIG['database'],
        charset=MARIADB_CONFIG['charset']
    )
    cursor = conn.cursor()
    
    # Get all columns
    cursor.execute("DESCRIBE Cruise_Info")
    columns = [col[0] for col in cursor.fetchall()]
    print(f"Columns: {', '.join(columns)}")
    
    # Search for the cruise
    cursor.execute("SELECT * FROM Cruise_Info WHERE Cruise LIKE '%PI1-22-TH%'")
    result = cursor.fetchone()
    
    if result:
        print("\n✅ Found in MariaDB:")
        for col, val in zip(columns, result):
            print(f"  {col}: {val}")
    else:
        print("\n❌ NOT found in MariaDB")
    
    # Count total rows
    cursor.execute("SELECT COUNT(*) FROM Cruise_Info")
    total = cursor.fetchone()[0]
    print(f"\nTotal Cruise_Info rows in MariaDB: {total}")
    
    conn.close()
    return result

def main():
    print("=" * 60)
    print("PI1-22-TH Cruise Check")
    print("=" * 60)
    
    sqlite_result = check_sqlite()
    mariadb_result = check_mariadb()
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if sqlite_result and mariadb_result:
        print("✅ Cruise found in BOTH databases")
    elif sqlite_result and not mariadb_result:
        print("⚠️  Cruise found in SQLite but NOT in MariaDB")
        print("   This should trigger a sync INSERT operation")
    elif mariadb_result and not sqlite_result:
        print("⚠️  Cruise found in MariaDB but NOT in SQLite")
    else:
        print("❌ Cruise NOT found in either database")

if __name__ == '__main__':
    main()
