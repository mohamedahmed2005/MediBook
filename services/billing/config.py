
import os
import sys
import doctor.config as doctor_config
import patient.config as patient_config

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

from db_config import DB_CONFIG

SERVICE_NAME = "Billing Service"
SERVICE_PORT = 5003

# Team number
TEAM_NUMBER = 3

# Team-specific billing parameters
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"
BOOKING_FEE = 20 + TEAM_NUMBER
LOYALTY_THRESHOLD = 3 + (TEAM_NUMBER % 3)
LOYALTY_DISCOUNT = 0.10

# MySQL database configuration is imported from db_config

# Other microservices
DOCTOR_SERVICE_URL = f"http://127.0.0.1:{doctor_config.SERVICE_PORT}"
PATIENT_SERVICE_URL = f"http://127.0.0.1:{patient_config.SERVICE_PORT}"

# Timeout in seconds
REQUEST_TIMEOUT = 3
