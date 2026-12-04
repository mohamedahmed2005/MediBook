import sys
from pathlib import Path

from flask import Flask, jsonify
import mysql.connector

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


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP",
        "endpoints": [
            "GET /health",
            "GET /api/billing/plans",
            "GET /api/billing/plans/<plan_code>",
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


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=config.SERVICE_PORT,
        debug=False,
    )
