import re
import sys
from pathlib import Path

import mysql.connector
import requests
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

import config
from flask_cors import CORS

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Common.db_connector import get_db_connection as connect_db
from Common.errors import (
    ServiceUnavailable,
    error_response,
    register_error_handlers,
)

app = Flask(__name__)
register_error_handlers(app)
CORS(app)

PHONE_PATTERN = re.compile(r"01\d{9}")


def call_service(method, url, **kwargs):
    """Call another service. Any connection problem or 5xx becomes a 503."""
    try:
        response = requests.request(method, url, timeout=config.REQUEST_TIMEOUT, **kwargs)
    except requests.RequestException:
        raise ServiceUnavailable()
    if response.status_code >= 500:
        raise ServiceUnavailable()
    return response


def get_connection():
    return connect_db(config.DB_CONFIG)


def query_one(sql, params=()):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        row = cursor.fetchone()
        cursor.close()
        return row
    finally:
        conn.close()


def execute_write(sql, params=()):
    """Run INSERT/UPDATE, commit, and return (rowcount, lastrowid)."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        result = (cursor.rowcount, cursor.lastrowid)
        cursor.close()
        return result
    finally:
        conn.close()


def find_patient(patient_id):
    return query_one(
        "SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits "
        "FROM patients WHERE patient_id = %s",
        (patient_id,),
    )


def patient_json(row):
    """Public patient profile. password_hash is never included."""
    return {
        "patient_id": row["patient_id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "insurance_plan_code": row["insurance_plan_code"],
        "completed_visits": row["completed_visits"],
    }


def text_value(data, key):
    value = data.get(key)
    return value.strip() if isinstance(value, str) else ""


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP",
        "endpoints": [
            "GET /health",
            "POST /api/patients/register",
            "POST /api/patients/login",
            "GET /api/patients/<patient_id>",
            "GET /api/patients/<patient_id>/appointments",
            "PUT /api/patients/<patient_id>/visits",
        ],
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"}), 200


@app.route("/api/patients/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = text_value(data, "name")
    email = text_value(data, "email").lower()
    phone = text_value(data, "phone")
    password = data.get("password")
    password = password if isinstance(password, str) else ""
    plan_code = data.get("insurance_plan_code")

    if not name:
        return error_response("VALIDATION_ERROR", "Name is required", 400)
    if "@" not in email:
        return error_response("VALIDATION_ERROR", "Email must contain @", 400)
    if not PHONE_PATTERN.fullmatch(phone):
        return error_response("VALIDATION_ERROR", "Phone must be 11 digits starting with 01", 400)
    if len(password) < 6:
        return error_response("VALIDATION_ERROR", "Password must be at least 6 characters", 400)

    if isinstance(plan_code, str):
        plan_code = plan_code.strip().upper()
    if plan_code in (None, ""):
        plan_code = None
    elif not isinstance(plan_code, str):
        return error_response("VALIDATION_ERROR", "insurance_plan_code must be a string", 400)
    else:
        # Check the plan with the Billing Service
        plan_response = call_service(
            "GET", f"{config.BILLING_SERVICE_URL}/api/billing/plans/{plan_code}"
        )
        if plan_response.status_code == 404:
            return error_response("VALIDATION_ERROR", f"Insurance plan '{plan_code}' does not exist", 400)
        if plan_response.status_code != 200:
            raise ServiceUnavailable()

    if query_one("SELECT patient_id FROM patients WHERE email = %s", (email,)):
        return error_response("EMAIL_EXISTS", "An account with this email already exists", 409)

    try:
        _, new_id = execute_write(
            "INSERT INTO patients (name, email, phone, password_hash, insurance_plan_code) "
            "VALUES (%s, %s, %s, %s, %s)",
            (name, email, phone, generate_password_hash(password), plan_code),
        )
    except mysql.connector.IntegrityError:
        # Another request registered the same email at the same time
        return error_response("EMAIL_EXISTS", "An account with this email already exists", 409)

    return jsonify(patient_json(find_patient(new_id))), 201


@app.route("/api/patients/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = text_value(data, "email").lower()
    password = data.get("password")
    password = password if isinstance(password, str) else ""

    if not email or not password:
        return error_response("VALIDATION_ERROR", "Email and password are required", 400)

    row = query_one(
        "SELECT patient_id, name, password_hash FROM patients WHERE email = %s",
        (email,),
    )
    if row is None or not check_password_hash(row["password_hash"], password):
        return error_response("INVALID_CREDENTIALS", "Wrong email or password", 401)

    return jsonify({"patient_id": row["patient_id"], "name": row["name"]}), 200


@app.route("/api/patients/<int:patient_id>", methods=["GET"])
def get_patient(patient_id):
    row = find_patient(patient_id)
    if row is None:
        return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)
    return jsonify(patient_json(row)), 200


@app.route("/api/patients/<int:patient_id>/appointments", methods=["GET"])
def get_patient_appointments(patient_id):
    row = find_patient(patient_id)
    if row is None:
        return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)

    appt_response = call_service(
        "GET",
        f"{config.APPOINTMENT_SERVICE_URL}/api/appointments",
        params={"patient_id": patient_id},
    )
    if appt_response.status_code != 200:
        raise ServiceUnavailable()

    appointments = appt_response.json()
    result = patient_json(row)
    result["appointments"] = appointments
    return jsonify(result), 200


@app.route("/api/patients/<int:patient_id>/visits", methods=["PUT"])
def add_visit(patient_id):
    rowcount, _ = execute_write(
        "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
        (patient_id,),
    )
    if rowcount == 0:
        return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)

    return jsonify(patient_json(find_patient(patient_id))), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=config.SERVICE_PORT, debug=False)