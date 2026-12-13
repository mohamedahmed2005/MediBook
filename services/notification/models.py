import mysql.connector

if __package__:
    from .config import DB_CONFIG
else:
    from config import DB_CONFIG
from db_connector import get_db_connection


NOTIFICATION_LOG_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS notification_log (
    notification_id INT PRIMARY KEY AUTO_INCREMENT,
    appointment_id INT NOT NULL,
    patient_id INT NOT NULL,
    channel ENUM('EMAIL', 'SMS') NOT NULL,
    type VARCHAR(30) NOT NULL,
    message TEXT NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""


def create_tables(cursor):
    cursor.execute(NOTIFICATION_LOG_TABLE_SQL)


def insert_notifications(
    appointment_id,
    patient_id,
    notification_type,
    email_message,
    sms_message,
    db_config=DB_CONFIG,
):
    conn = cursor = None
    committed = False
    try:
        conn = get_db_connection(db_config)
        conn.start_transaction()
        cursor = conn.cursor()
        cursor.executemany(
            """
            INSERT INTO notification_log
                (appointment_id, patient_id, channel, type, message)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                (appointment_id, patient_id, "EMAIL", notification_type, email_message),
                (appointment_id, patient_id, "SMS", notification_type, sms_message),
            ),
        )
        if cursor.rowcount != 2:
            raise mysql.connector.DatabaseError(
                "Both notification records were not inserted"
            )
        conn.commit()
        committed = True
    finally:
        if conn is not None and not committed:
            conn.rollback()
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()

def get_patient_notifications(patient_id, db_config=DB_CONFIG):
    conn = cursor = None
    try:
        conn = get_db_connection(db_config)
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT notification_id, appointment_id, patient_id, channel, type,
                   message, sent_at
            FROM notification_log
            WHERE patient_id = %s
            ORDER BY sent_at DESC, notification_id DESC
            """,
            (patient_id,),
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()
