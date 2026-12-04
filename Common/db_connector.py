import os
import mysql.connector


DEFAULT_DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "root"),
    "password": os.environ.get("MEDIBOOK_DB_PASSWORD", "Mo2005hamod@"),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}


def get_db_connection(db_config=None):
    """Create and return a MySQL connection using the given config dict."""
    config = db_config if db_config is not None else DEFAULT_DB_CONFIG
    return mysql.connector.connect(**config)
