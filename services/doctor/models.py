from datetime import date, datetime, time, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import config
from Common.db_connector import get_db_connection as connect_db

DOCTORS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    specialty VARCHAR(50) NOT NULL,
    consultation_fee DECIMAL(10, 2) NOT NULL,
    room VARCHAR(20)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

SLOTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS slots (
    slot_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT NOT NULL,
    slot_date DATE NOT NULL,
    start_time TIME NOT NULL,
    status ENUM('AVAILABLE', 'BOOKED') NOT NULL DEFAULT 'AVAILABLE',
    FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
    UNIQUE (doctor_id, slot_date, start_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

ALLOWED_DOCTOR_FIELDS = ("name", "specialty", "consultation_fee", "room")


def create_tables(cursor):
    """Create the tables owned by the Doctor & Schedule Service."""
    cursor.execute(DOCTORS_TABLE_SQL)
    cursor.execute(SLOTS_TABLE_SQL)


def get_db_connection():
    """Return a MySQL connection using the Doctor Service configuration."""
    return connect_db(config.DB_CONFIG)


def format_date(value):
    """Convert MySQL DATE values to YYYY-MM-DD strings."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def format_time(value):
    """Convert MySQL TIME (timedelta/time) values to HH:MM strings."""
    if isinstance(value, timedelta):
        return (datetime.min + value).strftime("%H:%M")
    if isinstance(value, time):
        return value.strftime("%H:%M")
    text = str(value)
    return text[:5] if len(text) >= 5 else text


def serialize_doctor(row):
    """Convert a doctor database row to the standard API JSON dict."""
    return {
        "doctor_id": row["doctor_id"],
        "name": row["name"],
        "specialty": row["specialty"],
        "consultation_fee": round(float(row["consultation_fee"]), 2),
        "room": row["room"],
    }


def serialize_slot(row):
    """Convert a slot database row to the standard API JSON dict."""
    return {
        "slot_id": row["slot_id"],
        "doctor_id": row["doctor_id"],
        "slot_date": format_date(row["slot_date"]),
        "start_time": format_time(row["start_time"]),
        "status": row["status"],
    }


def list_doctors(specialty=None):
    """Return all doctors, optionally filtered by specialty (case-insensitive)."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if specialty:
            cursor.execute(
                "SELECT doctor_id, name, specialty, consultation_fee, room "
                "FROM doctors WHERE LOWER(specialty) = LOWER(%s) "
                "ORDER BY doctor_id ASC",
                (specialty,),
            )
        else:
            cursor.execute(
                "SELECT doctor_id, name, specialty, consultation_fee, room "
                "FROM doctors ORDER BY doctor_id ASC"
            )
        return [serialize_doctor(row) for row in cursor.fetchall()]
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def get_doctor(doctor_id):
    """Return a single doctor dict by ID, or None if not found."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        row = cursor.fetchone()
        return serialize_doctor(row) if row is not None else None
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def create_doctor(name, specialty, consultation_fee, room=None):
    """Insert a new doctor, commit, and return the created doctor dict."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "INSERT INTO doctors (name, specialty, consultation_fee, room) "
            "VALUES (%s, %s, %s, %s)",
            (name, specialty, consultation_fee, room),
        )
        new_id = cursor.lastrowid
        conn.commit()

        cursor.execute(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors WHERE doctor_id = %s",
            (new_id,),
        )
        row = cursor.fetchone()
        return serialize_doctor(row)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def update_doctor(doctor_id, updates):
    """Update an existing doctor's fields, commit, and return the updated dict or None."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        if cursor.fetchone() is None:
            return None

        set_clauses = [f"{field} = %s" for field in ALLOWED_DOCTOR_FIELDS if field in updates]
        params = [updates[field] for field in ALLOWED_DOCTOR_FIELDS if field in updates]
        params.append(doctor_id)

        cursor.execute(
            f"UPDATE doctors SET {', '.join(set_clauses)} WHERE doctor_id = %s",
            tuple(params),
        )
        conn.commit()

        cursor.execute(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        row = cursor.fetchone()
        return serialize_doctor(row)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def delete_doctor(doctor_id):
    """Delete a doctor by ID. Returns True if deleted, False if not found."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        if cursor.fetchone() is None:
            return False

        cursor.execute("DELETE FROM doctors WHERE doctor_id = %s", (doctor_id,))
        conn.commit()
        return True
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def list_available_slots(doctor_id, slot_date=None):
    """Return available slots for a doctor sorted by date and time, or None if doctor missing."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        if cursor.fetchone() is None:
            return None

        if slot_date:
            cursor.execute(
                "SELECT slot_id, doctor_id, slot_date, start_time, status "
                "FROM slots "
                "WHERE doctor_id = %s AND status = 'AVAILABLE' AND slot_date = %s "
                "ORDER BY slot_date ASC, start_time ASC",
                (doctor_id, slot_date),
            )
        else:
            cursor.execute(
                "SELECT slot_id, doctor_id, slot_date, start_time, status "
                "FROM slots "
                "WHERE doctor_id = %s AND status = 'AVAILABLE' "
                "ORDER BY slot_date ASC, start_time ASC",
                (doctor_id,),
            )
        return [serialize_slot(row) for row in cursor.fetchall()]
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def create_slot(doctor_id, slot_date, start_time, status="AVAILABLE"):
    """Create a slot for an existing doctor. Returns created slot dict, or None if doctor missing."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id FROM doctors WHERE doctor_id = %s",
            (doctor_id,),
        )
        if cursor.fetchone() is None:
            return None

        cursor.execute(
            "INSERT INTO slots (doctor_id, slot_date, start_time, status) "
            "VALUES (%s, %s, %s, %s)",
            (doctor_id, slot_date, start_time, status),
        )
        new_id = cursor.lastrowid
        conn.commit()

        cursor.execute(
            "SELECT slot_id, doctor_id, slot_date, start_time, status "
            "FROM slots WHERE slot_id = %s",
            (new_id,),
        )
        row = cursor.fetchone()
        return serialize_slot(row)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def get_slot(slot_id):
    """Return a single slot dict by ID, or None if not found."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT slot_id, doctor_id, slot_date, start_time, status "
            "FROM slots WHERE slot_id = %s",
            (slot_id,),
        )
        row = cursor.fetchone()
        return serialize_slot(row) if row is not None else None
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def reserve_slot(slot_id):
    """Atomically reserve an AVAILABLE slot.

    Uses a single conditional UPDATE so concurrent requests cannot double-book.
    Returns (outcome, slot_dict_or_none) where outcome is one of:
    'RESERVED', 'NOT_FOUND', or 'SLOT_NOT_AVAILABLE'.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "UPDATE slots "
            "SET status = 'BOOKED' "
            "WHERE slot_id = %s AND status = 'AVAILABLE'",
            (slot_id,),
        )
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT slot_id FROM slots WHERE slot_id = %s",
                (slot_id,),
            )
            exists = cursor.fetchone() is not None
            conn.rollback()
            return ("SLOT_NOT_AVAILABLE" if exists else "NOT_FOUND"), None

        conn.commit()
        cursor.execute(
            "SELECT slot_id, doctor_id, slot_date, start_time, status "
            "FROM slots WHERE slot_id = %s",
            (slot_id,),
        )
        row = cursor.fetchone()
        return "RESERVED", serialize_slot(row)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def release_slot(slot_id):
    """Safely release a BOOKED slot back to AVAILABLE.

    Returns (outcome, slot_dict_or_none) where outcome is one of:
    'RELEASED', 'NOT_FOUND', or 'INVALID_STATUS'.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "UPDATE slots "
            "SET status = 'AVAILABLE' "
            "WHERE slot_id = %s AND status = 'BOOKED'",
            (slot_id,),
        )
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT slot_id FROM slots WHERE slot_id = %s",
                (slot_id,),
            )
            exists = cursor.fetchone() is not None
            conn.rollback()
            return ("INVALID_STATUS" if exists else "NOT_FOUND"), None

        conn.commit()
        cursor.execute(
            "SELECT slot_id, doctor_id, slot_date, start_time, status "
            "FROM slots WHERE slot_id = %s",
            (slot_id,),
        )
        row = cursor.fetchone()
        return "RELEASED", serialize_slot(row)
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def delete_slot(slot_id):
    """Delete an AVAILABLE slot. Returns 'DELETED', 'NOT_FOUND', or 'INVALID_STATUS'."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "DELETE FROM slots WHERE slot_id = %s AND status = 'AVAILABLE'",
            (slot_id,),
        )
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT slot_id FROM slots WHERE slot_id = %s",
                (slot_id,),
            )
            exists = cursor.fetchone() is not None
            conn.rollback()
            return "INVALID_STATUS" if exists else "NOT_FOUND"

        conn.commit()
        return "DELETED"
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()
