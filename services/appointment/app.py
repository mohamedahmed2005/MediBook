import os
import sys
from datetime import datetime
import mysql.connector
import requests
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

from config import (
    DB_CONFIG,
    DOCTOR_SERVICE_URL,
    REQUEST_TIMEOUT,
    SERVICE_NAME,
    SERVICE_PORT,
    TEAM_NUMBER,
)
from db_connector import get_db_connection
from errors import ServiceUnavailable, error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)

# A database that is down is also "a service we depend on is unavailable"
@app.errorhandler(mysql.connector.Error)
def handle_db_error(_err):
    return error_response(
        "SERVICE_UNAVAILABLE", "Database is temporarily unavailable", 503
    )

# Helpers
def serialize_appointment(row):
    """Convert a DB row (dict) into JSON-safe appointment data."""
    return {
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "doctor_id": row["doctor_id"],
        "slot_id": row["slot_id"],
        "reason": row["reason"],
        "status": row["status"],
        "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S") if row["created_at"] else None,
        "updated_at": row["updated_at"].strftime("%Y-%m-%d %H:%M:%S") if row["updated_at"] else None,
    }


def parse_positive_int(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def fetch_appointments(where_sql, params):
    """Run a SELECT on our own appointments table. where_sql is a fixed string."""
    conn = cursor = None
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            f"SELECT * FROM appointments WHERE {where_sql} "
            "ORDER BY created_at DESC, appointment_id DESC",
            params,
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


# Health
@app.get("/health")
def health():
    return jsonify({
        "service": SERVICE_NAME,
        "status": "UP",
        "team": TEAM_NUMBER,
    }), 200


# GET endpoints
@app.get("/api/appointments/<int:appointment_id>")
def get_appointment(appointment_id):
    rows = fetch_appointments("appointment_id = %s", (appointment_id,))
    if not rows:
        return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
    return jsonify(serialize_appointment(rows[0])), 200


@app.get("/api/appointments")
def list_appointments():
    patient_id_raw = request.args.get("patient_id")
    doctor_id_raw = request.args.get("doctor_id")
    date_raw = request.args.get("date")

    # Mode 1: a patient's appointments (Phase 2)
    if patient_id_raw is not None:
        patient_id = parse_positive_int(patient_id_raw)
        if patient_id is None:
            return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
        rows = fetch_appointments("patient_id = %s", (patient_id,))
        return jsonify([serialize_appointment(r) for r in rows]), 200

    # Mode 2: doctor dashboard, F1 (Phase 3)
    if doctor_id_raw is not None:
        doctor_id = parse_positive_int(doctor_id_raw)
        if doctor_id is None:
            return error_response("VALIDATION_ERROR", "doctor_id must be a positive integer", 400)
        if date_raw is not None:
            try:
                datetime.strptime(date_raw, "%Y-%m-%d")
            except ValueError:
                return error_response("VALIDATION_ERROR", "date must be YYYY-MM-DD", 400)

        appointments = [
            serialize_appointment(r)
            for r in fetch_appointments("doctor_id = %s", (doctor_id,))
        ]
        if date_raw is None:
            return jsonify(appointments), 200

        # The appointments table has no date column, so ask Doctor & Schedule
        # for each slot and keep the appointments on the requested date.
        result = []
        for appt in appointments:
            try:
                resp = requests.get(
                    f"{DOCTOR_SERVICE_URL}/api/slots/{appt['slot_id']}",
                    timeout=REQUEST_TIMEOUT,
                )
            except requests.exceptions.RequestException:
                raise ServiceUnavailable()
            if resp.status_code != 200:
                continue
            slot = resp.json()
            if slot.get("slot_date") == date_raw:
                appt["slot_date"] = slot["slot_date"]
                appt["start_time"] = slot["start_time"]
                result.append(appt)
        return jsonify(result), 200

    return error_response("VALIDATION_ERROR", "patient_id is required", 400)


# Person 2: book / cancel / complete go here


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=SERVICE_PORT, debug=True)