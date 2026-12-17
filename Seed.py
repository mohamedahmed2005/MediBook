import os
import sys

from werkzeug.security import generate_password_hash

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
COMMON_DIR = os.path.join(ROOT_DIR, "Common")

DOCTOR_SERVICE_DIR = os.path.join(ROOT_DIR, "services", "doctor")

for path in (COMMON_DIR, DOCTOR_SERVICE_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from config import DB_CONFIG
from db_connector import get_db_connection

SAMPLE_DOCTORS = [
    ("Dr. Mona Khaled", "Cardiology", 600.00, "A-101"),
    ("Dr. Hany Fawzy", "ENT", 350.00, "A-102"),
    ("Dr. Salma Adel", "Dermatology", 400.00, "B-201"),
    ("Dr. Omar Nabil", "Pediatrics", 300.00, "B-202"),
    ("Dr. Laila Samir", "Dentistry", 250.00, "C-301"),
]

SLOT_TIMES = [
    ("2026-12-27", "10:00:00"),
    ("2026-12-27", "10:30:00"),
    ("2026-12-28", "11:00:00"),
    ("2026-12-28", "11:30:00"),
]

SAMPLE_INSURANCE_PLANS = [
    ("BASIC", "Basic Health", 50.00, 200.00),
    ("GOLD", "Gold Care", 80.00, 500.00),
    ("STAFF", "University Staff", 100.00, 300.00),
]

SAMPLE_PATIENTS = [
    ("Sara Hassan", "sara.hassan@example.test", "01012345678", "DemoPass123!", "BASIC", 0),
    ("Omar Nabil", "omar.nabil@example.test", "01023456789", "DemoPass123!", "GOLD", 4),
    ("Mona Khaled", "mona.khaled@example.test", "01034567890", "DemoPass123!", None, 1),
]


def table_exists(cursor, table_name):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.tables "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (table_name,),
    )
    return cursor.fetchone()[0] > 0


def seed_doctors_and_slots(cursor):
    doctor_ids = []

    for name, specialty, fee, room in SAMPLE_DOCTORS:
        cursor.execute(
            "SELECT doctor_id FROM doctors WHERE name = %s AND specialty = %s",
            (name, specialty),
        )
        row = cursor.fetchone()
        if row:
            doctor_ids.append(row[0])
        else:
            cursor.execute(
                "INSERT INTO doctors (name, specialty, consultation_fee, room) "
                "VALUES (%s, %s, %s, %s)",
                (name, specialty, fee, room),
            )
            doctor_ids.append(cursor.lastrowid)

    for doctor_id in doctor_ids:
        for slot_date, start_time in SLOT_TIMES:
            cursor.execute(
                "INSERT IGNORE INTO slots (doctor_id, slot_date, start_time) "
                "VALUES (%s, %s, %s)",
                (doctor_id, slot_date, start_time),
            )


def seed_insurance_plans(cursor):
    if not table_exists(cursor, "insurance_plans"):
        print("Skipping insurance_plans: table does not exist yet.")
        return

    for plan_code, plan_name, coverage_percent, max_coverage in SAMPLE_INSURANCE_PLANS:
        cursor.execute(
            "SELECT plan_code FROM insurance_plans WHERE plan_code = %s",
            (plan_code,),
        )
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO insurance_plans (plan_code, plan_name, coverage_percent, max_coverage) "
                "VALUES (%s, %s, %s, %s)",
                (plan_code, plan_name, coverage_percent, max_coverage),
            )


def seed_patients(cursor):
    if not table_exists(cursor, "patients"):
        print("Skipping patients: table does not exist yet.")
        return

    for name, email, phone, password, plan_code, completed_visits in SAMPLE_PATIENTS:
        cursor.execute(
            "SELECT patient_id FROM patients WHERE email = %s",
            (email,),
        )
        if cursor.fetchone():
            continue
        cursor.execute(
            "INSERT INTO patients "
            "(name, email, phone, password_hash, insurance_plan_code, completed_visits) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                name,
                email,
                phone,
                generate_password_hash(password),
                plan_code,
                completed_visits,
            ),
        )


def run_seed():
    try:
        conn = get_db_connection(DB_CONFIG)
        cursor = conn.cursor()
        seed_doctors_and_slots(cursor)
        seed_insurance_plans(cursor)
        seed_patients(cursor)
        conn.commit()
        print("Seed data applied successfully.")
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    run_seed()