import os
import sys

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

import doctor.config as doctor_config
import billing.config as billing_config
import patient.config as patient_config
import notification.config as notification_config

SERVICE_NAME = "Appointment Service"
SERVICE_PORT = 5001

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3

DB_CONFIG = {
    "host": os.environ.get("MEDIBOOK_DB_HOST", "localhost"),
    "port": int(os.environ.get("MEDIBOOK_DB_PORT", "3306")),
    "user": os.environ.get("MEDIBOOK_DB_USER", "root"),
    "password": os.environ.get("MEDIBOOK_DB_PASSWORD", "Mo2005hamod@"),
    "database": os.environ.get("MEDIBOOK_DB_NAME", "clinic_system"),
}

DOCTOR_SERVICE_URL = f"http://localhost:{doctor_config.SERVICE_PORT}"
BILLING_SERVICE_URL = f"http://localhost:{billing_config.SERVICE_PORT}"
PATIENT_SERVICE_URL = f"http://localhost:{patient_config.SERVICE_PORT}"
NOTIFICATION_SERVICE_URL = f"http://localhost:{notification_config.SERVICE_PORT}"

# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3