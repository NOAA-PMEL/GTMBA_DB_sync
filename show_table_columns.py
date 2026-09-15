#!/usr/bin/env python3
"""Show all column names for tables in the database"""

import sqlite3
import os

SQLITE_DB_PATH = os.path.expanduser("~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db")

TABLES = [
    'Cruise_Info',
    'spool_inventory',
    'deployments_normalized',
    'recoveries_normalized',
    'releases',
    'repair_normalized',
    'nylon_deployment',
    'nylon_recovery',
    'adcp_dep',
    'adcp_rec',
    'adcp_rec2'
]

conn = sqlite3.connect(SQLITE_DB_PATH)
cursor = conn.cursor()

for table in TABLES:
    print(f"\n{table}:")
    print("  " + "-" * 60)
    cursor.execute(f"PRAGMA table_info({table})")
    columns = cursor.fetchall()
    cruise_cols = [col[1] for col in columns if 'cruise' in col[1].lower()]
    all_cols = [col[1] for col in columns]
    
    if cruise_cols:
        print(f"  Cruise-related columns: {', '.join(cruise_cols)}")
    else:
        print(f"  No cruise-related columns found")
    print(f"  All columns: {', '.join(all_cols[:10])}" + ("..." if len(all_cols) > 10 else ""))

conn.close()
