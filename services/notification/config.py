import os
import sys
import appointment.config as appointment_config
import doctor.config as doctor_config
import patient.config as patient_config
import billing.config as billing_config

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
    "MEDIBOOK_APPOINTMENT_SERVICE_URL", f"http://127.0.0.1:{appointment_config.SERVICE_PORT}"
)
DOCTOR_SERVICE_URL = os.environ.get(
    "MEDIBOOK_DOCTOR_SERVICE_URL", f"http://127.0.0.1:{doctor_config.SERVICE_PORT}"
)
BILLING_SERVICE_URL = os.environ.get(
    "MEDIBOOK_BILLING_SERVICE_URL", f"http://127.0.0.1:{billing_config.SERVICE_PORT}"
)
PATIENT_SERVICE_URL = os.environ.get(
    "MEDIBOOK_PATIENT_SERVICE_URL", f"http://127.0.0.1:{patient_config.SERVICE_PORT}"
)
