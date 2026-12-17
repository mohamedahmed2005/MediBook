"""Serve doctor records and safely reserve or release appointment slots."""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import re
import sys

import mysql.connector
from flask import Flask, jsonify, request

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import config
import models
from Common.errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_PATTERN = re.compile(r"^\d{2}:\d{2}(:\d{2})?$")
VALID_SLOT_STATUSES = ("AVAILABLE", "BOOKED")
MAX_CONSULTATION_FEE = Decimal("99999999.99")


@app.errorhandler(mysql.connector.Error)
def handle_database_error(_err):
    """Return a clean 503 error without exposing database internals."""
    return error_response(
        "SERVICE_UNAVAILABLE",
        "Database service is temporarily unavailable",
        503,
    )


def parse_positive_int(raw_value, field_name):
    """Validate and parse a positive ASCII integer path/query parameter."""
    if (
        not isinstance(raw_value, str)
        or not raw_value.isascii()
        or not raw_value.isdigit()
        or int(raw_value) <= 0
    ):
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} must be a positive integer",
            400,
        )
    return int(raw_value), None


def require_json_object():
    """Parse and validate that the request body is a JSON object."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, error_response(
            "VALIDATION_ERROR",
            "Request body must be a valid JSON object",
            400,
        )
    return data, None


def validate_required_string(data, field_name, max_length):
    """Validate a required non-empty string field with a maximum length."""
    value = data.get(field_name)
    if not isinstance(value, str) or not value.strip():
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} is required and must be a non-empty string",
            400,
        )
    cleaned = value.strip()
    if len(cleaned) > max_length:
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} must not exceed {max_length} characters",
            400,
        )
    return cleaned, None


def validate_room(value):
    """Validate optional room field (None or string up to 20 chars)."""
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, error_response(
            "VALIDATION_ERROR",
            "room must be a string or null",
            400,
        )
    cleaned = value.strip()
    if not cleaned:
        return None, None
    if len(cleaned) > 20:
        return None, error_response(
            "VALIDATION_ERROR",
            "room must not exceed 20 characters",
            400,
        )
    return cleaned, None


def validate_fee(raw_fee):
    """Validate consultation_fee as a positive DECIMAL(10, 2) value."""
    if raw_fee is None or isinstance(raw_fee, bool):
        return None, error_response(
            "VALIDATION_ERROR",
            "consultation_fee must be a positive number",
            400,
        )
    try:
        fee = Decimal(str(raw_fee))
    except (InvalidOperation, ValueError, TypeError):
        return None, error_response(
            "VALIDATION_ERROR",
            "consultation_fee must be a valid number",
            400,
        )

    if not fee.is_finite() or fee <= 0 or fee > MAX_CONSULTATION_FEE:
        return None, error_response(
            "VALIDATION_ERROR",
            "consultation_fee must be greater than 0 and fit DECIMAL(10,2)",
            400,
        )
    return fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), None


def validate_date_str(raw_date, field_name="date"):
    """Validate a YYYY-MM-DD date string."""
    if not isinstance(raw_date, str) or not DATE_PATTERN.fullmatch(raw_date.strip()):
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} must be in YYYY-MM-DD format",
            400,
        )
    cleaned = raw_date.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError:
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} is not a valid calendar date",
            400,
        )
    return cleaned, None


def validate_time_str(raw_time, field_name="start_time"):
    """Validate an HH:MM (or HH:MM:SS) time string and normalize to HH:MM:SS."""
    if not isinstance(raw_time, str) or not TIME_PATTERN.fullmatch(raw_time.strip()):
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} must be in HH:MM format",
            400,
        )
    cleaned = raw_time.strip()
    fmt = "%H:%M:%S" if len(cleaned) == 8 else "%H:%M"
    try:
        parsed = datetime.strptime(cleaned, fmt)
    except ValueError:
        return None, error_response(
            "VALIDATION_ERROR",
            f"{field_name} is not a valid time",
            400,
        )
    return parsed.strftime("%H:%M:%S"), None


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP",
        "endpoints": [
            "GET /health",
            "GET /api/doctors",
            "POST /api/doctors",
            "GET /api/doctors/<doctor_id>",
            "PUT /api/doctors/<doctor_id>",
            "DELETE /api/doctors/<doctor_id>",
            "GET /api/doctors/<doctor_id>/slots",
            "POST /api/doctors/<doctor_id>/slots",
            "GET /api/slots/<slot_id>",
            "PUT /api/slots/<slot_id>/reserve",
            "PUT /api/slots/<slot_id>/release",
            "DELETE /api/slots/<slot_id>",
        ],
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "doctor", "status": "UP"}), 200


@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    specialty = request.args.get("specialty")
    cleaned_specialty = specialty.strip() if isinstance(specialty, str) else None
    doctors = models.list_doctors(cleaned_specialty or None)
    return jsonify(doctors), 200


@app.route("/api/doctors", methods=["POST"])
def create_doctor():
    data, err = require_json_object()
    if err:
        return err

    name, err = validate_required_string(data, "name", 100)
    if err:
        return err

    specialty, err = validate_required_string(data, "specialty", 50)
    if err:
        return err

    fee, err = validate_fee(data.get("consultation_fee"))
    if err:
        return err

    room, err = validate_room(data.get("room"))
    if err:
        return err

    doctor = models.create_doctor(name, specialty, fee, room)
    return jsonify(doctor), 201


@app.route("/api/doctors/<raw_doctor_id>", methods=["GET"])
def get_doctor(raw_doctor_id):
    doctor_id, err = parse_positive_int(raw_doctor_id, "doctor_id")
    if err:
        return err

    doctor = models.get_doctor(doctor_id)
    if doctor is None:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    return jsonify(doctor), 200


@app.route("/api/doctors/<raw_doctor_id>", methods=["PUT"])
def update_doctor(raw_doctor_id):
    doctor_id, err = parse_positive_int(raw_doctor_id, "doctor_id")
    if err:
        return err

    data, err = require_json_object()
    if err:
        return err

    updates = {}
    if "name" in data:
        name, err = validate_required_string(data, "name", 100)
        if err:
            return err
        updates["name"] = name

    if "specialty" in data:
        specialty, err = validate_required_string(data, "specialty", 50)
        if err:
            return err
        updates["specialty"] = specialty

    if "consultation_fee" in data:
        fee, err = validate_fee(data.get("consultation_fee"))
        if err:
            return err
        updates["consultation_fee"] = fee

    if "room" in data:
        room, err = validate_room(data.get("room"))
        if err:
            return err
        updates["room"] = room

    if not updates:
        return error_response(
            "VALIDATION_ERROR",
            "At least one updatable field (name, specialty, consultation_fee, room) is required",
            400,
        )

    doctor = models.update_doctor(doctor_id, updates)
    if doctor is None:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    return jsonify(doctor), 200


@app.route("/api/doctors/<raw_doctor_id>", methods=["DELETE"])
def delete_doctor(raw_doctor_id):
    doctor_id, err = parse_positive_int(raw_doctor_id, "doctor_id")
    if err:
        return err

    try:
        deleted = models.delete_doctor(doctor_id)
    except mysql.connector.IntegrityError:
        return error_response(
            "INVALID_STATUS",
            f"Cannot delete doctor {doctor_id} while slots exist for this doctor",
            409,
        )

    if not deleted:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    return jsonify({"message": f"Doctor {doctor_id} deleted", "doctor_id": doctor_id}), 200


@app.route("/api/doctors/<raw_doctor_id>/slots", methods=["GET"])
def get_doctor_slots(raw_doctor_id):
    doctor_id, err = parse_positive_int(raw_doctor_id, "doctor_id")
    if err:
        return err

    slot_date = None
    raw_date = request.args.get("date")
    if raw_date is not None and raw_date.strip() != "":
        slot_date, err = validate_date_str(raw_date, "date")
        if err:
            return err

    slots = models.list_available_slots(doctor_id, slot_date)
    if slots is None:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    return jsonify(slots), 200


@app.route("/api/doctors/<raw_doctor_id>/slots", methods=["POST"])
def create_doctor_slot(raw_doctor_id):
    doctor_id, err = parse_positive_int(raw_doctor_id, "doctor_id")
    if err:
        return err

    data, err = require_json_object()
    if err:
        return err

    slot_date, err = validate_date_str(data.get("slot_date"), "slot_date")
    if err:
        return err

    start_time, err = validate_time_str(data.get("start_time"), "start_time")
    if err:
        return err

    status = data.get("status", "AVAILABLE")
    if not isinstance(status, str) or status not in VALID_SLOT_STATUSES:
        return error_response(
            "VALIDATION_ERROR",
            "status must be 'AVAILABLE' or 'BOOKED'",
            400,
        )

    try:
        slot = models.create_slot(doctor_id, slot_date, start_time, status)
    except mysql.connector.IntegrityError:
        return error_response(
            "INVALID_STATUS",
            f"Slot already exists for doctor {doctor_id} on {slot_date} at {start_time[:5]}",
            409,
        )

    if slot is None:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    return jsonify(slot), 201


@app.route("/api/slots/<raw_slot_id>", methods=["GET"])
def get_slot(raw_slot_id):
    slot_id, err = parse_positive_int(raw_slot_id, "slot_id")
    if err:
        return err

    slot = models.get_slot(slot_id)
    if slot is None:
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    return jsonify(slot), 200


@app.route("/api/slots/<raw_slot_id>/reserve", methods=["PUT"])
def reserve_slot(raw_slot_id):
    slot_id, err = parse_positive_int(raw_slot_id, "slot_id")
    if err:
        return err

    outcome, slot = models.reserve_slot(slot_id)
    if outcome == "NOT_FOUND":
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    if outcome == "SLOT_NOT_AVAILABLE":
        return error_response(
            "SLOT_NOT_AVAILABLE",
            f"Slot {slot_id} is already booked",
            409,
        )
    return jsonify(slot), 200


@app.route("/api/slots/<raw_slot_id>/release", methods=["PUT"])
def release_slot(raw_slot_id):
    slot_id, err = parse_positive_int(raw_slot_id, "slot_id")
    if err:
        return err

    outcome, slot = models.release_slot(slot_id)
    if outcome == "NOT_FOUND":
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    if outcome == "INVALID_STATUS":
        return error_response(
            "INVALID_STATUS",
            f"Slot {slot_id} is not currently booked",
            409,
        )
    return jsonify(slot), 200


@app.route("/api/slots/<raw_slot_id>", methods=["DELETE"])
def delete_slot(raw_slot_id):
    slot_id, err = parse_positive_int(raw_slot_id, "slot_id")
    if err:
        return err

    outcome = models.delete_slot(slot_id)
    if outcome == "NOT_FOUND":
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    if outcome == "INVALID_STATUS":
        return error_response(
            "INVALID_STATUS",
            f"Cannot delete slot {slot_id} while it is booked",
            409,
        )
    return jsonify({"message": f"Slot {slot_id} deleted", "slot_id": slot_id}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=config.SERVICE_PORT, debug=False)
