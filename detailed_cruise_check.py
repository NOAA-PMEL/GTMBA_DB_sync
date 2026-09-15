#!/usr/bin/env python3
"""Detailed comparison of recent cruises in both databases"""

import sqlite3
import pymysql
from getpass import getpass
import os
from datetime import datetime

SQLITE_DB_PATH = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}

def main():
    print("=" * 80)
    print("Recent Cruises Comparison (last 10)")
    print("=" * 80)
    
    # Connect to SQLite
    sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
    sqlite_cursor = sqlite_conn.cursor()
    
    # Connect to MariaDB
    password = getpass("\nEnter MariaDB password: ")
    mariadb_conn = pymysql.connect(
        host=MARIADB_CONFIG['host'],
        user=MARIADB_CONFIG['user'],
        password=password,
        database=MARIADB_CONFIG['database'],
        charset=MARIADB_CONFIG['charset']
    )
    mariadb_cursor = mariadb_conn.cursor()
    
    # Get recent cruises from SQLite
    print("\n📊 Last 10 cruises in SQLite (sorted by updated_at):")
    print("-" * 80)
    sqlite_cursor.execute("""
        SELECT id, Cruise, Beginning_Date, created_at, updated_at 
        FROM Cruise_Info 
        ORDER BY updated_at DESC 
        LIMIT 10
    """)
    sqlite_cruises = sqlite_cursor.fetchall()
    
    for cruise in sqlite_cruises:
        print(f"ID: {cruise[0]:3d} | {cruise[1]:15s} | Start: {cruise[2]:12s} | Updated: {cruise[4]}")
    
    # Get recent cruises from MariaDB
    print("\n📊 Last 10 cruises in MariaDB (sorted by updated_at):")
    print("-" * 80)
    mariadb_cursor.execute("""
        SELECT id, Cruise, Beginning_Date, created_at, updated_at 
        FROM Cruise_Info 
        ORDER BY updated_at DESC 
        LIMIT 10
    """)
    mariadb_cruises = mariadb_cursor.fetchall()
    
    for cruise in mariadb_cruises:
        print(f"ID: {cruise[0]:3d} | {cruise[1]:15s} | Start: {str(cruise[2]):12s} | Updated: {cruise[4]}")
    
    # Compare counts
    sqlite_cursor.execute("SELECT COUNT(*) FROM Cruise_Info")
    sqlite_count = sqlite_cursor.fetchone()[0]
    
    mariadb_cursor.execute("SELECT COUNT(*) FROM Cruise_Info")
    mariadb_count = mariadb_cursor.fetchone()[0]
    
    print(f"\n📈 Total counts:")
    print(f"  SQLite:  {sqlite_count}")
    print(f"  MariaDB: {mariadb_count}")
    
    if sqlite_count != mariadb_count:
        print(f"\n⚠️  DISCREPANCY: {sqlite_count - mariadb_count:+d} rows difference")
        
        # Find which cruises are missing
        sqlite_cursor.execute("SELECT id FROM Cruise_Info ORDER BY id")
        sqlite_ids = set(row[0] for row in sqlite_cursor.fetchall())
        
        mariadb_cursor.execute("SELECT id FROM Cruise_Info ORDER BY id")
        mariadb_ids = set(row[0] for row in mariadb_cursor.fetchall())
        
        only_sqlite = sqlite_ids - mariadb_ids
        only_mariadb = mariadb_ids - sqlite_ids
        
        if only_sqlite:
            print(f"\n📥 Cruises only in SQLite (IDs): {sorted(only_sqlite)}")
            for cruise_id in sorted(only_sqlite):
                sqlite_cursor.execute("SELECT Cruise FROM Cruise_Info WHERE id = ?", (cruise_id,))
                cruise_name = sqlite_cursor.fetchone()[0]
                print(f"  • ID {cruise_id}: {cruise_name}")
        
        if only_mariadb:
            print(f"\n📤 Cruises only in MariaDB (IDs): {sorted(only_mariadb)}")
    else:
        print("\n✅ Row counts match!")
    
    sqlite_conn.close()
    mariadb_conn.close()

if __name__ == '__main__':
    main()
