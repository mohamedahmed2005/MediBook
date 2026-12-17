"""Calculate billing quotes and manage invoice creation and cancellation."""

import sys
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

from flask import Flask, jsonify, request
import mysql.connector
import requests

import config

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Common.db_connector import get_db_connection as connect_db
from Common.errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)


def get_db_connection():
    return connect_db(config.DB_CONFIG)


def serialize_plan(row):
    return {
        "plan_code": row["plan_code"],
        "plan_name": row["plan_name"],
        "coverage_percent": float(row["coverage_percent"]),
        "max_coverage": float(row["max_coverage"]),
    }

# Custom exception for service communication errors
class ServiceCallError(Exception):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


# Call another microservice using REST API
def call_service(url):
    try:
        response = requests.get(
            url,
            timeout=config.REQUEST_TIMEOUT
        )

    except requests.exceptions.RequestException:
        raise ServiceCallError(
            "SERVICE_UNAVAILABLE",
            "A required service is temporarily unavailable",
            503
        )

    if response.status_code == 404:
        raise ServiceCallError(
            "NOT_FOUND",
            "Requested resource was not found",
            404
        )

    if response.status_code >= 500:
        raise ServiceCallError(
            "SERVICE_UNAVAILABLE",
            "A required service is temporarily unavailable",
            503
        )

    if response.status_code != 200:
        raise ServiceCallError(
            "SERVICE_UNAVAILABLE",
            "Unexpected response from a required service",
            503
        )

    try:
        return response.json()
    except ValueError:
        raise ServiceCallError(
            "SERVICE_UNAVAILABLE",
            "Invalid response from a required service",
            503
        )


# Handle errors from other microservices
@app.errorhandler(ServiceCallError)
def handle_service_call_error(error):
    return error_response(
        error.code,
        error.message,
        error.status
    )


# Calculate the billing quote
def calculate_quote(patient_id, doctor_id):
    # Get doctor and patient details through REST APIs
    doctor = call_service(
        f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}"
    )

    patient = call_service(
        f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}"
    )

    # Doctor consultation fee
    fee = Decimal(str(doctor["consultation_fee"]))

    # Calculate loyalty discount
    completed_visits = int(patient["completed_visits"])

    if completed_visits >= config.LOYALTY_THRESHOLD:
        loyalty_discount = fee * Decimal(str(config.LOYALTY_DISCOUNT))
    else:
        loyalty_discount = Decimal("0.00")

    after_discount = fee - loyalty_discount

    # Calculate insurance coverage
    insurance_plan = patient.get("insurance_plan_code")
    insurance_covered = Decimal("0.00")

    if insurance_plan:
        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT coverage_percent, max_coverage
                FROM insurance_plans
                WHERE plan_code = %s
                """,
                (insurance_plan,)
            )

            plan = cursor.fetchone()

            if plan is None:
                raise ServiceCallError(
                    "NOT_FOUND",
                    "Insurance plan not found",
                    404
                )

            coverage_percent = Decimal(str(plan["coverage_percent"]))
            max_coverage = Decimal(str(plan["max_coverage"]))

            insurance_covered = min(
                after_discount * coverage_percent / Decimal("100"),
                max_coverage
            )

        except mysql.connector.Error:
            raise ServiceCallError(
                "SERVICE_UNAVAILABLE",
                "Database service is temporarily unavailable",
                503
            )

        finally:
            if cursor is not None:
                cursor.close()
            if conn is not None and conn.is_connected():
                conn.close()

    # Booking fee is never covered by insurance
    booking_fee = Decimal(str(config.BOOKING_FEE))

    # Final total
    total = after_discount - insurance_covered + booking_fee

    # Round monetary values to 2 decimal places
    def money(value):
        return float(value.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        ))

    return {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": money(fee),
        "loyalty_discount": money(loyalty_discount),
        "insurance_plan": insurance_plan,
        "insurance_covered": money(insurance_covered),
        "booking_fee": money(booking_fee),
        "total": money(total)
    }

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP",
        "endpoints": [
            "GET /health",
            "GET /api/billing/plans",
            "GET /api/billing/plans/<plan_code>",
            "POST /api/billing/invoices",
            "GET /api/billing/invoices/<appointment_id>",
            "PUT /api/billing/invoices/<appointment_id>/cancel",
        ],
    }), 200

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP",
    }), 200


@app.route("/api/billing/plans", methods=["GET"])
def get_all_insurance_plans():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT plan_code, plan_name,
                   coverage_percent, max_coverage
            FROM insurance_plans
            ORDER BY plan_code ASC
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        plans = [serialize_plan(row) for row in rows]
        return jsonify({"plans": plans}), 200

    except mysql.connector.Error:
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database service is temporarily unavailable",
            503,
        )

    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()


@app.route("/api/billing/plans/<plan_code>", methods=["GET"])
def get_insurance_plan(plan_code):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT plan_code, plan_name,
                   coverage_percent, max_coverage
            FROM insurance_plans
            WHERE plan_code = %s
        """
        cursor.execute(query, (plan_code.upper(),))
        plan = cursor.fetchone()

        if plan is None:
            return error_response("NOT_FOUND", f"Insurance plan {plan_code} not found", 404)

        return jsonify(serialize_plan(plan)), 200

    except mysql.connector.Error:
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database service is temporarily unavailable",
            503,
        )

    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()

# Get price quote without saving an invoice
@app.route("/api/billing/quote", methods=["POST"])
def get_billing_quote():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(
            "VALIDATION_ERROR",
            "Request body must be a JSON object",
            400
        )

    patient_id = data.get("patient_id")
    doctor_id = data.get("doctor_id")

    if (
        type(patient_id) is not int or patient_id <= 0
        or type(doctor_id) is not int or doctor_id <= 0
    ):
        return error_response(
            "VALIDATION_ERROR",
            "patient_id and doctor_id must be positive integers",
            400
        )

    quote = calculate_quote(patient_id, doctor_id)

    return jsonify(quote), 200


# Create and save a billing invoice
@app.route("/api/billing/invoices", methods=["POST"])
def create_invoice():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(
            "VALIDATION_ERROR",
            "Request body must be a JSON object",
            400
        )

    appointment_id = data.get("appointment_id")
    patient_id = data.get("patient_id")
    doctor_id = data.get("doctor_id")

    # Validate all IDs
    if any(
        type(value) is not int or value <= 0
        for value in (appointment_id, patient_id, doctor_id)
    ):
        return error_response(
            "VALIDATION_ERROR",
            "appointment_id, patient_id and doctor_id must be positive integers",
            400
        )

    conn = None
    cursor = None

    try:
        # Use the same calculation as the quote endpoint
        quote = calculate_quote(patient_id, doctor_id)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            INSERT INTO invoices (
                appointment_id,
                patient_id,
                consultation_fee,
                loyalty_discount,
                insurance_covered,
                booking_fee,
                total,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'ISSUED')
        """

        values = (
            appointment_id,
            patient_id,
            str(quote["consultation_fee"]),
            str(quote["loyalty_discount"]),
            str(quote["insurance_covered"]),
            str(quote["booking_fee"]),
            str(quote["total"])
        )

        cursor.execute(query, values)
        invoice_id = cursor.lastrowid

        conn.commit()

        return jsonify({
            "invoice_id": invoice_id,
            "appointment_id": appointment_id,
            "patient_id": patient_id,
            "consultation_fee": quote["consultation_fee"],
            "loyalty_discount": quote["loyalty_discount"],
            "insurance_covered": quote["insurance_covered"],
            "booking_fee": quote["booking_fee"],
            "total": quote["total"],
            "status": "ISSUED"
        }), 201

    except mysql.connector.IntegrityError as e:
        if conn is not None:
            conn.rollback()

        if e.errno == 1062:
            return error_response(
                "INVALID_STATUS",
                "This appointment already has an invoice",
                409
            )
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database constraint error",
            503
        )

    except mysql.connector.Error:
        if conn is not None:
            conn.rollback()

        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database service is temporarily unavailable",
            503
        )

    finally:
        if cursor is not None:
            cursor.close()

        if conn is not None and conn.is_connected():
            conn.close()


@app.route("/api/billing/invoices/<int:appointment_id>", methods=["GET"])
def get_invoice(appointment_id):
    if appointment_id <= 0:
        return error_response(
            "VALIDATION_ERROR",
            "appointment_id must be a positive integer",
            400
        )

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                invoice_id,
                appointment_id,
                patient_id,
                consultation_fee,
                loyalty_discount,
                insurance_covered,
                booking_fee,
                total,
                status,
                created_at
            FROM invoices
            WHERE appointment_id = %s
            """,
            (appointment_id,)
        )

        invoice = cursor.fetchone()

        if invoice is None:
            return error_response(
                "NOT_FOUND",
                "Invoice not found",
                404
            )

        # Convert MySQL Decimal values to JSON-compatible numbers
        money_fields = (
            "consultation_fee",
            "loyalty_discount",
            "insurance_covered",
            "booking_fee",
            "total"
        )

        for field in money_fields:
            invoice[field] = float(invoice[field])

        # Convert timestamp to a JSON-compatible string
        if invoice["created_at"] is not None:
            invoice["created_at"] = invoice["created_at"].isoformat()

        return jsonify(invoice), 200

    except mysql.connector.Error:
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database service is temporarily unavailable",
            503
        )

    finally:
        if cursor is not None:
            cursor.close()

        if conn is not None and conn.is_connected():
            conn.close()


@app.route(
    "/api/billing/invoices/<int:appointment_id>/cancel", methods=["PUT"]
)
def cancel_invoice(appointment_id):
    """Cancel an issued invoice using a conditional status update."""
    if appointment_id <= 0:
        return error_response(
            "VALIDATION_ERROR",
            "appointment_id must be a positive integer",
            400,
        )

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT status FROM invoices WHERE appointment_id = %s",
            (appointment_id,),
        )
        invoice = cursor.fetchone()
        if invoice is None:
            return error_response("NOT_FOUND", "Invoice not found", 404)
        if invoice["status"] != "ISSUED":
            return error_response(
                "INVALID_STATUS", "Invoice is not issued", 409
            )

        cursor.execute(
            "UPDATE invoices SET status = 'CANCELLED' "
            "WHERE appointment_id = %s AND status = 'ISSUED'",
            (appointment_id,),
        )
        if cursor.rowcount != 1:
            conn.rollback()
            return error_response(
                "INVALID_STATUS", "Invoice is not issued", 409
            )
        conn.commit()
        return jsonify(
            {"appointment_id": appointment_id, "status": "CANCELLED"}
        ), 200
    except mysql.connector.Error:
        if conn is not None:
            conn.rollback()
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Database service is temporarily unavailable",
            503,
        )
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=config.SERVICE_PORT,
        debug=False,
    )
