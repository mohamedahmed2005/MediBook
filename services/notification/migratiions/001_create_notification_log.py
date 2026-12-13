import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVICE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
PROJECT_ROOT = os.path.abspath(os.path.join(SERVICE_DIR, "..", ".."))
COMMON_DIR = os.path.join(PROJECT_ROOT, "Common")

for path in (CURRENT_DIR, SERVICE_DIR, COMMON_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from config import DB_CONFIG
from db_connector import get_db_connection
from models import create_tables


def run_migration():
    conn = None
    cursor = None
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor()
        create_tables(cursor)
        conn.commit()
        print("Migration 001_create_notification_log applied successfully.")
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    run_migration()