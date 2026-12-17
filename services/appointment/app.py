"""Orchestrate appointment booking and lifecycle changes across services."""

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
    BILLING_SERVICE_URL,
    DB_CONFIG,
    DOCTOR_SERVICE_URL,
    NOTIFICATION_SERVICE_URL,
    PATIENT_SERVICE_URL,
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

def call_service(method, url, **kwargs):
    """Send an HTTP request to another microservice with REQUEST_TIMEOUT."""
    try:
        return requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
    except requests.exceptions.RequestException:
        raise ServiceUnavailable()


def parse_json_dict(resp):
    """Parse a response body as a JSON dict or raise ServiceUnavailable."""
    try:
        payload = resp.json()
    except ValueError:
        raise ServiceUnavailable()
    if not isinstance(payload, dict):
        raise ServiceUnavailable()
    return payload


def validate_booking_body(data):
    """Validate POST /api/appointments/book payload."""
    if not isinstance(data, dict):
        return None, error_response("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    required_fields = ("patient_id", "doctor_id", "slot_id", "reason")
    for field in required_fields:
        if field not in data:
            return None, error_response("VALIDATION_ERROR", f"{field} is required", 400)

    for id_field in ("patient_id", "doctor_id", "slot_id"):
        value = data.get(id_field)
        if type(value) is not int or value <= 0:
            return None, error_response("VALIDATION_ERROR", f"{id_field} must be a positive integer", 400)

    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        return None, error_response("VALIDATION_ERROR", "reason must be a non-empty string", 400)

    cleaned_reason = reason.strip()
    if len(cleaned_reason) > 255:
        return None, error_response("VALIDATION_ERROR", "reason must not exceed 255 characters", 400)

    return (
        data["patient_id"],
        data["doctor_id"],
        data["slot_id"],
        cleaned_reason,
    ), None


def insert_appointment(patient_id, doctor_id, slot_id, reason):
    """Insert a new CONFIRMED appointment and return its appointment_id."""
    conn = cursor = None
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status) "
            "VALUES (%s, %s, %s, %s, 'CONFIRMED')",
            (patient_id, doctor_id, slot_id, reason),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_appointment_record(appointment_id):
    rows = fetch_appointments("appointment_id = %s", (appointment_id,))
    return rows[0] if rows else None


def update_appointment_status(appointment_id, status, expected_status=None):
    """Update an appointment status, optionally requiring its current status."""
    conn = cursor = None
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor()
        query = "UPDATE appointments SET status = %s WHERE appointment_id = %s"
        params = (status, appointment_id)
        if expected_status is not None:
            query += " AND status = %s"
            params += (expected_status,)
        cursor.execute(query, params)
        conn.commit()
        return cursor.rowcount == 1
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def release_slot_best_effort(slot_id):
    """Attempt to release a reserved slot during compensation."""
    try:
        response = requests.put(
            f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release",
            timeout=REQUEST_TIMEOUT,
        )
        if response.status_code != 200:
            app.logger.error(
                "Could not release slot %s during compensation: HTTP %s",
                slot_id,
                response.status_code,
            )
    except requests.exceptions.RequestException as error:
        app.logger.error(
            "Could not release slot %s during compensation: %s", slot_id, error
        )


def restore_appointment_status(appointment_id, expected_status, status):
    try:
        if not update_appointment_status(
            appointment_id, status, expected_status=expected_status
        ):
            app.logger.error(
                "Could not restore appointment %s from %s to %s",
                appointment_id,
                expected_status,
                status,
            )
    except mysql.connector.Error:
        app.logger.exception(
            "Database failure while restoring appointment %s", appointment_id
        )


def restore_slot_best_effort(slot_id):
    try:
        response = call_service(
            "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve"
        )
        if response.status_code != 200:
            app.logger.error(
                "Could not re-reserve slot %s during compensation: HTTP %s",
                slot_id,
                response.status_code,
            )
    except ServiceUnavailable:
        app.logger.exception(
            "Could not re-reserve slot %s during compensation", slot_id
        )


def notify_best_effort(appointment_id, notification_type):
    try:
        response = call_service(
            "POST",
            f"{NOTIFICATION_SERVICE_URL}/api/notifications/send",
            json={"appointment_id": appointment_id, "type": notification_type},
        )
        if response.status_code != 201:
            app.logger.warning(
                "%s notification failed for appointment %s: HTTP %s",
                notification_type,
                appointment_id,
                response.status_code,
            )
    except ServiceUnavailable:
        app.logger.warning(
            "%s notification failed for appointment %s",
            notification_type,
            appointment_id,
            exc_info=True,
        )


def compensate_failed_booking(appointment_id, slot_id):
    """Release the reserved slot and cancel an appointment after invoice failure."""
    release_slot_best_effort(slot_id)
    restore_appointment_status(appointment_id, "CONFIRMED", "CANCELLED")


@app.post("/api/appointments/book")
def book_appointment():
    # Step 1: Validate request body
    parsed, err = validate_booking_body(request.get_json(silent=True))
    if err:
        return err
    patient_id, doctor_id, slot_id, reason = parsed

    # Step 2: Verify patient exists
    patient_resp = call_service("GET", f"{PATIENT_SERVICE_URL}/api/patients/{patient_id}")
    if patient_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)
    if patient_resp.status_code != 200:
        raise ServiceUnavailable()

    # Step 3: Verify slot exists and belongs to the requested doctor
    slot_resp = call_service("GET", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}")
    if slot_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    if slot_resp.status_code != 200:
        raise ServiceUnavailable()
    slot = parse_json_dict(slot_resp)
    if slot.get("doctor_id") != doctor_id:
        return error_response(
            "VALIDATION_ERROR",
            f"Slot {slot_id} does not belong to doctor {doctor_id}",
            400,
        )

    # Step 4: Atomically reserve the slot
    reserve_resp = call_service("PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve")
    if reserve_resp.status_code == 409:
        return error_response("SLOT_NOT_AVAILABLE", f"Slot {slot_id} is already booked", 409)
    if reserve_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
    if reserve_resp.status_code != 200:
        raise ServiceUnavailable()

    # Step 5: Insert appointment with status='CONFIRMED'
    try:
        appointment_id = insert_appointment(patient_id, doctor_id, slot_id, reason)
    except mysql.connector.Error:
        release_slot_best_effort(slot_id)
        raise

    # Step 6: Create invoice in Billing Service (compensate on any failure)
    invoice_data = None
    try:
        billing_resp = requests.post(
            f"{BILLING_SERVICE_URL}/api/billing/invoices",
            json={
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
            },
            timeout=REQUEST_TIMEOUT,
        )
        if billing_resp.status_code == 201:
            parsed_invoice = billing_resp.json()
            if isinstance(parsed_invoice, dict) and all(
                k in parsed_invoice for k in ("total", "insurance_covered", "booking_fee")
            ):
                invoice_data = parsed_invoice
    except (requests.exceptions.RequestException, ValueError):
        invoice_data = None

    if invoice_data is None:
        compensate_failed_booking(appointment_id, slot_id)
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Billing service is unavailable; booking has been cancelled",
            503,
        )

    # Step 7: Trigger notification (never fail or roll back the booking)
    notification_status = "FAILED"
    try:
        notify_resp = requests.post(
            f"{NOTIFICATION_SERVICE_URL}/api/notifications/send",
            json={"appointment_id": appointment_id, "type": "CONFIRMED"},
            timeout=REQUEST_TIMEOUT,
        )
        if notify_resp.status_code == 201:
            notification_status = "SENT"
    except requests.exceptions.RequestException:
        notification_status = "FAILED"

    # Step 8: Fetch doctor details and return 201
    doctor_resp = call_service("GET", f"{DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}")
    if doctor_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
    if doctor_resp.status_code != 200:
        raise ServiceUnavailable()
    doctor_data = parse_json_dict(doctor_resp)

    return jsonify({
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": {
            "doctor_id": doctor_data.get("doctor_id", doctor_id),
            "name": doctor_data.get("name"),
            "room": doctor_data.get("room"),
        },
        "slot": {
            "slot_id": slot.get("slot_id", slot_id),
            "slot_date": slot.get("slot_date"),
            "start_time": slot.get("start_time"),
        },
        "invoice": {
            "total": round(float(invoice_data["total"]), 2),
            "insurance_covered": round(float(invoice_data["insurance_covered"]), 2),
            "booking_fee": round(float(invoice_data["booking_fee"]), 2),
        },
        "notification": notification_status,
    }), 201


@app.put("/api/appointments/<int:appointment_id>/cancel")
def cancel_appointment(appointment_id):
    """Cancel a confirmed appointment and compensate if a required service fails."""
    appointment = get_appointment_record(appointment_id)
    if appointment is None:
        return error_response(
            "NOT_FOUND", f"Appointment {appointment_id} not found", 404
        )
    if appointment["status"] != "CONFIRMED":
        return error_response(
            "INVALID_STATUS",
            f"Appointment {appointment_id} is not confirmed",
            409,
        )
    if not update_appointment_status(
        appointment_id, "CANCELLED", expected_status="CONFIRMED"
    ):
        return error_response(
            "INVALID_STATUS",
            f"Appointment {appointment_id} is not confirmed",
            409,
        )

    slot_id = appointment["slot_id"]
    try:
        release_response = call_service(
            "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release"
        )
        if release_response.status_code != 200:
            raise ServiceUnavailable()
    except ServiceUnavailable:
        restore_slot_best_effort(slot_id)
        restore_appointment_status(appointment_id, "CANCELLED", "CONFIRMED")
        raise

    try:
        billing_response = call_service(
            "PUT",
            f"{BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}/cancel",
        )
        if billing_response.status_code != 200:
            raise ServiceUnavailable()
    except ServiceUnavailable:
        restore_slot_best_effort(slot_id)
        restore_appointment_status(appointment_id, "CANCELLED", "CONFIRMED")
        raise

    notify_best_effort(appointment_id, "CANCELLED")
    updated = get_appointment_record(appointment_id)
    if updated is None:
        raise ServiceUnavailable()
    return jsonify(serialize_appointment(updated)), 200


@app.put("/api/appointments/<int:appointment_id>/complete")
def complete_appointment(appointment_id):
    """Complete a confirmed visit and update the patient's loyalty visit count."""
    appointment = get_appointment_record(appointment_id)
    if appointment is None:
        return error_response(
            "NOT_FOUND", f"Appointment {appointment_id} not found", 404
        )
    if appointment["status"] != "CONFIRMED":
        return error_response(
            "INVALID_STATUS",
            f"Appointment {appointment_id} is not confirmed",
            409,
        )
    if not update_appointment_status(
        appointment_id, "COMPLETED", expected_status="CONFIRMED"
    ):
        return error_response(
            "INVALID_STATUS",
            f"Appointment {appointment_id} is not confirmed",
            409,
        )

    try:
        patient_response = call_service(
            "PUT",
            f"{PATIENT_SERVICE_URL}/api/patients/{appointment['patient_id']}/visits",
        )
        if patient_response.status_code != 200:
            raise ServiceUnavailable()
    except ServiceUnavailable:
        restore_appointment_status(appointment_id, "COMPLETED", "CONFIRMED")
        raise

    notify_best_effort(appointment_id, "COMPLETED")
    updated = get_appointment_record(appointment_id)
    if updated is None:
        raise ServiceUnavailable()
    return jsonify(serialize_appointment(updated)), 200


def update_appointment_slot(appointment_id, old_slot_id, new_slot_id):
    """Move a CONFIRMED appointment to a new slot. Returns True if one row changed."""
    conn = cursor = None
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE appointments SET slot_id = %s "
            "WHERE appointment_id = %s AND slot_id = %s AND status = 'CONFIRMED'",
            (new_slot_id, appointment_id, old_slot_id),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.put("/api/appointments/<int:appointment_id>/reschedule")
def reschedule_appointment(appointment_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Request body must be a JSON object", 400)

    new_slot_id = data.get("new_slot_id")
    if type(new_slot_id) is not int or new_slot_id <= 0:
        return error_response("VALIDATION_ERROR", "new_slot_id must be a positive integer", 400)

    appointment = get_appointment_record(appointment_id)
    if appointment is None:
        return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
    if appointment["status"] != "CONFIRMED":
        return error_response("INVALID_STATUS", f"Appointment {appointment_id} is not confirmed", 409)

    old_slot_id = appointment["slot_id"]
    if new_slot_id == old_slot_id:
        return error_response("VALIDATION_ERROR", "new_slot_id must differ from the current slot", 400)

    # Check the new slot exists and belongs to the same doctor
    slot_resp = call_service("GET", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}")
    if slot_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Slot {new_slot_id} not found", 404)
    if slot_resp.status_code != 200:
        raise ServiceUnavailable()
    slot = parse_json_dict(slot_resp)
    if slot.get("doctor_id") != appointment["doctor_id"]:
        return error_response("VALIDATION_ERROR", "Reschedule is only allowed with the same doctor", 400)

    # Step 1: reserve the new slot first
    reserve_resp = call_service("PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/reserve")
    if reserve_resp.status_code == 409:
        return error_response("SLOT_NOT_AVAILABLE", f"Slot {new_slot_id} is already booked", 409)
    if reserve_resp.status_code == 404:
        return error_response("NOT_FOUND", f"Slot {new_slot_id} not found", 404)
    if reserve_resp.status_code != 200:
        raise ServiceUnavailable()

    # Step 2: release the old slot (undo step 1 if this fails)
    try:
        release_resp = call_service("PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{old_slot_id}/release")
        if release_resp.status_code != 200:
            raise ServiceUnavailable()
    except ServiceUnavailable:
        release_slot_best_effort(new_slot_id)
        raise

    # Step 3: point the appointment at the new slot (undo both slot changes if this fails)
    try:
        moved = update_appointment_slot(appointment_id, old_slot_id, new_slot_id)
    except mysql.connector.Error:
        moved = False
        restore_slot_best_effort(old_slot_id)
        release_slot_best_effort(new_slot_id)
        raise
    if not moved:
        restore_slot_best_effort(old_slot_id)
        release_slot_best_effort(new_slot_id)
        return error_response("INVALID_STATUS", "Appointment changed while rescheduling", 409)

    # Step 4: notify (never fails the reschedule). Invoice does not change.
    notify_best_effort(appointment_id, "RESCHEDULED")

    updated = get_appointment_record(appointment_id)
    if updated is None:
        raise ServiceUnavailable()
    return jsonify(serialize_appointment(updated)), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=SERVICE_PORT, debug=True)