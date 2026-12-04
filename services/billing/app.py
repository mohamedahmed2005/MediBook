
from flask import Flask, jsonify
import mysql.connector
import config

app = Flask(__name__)


def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)

def serialize_plan(row):
    return {
        "plan_code": row["plan_code"],
        "plan_name": row["plan_name"],
        "coverage_percent": float(row["coverage_percent"]),
        "max_coverage": float(row["max_coverage"]),
    }

# Health Check
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "billing",
        "status": "UP"
    }), 200


# Get insurance plan by code
@app.route("/api/billing/plans", methods=["GET"])
def get_insurance_plan():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT plan_code, plan_name,
                   coverage_percent, max_coverage
            FROM insurance_plans ORDER BY plan_code ASC
        """

        rows = cursor.fetchall()
        plans = [serialize_plan(row) for row in rows]
        return jsonify({"plans": plans}), 200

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
