
import os

SERVICE_NAME = "Billing Service"
SERVICE_PORT = 5003

# Team number
TEAM_NUMBER = 3

# Team-specific billing parameters
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"
BOOKING_FEE = 20 + TEAM_NUMBER
LOYALTY_THRESHOLD = 3 + (TEAM_NUMBER % 3)
LOYALTY_DISCOUNT = 0.10

# MySQL database configuration
DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "root"),
    "password": os.environ.get("MEDIBOOK_DB_PASSWORD", "Mo2005hamod@"),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}

# Other microservices
DOCTOR_SERVICE_URL = "http://localhost:5002"
PATIENT_SERVICE_URL = "http://localhost:5004"

# Timeout in seconds
REQUEST_TIMEOUT = 3
