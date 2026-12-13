import os
import sys

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

from db_config import DB_CONFIG

SERVICE_NAME = "Notification Service"
SERVICE_PORT = 5005

TEAM_NUMBER = 3
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

REQUEST_TIMEOUT = 3
APPOINTMENT_SERVICE_URL = os.environ.get(
    "MEDIBOOK_APPOINTMENT_SERVICE_URL", "http://127.0.0.1:5001"
)
DOCTOR_SERVICE_URL = os.environ.get(
    "MEDIBOOK_DOCTOR_SERVICE_URL", "http://127.0.0.1:5002"
)
BILLING_SERVICE_URL = os.environ.get(
    "MEDIBOOK_BILLING_SERVICE_URL", "http://127.0.0.1:5003"
)
PATIENT_SERVICE_URL = os.environ.get(
    "MEDIBOOK_PATIENT_SERVICE_URL", "http://127.0.0.1:5004"
)
