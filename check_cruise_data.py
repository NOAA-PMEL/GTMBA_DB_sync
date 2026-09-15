#!/usr/bin/env python3
"""Check all data related to a specific cruise in both databases"""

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

# Tables to check for cruise-related data
RELATED_TABLES = [
    ('spool_inventory', 'Cruise'),
    ('deployments_normalized', 'Cruise'),
    ('recoveries_normalized', 'Cruise'),
    ('releases', 'Cruise'),
    ('repair_normalized', 'Cruise'),
    ('nylon_deployment', 'Cruise'),
    ('nylon_recovery', 'Cruise'),
    ('adcp_dep', 'Cruise'),
    ('adcp_rec', 'Cruise'),
    ('adcp_rec2', 'Cruise')
]

def check_cruise_data(cruise_name='PI1-22-TH'):
    """Check all tables for data related to the cruise"""
    
    print(f"\n{'='*80}")
    print(f"Checking data for cruise: {cruise_name}")
    print(f"{'='*80}\n")
    
    # Connect to SQLite
    sqlite_conn = sqlite3.connect(SQLITE_DB_PATH)
    sqlite_cursor = sqlite_conn.cursor()
    
    # Connect to MariaDB
    password = getpass("Enter MariaDB password: ")
    mariadb_conn = pymysql.connect(
        host=MARIADB_CONFIG['host'],
        user=MARIADB_CONFIG['user'],
        password=password,
        database=MARIADB_CONFIG['database'],
        charset=MARIADB_CONFIG['charset']
    )
    mariadb_cursor = mariadb_conn.cursor()
    
    discrepancies = []
    
    for table, column in RELATED_TABLES:
        try:
            # Check SQLite
            sqlite_cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} = ?", (cruise_name,))
            sqlite_count = sqlite_cursor.fetchone()[0]
            
            # Check MariaDB
            mariadb_cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} = %s", (cruise_name,))
            mariadb_count = mariadb_cursor.fetchone()[0]
            
            status = "✅" if sqlite_count == mariadb_count else "❌"
            print(f"{status} {table:30s} | SQLite: {sqlite_count:4d} | MariaDB: {mariadb_count:4d}", end="")
            
            if sqlite_count != mariadb_count:
                diff = sqlite_count - mariadb_count
                print(f" | DIFF: {diff:+d}")
                discrepancies.append({
                    'table': table,
                    'sqlite': sqlite_count,
                    'mariadb': mariadb_count,
                    'diff': diff
                })
            else:
                print()
                
        except Exception as e:
            print(f"⚠️  {table:30s} | Error: {e}")
    
    sqlite_conn.close()
    mariadb_conn.close()
    
    # Summary
    print(f"\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}\n")
    
    if discrepancies:
        print(f"❌ Found {len(discrepancies)} table(s) with discrepancies:\n")
        for d in discrepancies:
            print(f"  • {d['table']}: {d['sqlite']} rows in SQLite vs {d['mariadb']} in MariaDB ({d['diff']:+d})")
        print("\n💡 These discrepancies should have been caught by the sync!")
    else:
        print("✅ All tables are in sync for this cruise")

if __name__ == '__main__':
    import sys
    cruise = sys.argv[1] if len(sys.argv) > 1 else 'PI1-22-TH'
    check_cruise_data(cruise)
