import os
import sys

SERVICES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_DIR not in sys.path:
    sys.path.insert(0, SERVICES_DIR)

from db_config import DB_CONFIG

SERVICE_NAME = "Doctor Service"
SERVICE_PORT = 5002

TEAM_NUMBER = 3
