import os
import sys

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

SERVICE_NAME = "Appointment Service"
SERVICE_PORT = 5001

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3

from db_config import DB_CONFIG

DOCTOR_SERVICE_URL = "http://127.0.0.1:5002"
BILLING_SERVICE_URL = "http://127.0.0.1:5003"
PATIENT_SERVICE_URL = "http://127.0.0.1:5004"
NOTIFICATION_SERVICE_URL = "http://127.0.0.1:5005"

# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3