import os
import sys
import mysql.connector
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
path = CURRENT_DIR
COMMON_DIR = None
while True:
    candidate = os.path.join(path, "Common")
    if os.path.isdir(candidate):
        COMMON_DIR = candidate
        break
    parent = os.path.dirname(path)
    if parent == path:
        COMMON_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", "Common"))
        break
    path = parent

if COMMON_DIR and COMMON_DIR not in sys.path:
    sys.path.insert(0, COMMON_DIR)

from config import DB_CONFIG, SERVICE_PORT, TEAM_NUMBER
from db_connector import get_db_connection


app = Flask(__name__)
@app.get("/health")
def health():
    return jsonify({
        "service": "Notification",
        "status": "UP",
        "team": TEAM_NUMBER,
    }), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=SERVICE_PORT, debug=True)