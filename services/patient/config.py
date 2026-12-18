import os
import sys
import appointment.config as appointment_config
import billing.config as billing_config

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

from db_config import DB_CONFIG

SERVICE_NAME = "Patient Service"
SERVICE_PORT = 5004

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3

BILLING_SERVICE_URL = f"http://127.0.0.1:{billing_config.SERVICE_PORT}"
APPOINTMENT_SERVICE_URL = f"http://127.0.0.1:{appointment_config.SERVICE_PORT}"

# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3