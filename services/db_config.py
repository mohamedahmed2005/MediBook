import os

_PASSWORD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db_password.txt")


def _load_db_password() -> str:
    env_password = os.environ.get("MEDIBOOK_DB_PASSWORD")
    if env_password is not None:
        return env_password
    if os.path.exists(_PASSWORD_FILE):
        with open(_PASSWORD_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "root"),
    "password": _load_db_password(),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}
