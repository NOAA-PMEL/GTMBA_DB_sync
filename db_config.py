#!/usr/bin/env python3
"""
Shared database configuration helpers for the Cruise Logs sync tools.

Centralizes cross-platform resolution of the local SQLite database path so
that every script (sync, diagnostics, utilities) behaves consistently on
macOS, Linux, and Windows.
"""

import os
import platform

# Shared MariaDB connection settings
MARIADB_CONFIG = {
    'host': 'cutter.pmel.noaa.gov',
    'user': 'atlas_adm',
    'database': 'Cruise_Logs',
    'charset': 'utf8mb4'
}


def get_default_db_path() -> str:
    """Determine the SQLite database path for the current machine.

    Resolution order (first match wins):
      1. CRUISE_LOGS_DB_PATH environment variable (works on any OS/machine)
      2. OS-specific default:
           - Windows:      ~\\Cruise_Logs\\Cruise_Logs.db
           - macOS/Linux:  ~/NOAA-GitHub/GTMBA-Cruise_Logs/Cruise_Logs.db

    This lets each machine (Mac laptop, Windows desktop, etc.) keep its own
    database location without editing the scripts - just set
    CRUISE_LOGS_DB_PATH if your layout differs from the defaults below.
    """
    env_path = os.environ.get('CRUISE_LOGS_DB_PATH')
    if env_path:
        return os.path.expanduser(os.path.expandvars(env_path))

    if platform.system() == 'Windows':
        return os.path.expanduser(os.path.join('~', 'Cruise_Logs', 'Cruise_Logs.db'))

    return os.path.expanduser(os.path.join('~', 'NOAA-GitHub', 'GTMBA-Cruise_Logs', 'Cruise_Logs.db'))


SQLITE_DB_PATH = get_default_db_path()
