import os

SERVICE_NAME = "Patient Service"
SERVICE_PORT = 5004

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3

DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "clinic_user"),
    "password": os.environ.get("MEDIBOOK_DB_PASSWORD", "Clinic_user@123"),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}

BILLING_SERVICE_URL = "http://localhost:5003"
APPOINTMENT_SERVICE_URL = "http://localhost:5001"

# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3