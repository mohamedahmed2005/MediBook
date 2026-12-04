
from flask import Flask, jsonify
import mysql.connector
import config

app = Flask(__name__)


# Connect to MySQL
def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


# Health Check
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "billing",
        "status": "UP"
    }), 200


# Get insurance plan by code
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

        cursor.execute(query, (plan_code,))
        plan = cursor.fetchone()

        if plan is None:
            return jsonify({
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Insurance plan {plan_code} not found"
                }
            }), 404

        return jsonify({
            "plan_code": plan["plan_code"],
            "plan_name": plan["plan_name"],
            "coverage_percent": float(plan["coverage_percent"]),
            "max_coverage": float(plan["max_coverage"])
        }), 200

    except mysql.connector.Error:
        return jsonify({
            "error": {
                "code": "SERVICE_UNAVAILABLE",
                "message": "Database service is temporarily unavailable"
            }
        }), 503

    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=config.SERVICE_PORT,
        debug=True
    )
