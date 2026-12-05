import os

SERVICE_NAME = "Notification Service"
SERVICE_PORT = 5005

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3

DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "root"),
    "password": os.environ.get("MEDIBOOK_DB_PASSWORD", "Mo2005hamod@"),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}


# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3