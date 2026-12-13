import os
import sys

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

from db_config import DB_CONFIG

SERVICE_NAME = "Notification Service"
SERVICE_PORT = 5005

# Your team number T from the team registration. Replace 0 with your number.
TEAM_NUMBER = 3


# Timeout in seconds for every call to another service
REQUEST_TIMEOUT = 3