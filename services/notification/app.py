"""Format appointment email/SMS messages and persist both notification logs."""

import os
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import mysql.connector
import requests
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVICES_DIR = os.path.dirname(CURRENT_DIR)
COMMON_DIR = os.path.abspath(os.path.join(SERVICES_DIR, "..", "Common"))
for path in (CURRENT_DIR, SERVICES_DIR, COMMON_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

if __package__:
    from . import config, models
else:
    import config
    import models


app = Flask(__name__)
SUPPORTED_TYPES = {"CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED"}


class ResourceNotFound(Exception):
    def __init__(self, resource):
        self.resource = resource


class ServiceUnavailable(Exception):
    pass


def error_response(code, message, status_code):
    return jsonify({"error": {"code": code, "message": message}}), status_code


@app.errorhandler(ResourceNotFound)
def handle_resource_not_found(error):
    return error_response("NOT_FOUND", f"{error.resource} not found", 404)


@app.errorhandler(ServiceUnavailable)
def handle_service_unavailable(_error):
    return error_response(
        "SERVICE_UNAVAILABLE",
        "A required service or the notification database is unavailable",
        503,
    )


@app.errorhandler(mysql.connector.Error)
def handle_database_error(_error):
    return error_response(
        "SERVICE_UNAVAILABLE", "Notification database is unavailable", 503
    )


@app.errorhandler(HTTPException)
def handle_http_exception(error):
    status_code = error.code or 500
    code = {
        400: "VALIDATION_ERROR",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
    }.get(status_code, "INTERNAL_ERROR")
    return error_response(code, error.description, status_code)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception("Unhandled notification service error: %s", error)
    return error_response(
        "INTERNAL_ERROR", "An unexpected error occurred", 500
    )


def parse_positive_int(value):
    if type(value) is int:
        return value if value > 0 else None
    if not isinstance(value, str) or not value.isdecimal():
        return None
    parsed = int(value)
    return parsed if parsed > 0 else None


def get_service_json(url, resource):
    try:
        response = requests.get(url, timeout=config.REQUEST_TIMEOUT)
    except requests.exceptions.RequestException as error:
        raise ServiceUnavailable() from error

    if response.status_code == 404:
        raise ResourceNotFound(resource)
    if response.status_code != 200:
        raise ServiceUnavailable()

    try:
        payload = response.json()
    except ValueError as error:
        raise ServiceUnavailable() from error
    if not isinstance(payload, dict):
        raise ServiceUnavailable()
    return payload


def require_id(payload, field):
    value = payload.get(field)
    if type(value) is not int or value <= 0:
        raise ServiceUnavailable()
    return value


def require_text(payload, field):
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ServiceUnavailable()
    return value.strip()


def format_slot_date(value):
    if not isinstance(value, str):
        raise ServiceUnavailable()
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as error:
        raise ServiceUnavailable() from error
    if parsed.strftime("%Y-%m-%d") != value:
        raise ServiceUnavailable()
    return value


def format_slot_time(value):
    if not isinstance(value, str):
        raise ServiceUnavailable()
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, pattern).strftime("%H:%M")
        except ValueError:
            continue
    raise ServiceUnavailable()


def format_money(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ServiceUnavailable()
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise InvalidOperation()
        return f"{amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
    except (InvalidOperation, ValueError) as error:
        raise ServiceUnavailable() from error


def build_messages(appointment_id, notification_type, patient, doctor, slot, total):
    patient_name = require_text(patient, "name")
    patient_email = require_text(patient, "email")
    patient_phone = require_text(patient, "phone")
    doctor_name = require_text(doctor, "name")
    room = doctor.get("room")
    if room is not None and not isinstance(room, str):
        raise ServiceUnavailable()
    room_text = f", room {room.strip()}" if isinstance(room, str) and room.strip() else ""
    slot_date = format_slot_date(slot.get("slot_date"))
    start_time = format_slot_time(slot.get("start_time"))

    verb = {
        "CONFIRMED": "confirmed",
        "CANCELLED": "cancelled",
        "COMPLETED": "completed",
        "RESCHEDULED": "rescheduled",
    }[notification_type]
    subject = f"[{config.CLINIC_NAME}] Appointment #{appointment_id} {verb}"
    appointment_details = f"your appointment with {doctor_name}"
    appointment_schedule = f"{slot_date} at {start_time}{room_text}"

    if notification_type == "CONFIRMED":
        if total is None:
            raise ServiceUnavailable()
        email_body = (
            f"Dear {patient_name}, {appointment_details} is on "
            f"{appointment_schedule}. "
            f"Amount due: {total} EGP."
        )
        sms_body = (
            f"{config.CLINIC_NAME}: Appt #{appointment_id} confirmed "
            f"{slot_date} {start_time}. Pay {total} EGP."
        )
    else:
        event_text = {
            "CANCELLED": "has been cancelled",
            "COMPLETED": "has been completed",
            "RESCHEDULED": "has been rescheduled",
        }[notification_type]
        email_body = (
            f"Dear {patient_name}, {appointment_details} scheduled for "
            f"{appointment_schedule} {event_text}."
        )
        sms_body = (
            f"{config.CLINIC_NAME}: Appt #{appointment_id} {verb} "
            f"{slot_date} {start_time}."
        )

    email_message = f"EMAIL TO: {patient_email}\nSubject: {subject}\nBody: {email_body}"
    sms_message = f"SMS TO: {patient_phone} | {sms_body}"
    return email_message, sms_message


def load_appointment_details(appointment_id, notification_type):
    appointment = get_service_json(
        f"{config.APPOINTMENT_SERVICE_URL}/api/appointments/{appointment_id}",
        f"Appointment {appointment_id}",
    )
    patient_id = require_id(appointment, "patient_id")
    doctor_id = require_id(appointment, "doctor_id")
    slot_id = require_id(appointment, "slot_id")

    patient = get_service_json(
        f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}",
        f"Patient {patient_id}",
    )
    doctor = get_service_json(
        f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}",
        f"Doctor {doctor_id}",
    )
    slot = get_service_json(
        f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}",
        f"Slot {slot_id}",
    )

    total = None
    if notification_type == "CONFIRMED":
        invoice = get_service_json(
            f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}",
            f"Invoice for appointment {appointment_id}",
        )
        total = format_money(invoice.get("total"))

    return patient_id, patient, doctor, slot, total


def print_messages(email_message, sms_message):
    print("=" * 40)
    print(email_message)
    print()
    print(sms_message)
    print("=" * 40)


def validate_request_body(data):
    if not isinstance(data, dict):
        return None, error_response(
            "VALIDATION_ERROR", "Request body must be a JSON object", 400
        )
    appointment_id = data.get("appointment_id")
    if type(appointment_id) is not int or appointment_id <= 0:
        return None, error_response(
            "VALIDATION_ERROR", "appointment_id must be a positive integer", 400
        )
    notification_type = data.get("type")
    if not isinstance(notification_type, str):
        return None, error_response(
            "VALIDATION_ERROR", "type must be a supported notification type", 400
        )
    notification_type = notification_type.strip().upper()
    if notification_type not in SUPPORTED_TYPES:
        return None, error_response(
            "VALIDATION_ERROR", "type must be a supported notification type", 400
        )
    return (appointment_id, notification_type), None


@app.get("/health")
def health():
    return jsonify({"service": "notification", "status": "UP"}), 200


@app.post("/api/notifications/send")
def send_notification():
    parsed, error = validate_request_body(request.get_json(silent=True))
    if error:
        return error
    appointment_id, notification_type = parsed
    patient_id, patient, doctor, slot, total = load_appointment_details(
        appointment_id, notification_type
    )
    email_message, sms_message = build_messages(
        appointment_id,
        notification_type,
        patient,
        doctor,
        slot,
        total,
    )
    models.insert_notifications(
        appointment_id,
        patient_id,
        notification_type,
        email_message,
        sms_message,
        config.DB_CONFIG,
    )
    print_messages(email_message, sms_message)
    return jsonify({"logged": 2}), 201


def serialize_notification(row):
    result = dict(row)
    sent_at = result.get("sent_at")
    if hasattr(sent_at, "isoformat"):
        result["sent_at"] = (
            sent_at.isoformat(sep=" ")
            if isinstance(sent_at, datetime)
            else sent_at.isoformat()
        )
    return result


@app.get("/api/notifications")
def get_patient_notifications():
    patient_id = parse_positive_int(request.args.get("patient_id"))
    if patient_id is None:
        return error_response(
            "VALIDATION_ERROR", "patient_id must be a positive integer", 400
        )
    notifications = models.get_patient_notifications(patient_id, config.DB_CONFIG)
    return jsonify([serialize_notification(row) for row in notifications]), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=config.SERVICE_PORT, debug=False)
