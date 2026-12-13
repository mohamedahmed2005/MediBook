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

from db_config import DB_CONFIG

DOCTOR_SERVICE_URL = f"http://127.0.0.1:{doctor_config.SERVICE_PORT}"
BILLING_SERVICE_URL = f"http://127.0.0.1:{billing_config.SERVICE_PORT}"
PATIENT_SERVICE_URL = f"http://127.0.0.1:{patient_config.SERVICE_PORT}"
NOTIFICATION_SERVICE_URL = f"http://127.0.0.1:{notification_config.SERVICE_PORT}"

# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3