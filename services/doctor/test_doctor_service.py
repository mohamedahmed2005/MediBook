from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sqlite3
import sys
import threading
import unittest
from unittest.mock import patch

import mysql.connector

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app as doctor_app
import models


def _adapt_sql_for_sqlite(sql):
    """Translate parameterized MySQL SQL used by models.py into SQLite SQL."""
    return sql.replace("%s", "?")


def _convert_param_for_sqlite(value):
    if isinstance(value, Decimal):
        return str(value)
    return value


class _FakeCursor:
    def __init__(self, conn, db_lock, dictionary=False):
        self._conn = conn
        self._db_lock = db_lock
        self._dictionary = dictionary
        self._cursor = conn.cursor()
        self.rowcount = 0
        self.lastrowid = None

    def execute(self, sql, params=()):
        sqlite_sql = _adapt_sql_for_sqlite(sql)
        sqlite_params = tuple(_convert_param_for_sqlite(p) for p in params)
        try:
            with self._db_lock:
                self._cursor.execute(sqlite_sql, sqlite_params)
                self.rowcount = self._cursor.rowcount
                self.lastrowid = self._cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise mysql.connector.IntegrityError(str(exc)) from exc
        except sqlite3.Error as exc:
            raise mysql.connector.DatabaseError(str(exc)) from exc

    def _convert_row(self, raw_row):
        if raw_row is None:
            return None
        col_names = [desc[0] for desc in self._cursor.description]
        converted = {}
        for col, val in zip(col_names, raw_row):
            if col == "consultation_fee" and val is not None:
                converted[col] = Decimal(str(val))
            elif col == "slot_date" and isinstance(val, str):
                converted[col] = datetime.strptime(val, "%Y-%m-%d").date()
            elif col == "start_time" and isinstance(val, str):
                parts = [int(p) for p in val.split(":")]
                hours = parts[0]
                minutes = parts[1]
                seconds = parts[2] if len(parts) > 2 else 0
                converted[col] = timedelta(hours=hours, minutes=minutes, seconds=seconds)
            else:
                converted[col] = val

        if self._dictionary:
            return converted
        return tuple(converted[col] for col in col_names)

    def fetchone(self):
        with self._db_lock:
            return self._convert_row(self._cursor.fetchone())

    def fetchall(self):
        with self._db_lock:
            return [self._convert_row(row) for row in self._cursor.fetchall()]

    def close(self):
        with self._db_lock:
            self._cursor.close()


class _FakeConnection:
    def __init__(self, sqlite_conn, db_lock):
        self._conn = sqlite_conn
        self._db_lock = db_lock

    def cursor(self, dictionary=False):
        return _FakeCursor(self._conn, self._db_lock, dictionary=dictionary)

    def commit(self):
        with self._db_lock:
            self._conn.commit()

    def rollback(self):
        with self._db_lock:
            self._conn.rollback()

    def close(self):
        # Keep the shared in-memory SQLite connection open across requests in a test case;
        # tearDown closes it cleanly.
        pass


class DoctorServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.db_lock = threading.Lock()
        self.sqlite_conn = sqlite3.connect(
            ":memory:",
            check_same_thread=False,
            isolation_level=None,
        )
        self.sqlite_conn.execute("PRAGMA foreign_keys = ON;")
        self.sqlite_conn.execute(
            """
            CREATE TABLE doctors (
                doctor_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
                consultation_fee TEXT NOT NULL,
                room TEXT
            );
            """
        )
        self.sqlite_conn.execute(
            """
            CREATE TABLE slots (
                slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                doctor_id INTEGER NOT NULL,
                slot_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'AVAILABLE'
                    CHECK (status IN ('AVAILABLE', 'BOOKED')),
                FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
                UNIQUE (doctor_id, slot_date, start_time)
            );
            """
        )

        # Seed sample doctors and slots matching database/sample_data.sql
        sample_doctors = [
            ("Dr. Mona Khaled", "Cardiology", "600.00", "A-101"),
            ("Dr. Hany Fawzy", "ENT", "350.00", "A-102"),
            ("Dr. Salma Adel", "Dermatology", "400.00", "B-201"),
        ]
        for doc in sample_doctors:
            self.sqlite_conn.execute(
                "INSERT INTO doctors (name, specialty, consultation_fee, room) VALUES (?, ?, ?, ?)",
                doc,
            )

        sample_slots = [
            (1, "2026-12-28", "11:30:00", "AVAILABLE"),
            (1, "2026-12-27", "10:30:00", "AVAILABLE"),
            (1, "2026-12-27", "10:00:00", "AVAILABLE"),
            (1, "2026-12-28", "11:00:00", "BOOKED"),
            (2, "2026-12-27", "10:00:00", "AVAILABLE"),
        ]
        for slot in sample_slots:
            self.sqlite_conn.execute(
                "INSERT INTO slots (doctor_id, slot_date, start_time, status) VALUES (?, ?, ?, ?)",
                slot,
            )

        self.patcher = patch.object(
            models,
            "get_db_connection",
            side_effect=lambda: _FakeConnection(self.sqlite_conn, self.db_lock),
        )
        self.patcher.start()
        self.client = doctor_app.app.test_client()

    def tearDown(self):
        self.patcher.stop()
        self.sqlite_conn.close()

    def test_health_and_root(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json(), {"service": "doctor", "status": "UP"})

        root_res = self.client.get("/")
        self.assertEqual(root_res.status_code, 200)
        self.assertEqual(root_res.get_json()["status"], "UP")

    def test_list_doctors_and_filter_by_specialty(self):
        res = self.client.get("/api/doctors")
        self.assertEqual(res.status_code, 200)
        doctors = res.get_json()
        self.assertEqual(len(doctors), 3)
        self.assertEqual(doctors[0]["consultation_fee"], 600.0)

        ent_res = self.client.get("/api/doctors?specialty=ent")
        self.assertEqual(ent_res.status_code, 200)
        ent_doctors = ent_res.get_json()
        self.assertEqual(len(ent_doctors), 1)
        self.assertEqual(ent_doctors[0]["name"], "Dr. Hany Fawzy")
        self.assertEqual(ent_doctors[0]["specialty"], "ENT")

        empty_res = self.client.get("/api/doctors?specialty=Neurology")
        self.assertEqual(empty_res.status_code, 200)
        self.assertEqual(empty_res.get_json(), [])

    def test_doctor_crud_lifecycle(self):
        # Create
        create_res = self.client.post(
            "/api/doctors",
            json={
                "name": "Dr. Omar Nabil",
                "specialty": "Pediatrics",
                "consultation_fee": 300.5,
                "room": "B-202",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        created = create_res.get_json()
        doctor_id = created["doctor_id"]
        self.assertEqual(created["name"], "Dr. Omar Nabil")
        self.assertEqual(created["consultation_fee"], 300.5)
        self.assertEqual(created["room"], "B-202")

        # Read by ID
        get_res = self.client.get(f"/api/doctors/{doctor_id}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.get_json()["doctor_id"], doctor_id)

        # Update
        update_res = self.client.put(
            f"/api/doctors/{doctor_id}",
            json={"consultation_fee": 325.00, "room": "B-205"},
        )
        self.assertEqual(update_res.status_code, 200)
        updated = update_res.get_json()
        self.assertEqual(updated["consultation_fee"], 325.0)
        self.assertEqual(updated["room"], "B-205")
        self.assertEqual(updated["name"], "Dr. Omar Nabil")

        # Delete doctor without slots succeeds
        delete_res = self.client.delete(f"/api/doctors/{doctor_id}")
        self.assertEqual(delete_res.status_code, 200)

        # Verify deleted
        after_delete = self.client.get(f"/api/doctors/{doctor_id}")
        self.assertEqual(after_delete.status_code, 404)
        self.assertEqual(after_delete.get_json()["error"]["code"], "NOT_FOUND")

    def test_delete_doctor_with_slots_returns_conflict(self):
        res = self.client.delete("/api/doctors/1")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.get_json()["error"]["code"], "INVALID_STATUS")

    def test_get_nonexistent_and_invalid_doctor_id(self):
        not_found = self.client.get("/api/doctors/999")
        self.assertEqual(not_found.status_code, 404)
        self.assertEqual(not_found.get_json()["error"]["code"], "NOT_FOUND")

        invalid_alpha = self.client.get("/api/doctors/abc")
        self.assertEqual(invalid_alpha.status_code, 400)
        self.assertEqual(invalid_alpha.get_json()["error"]["code"], "VALIDATION_ERROR")

        invalid_zero = self.client.get("/api/doctors/0")
        self.assertEqual(invalid_zero.status_code, 400)
        self.assertEqual(invalid_zero.get_json()["error"]["code"], "VALIDATION_ERROR")

    def test_available_slots_sorted_and_date_filtered(self):
        # Doctor 1 has 4 slots in DB, 1 of which is BOOKED -> only 3 AVAILABLE returned sorted
        res = self.client.get("/api/doctors/1/slots")
        self.assertEqual(res.status_code, 200)
        slots = res.get_json()
        self.assertEqual(len(slots), 3)
        self.assertEqual(
            [(s["slot_date"], s["start_time"]) for s in slots],
            [
                ("2026-12-27", "10:00"),
                ("2026-12-27", "10:30"),
                ("2026-12-28", "11:30"),
            ],
        )
        self.assertTrue(all(s["status"] == "AVAILABLE" for s in slots))

        # Date filter
        filtered = self.client.get("/api/doctors/1/slots?date=2026-12-27")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(len(filtered.get_json()), 2)

        # Nonexistent doctor
        missing_doc = self.client.get("/api/doctors/999/slots")
        self.assertEqual(missing_doc.status_code, 404)
        self.assertEqual(missing_doc.get_json()["error"]["code"], "NOT_FOUND")

        # Invalid date
        bad_date = self.client.get("/api/doctors/1/slots?date=2026-99-99")
        self.assertEqual(bad_date.status_code, 400)
        self.assertEqual(bad_date.get_json()["error"]["code"], "VALIDATION_ERROR")

    def test_create_and_delete_slot(self):
        # Valid slot creation
        res = self.client.post(
            "/api/doctors/2/slots",
            json={"slot_date": "2026-12-29", "start_time": "14:00"},
        )
        self.assertEqual(res.status_code, 201)
        slot = res.get_json()
        self.assertEqual(slot["slot_date"], "2026-12-29")
        self.assertEqual(slot["start_time"], "14:00")
        self.assertEqual(slot["status"], "AVAILABLE")

        # Duplicate slot rejected
        dup = self.client.post(
            "/api/doctors/2/slots",
            json={"slot_date": "2026-12-29", "start_time": "14:00"},
        )
        self.assertEqual(dup.status_code, 409)

        # Nonexistent doctor rejected
        missing_doc = self.client.post(
            "/api/doctors/999/slots",
            json={"slot_date": "2026-12-29", "start_time": "14:30"},
        )
        self.assertEqual(missing_doc.status_code, 404)
        self.assertEqual(missing_doc.get_json()["error"]["code"], "NOT_FOUND")

        # Delete available slot
        del_res = self.client.delete(f"/api/slots/{slot['slot_id']}")
        self.assertEqual(del_res.status_code, 200)

        # Deleting a booked slot (slot 4) returns 409 INVALID_STATUS
        del_booked = self.client.delete("/api/slots/4")
        self.assertEqual(del_booked.status_code, 409)
        self.assertEqual(del_booked.get_json()["error"]["code"], "INVALID_STATUS")

        # Deleting a nonexistent slot returns 404 NOT_FOUND
        del_missing = self.client.delete("/api/slots/999")
        self.assertEqual(del_missing.status_code, 404)
        self.assertEqual(del_missing.get_json()["error"]["code"], "NOT_FOUND")

    def test_get_reserve_and_release_slot(self):
        # Slot 3 is AVAILABLE
        get_res = self.client.get("/api/slots/3")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.get_json()["status"], "AVAILABLE")

        # Reserve succeeds
        res_reserve = self.client.put("/api/slots/3/reserve")
        self.assertEqual(res_reserve.status_code, 200)
        self.assertEqual(res_reserve.get_json()["status"], "BOOKED")

        # Reserving already booked slot returns 409 SLOT_NOT_AVAILABLE
        res_double = self.client.put("/api/slots/3/reserve")
        self.assertEqual(res_double.status_code, 409)
        self.assertEqual(res_double.get_json()["error"]["code"], "SLOT_NOT_AVAILABLE")

        # Releasing booked slot succeeds
        res_release = self.client.put("/api/slots/3/release")
        self.assertEqual(res_release.status_code, 200)
        self.assertEqual(res_release.get_json()["status"], "AVAILABLE")

        # Releasing already available slot returns 409 INVALID_STATUS
        res_release_again = self.client.put("/api/slots/3/release")
        self.assertEqual(res_release_again.status_code, 409)
        self.assertEqual(res_release_again.get_json()["error"]["code"], "INVALID_STATUS")

        # Nonexistent slot
        self.assertEqual(self.client.get("/api/slots/999").status_code, 404)
        self.assertEqual(self.client.put("/api/slots/999/reserve").status_code, 404)
        self.assertEqual(self.client.put("/api/slots/999/release").status_code, 404)

    def test_validation_errors(self):
        bad_payloads = [
            # Empty JSON
            {},
            # Missing specialty/fee
            {"name": "Dr. Test"},
            # Blank name
            {"name": "   ", "specialty": "ENT", "consultation_fee": 200},
            # Negative fee
            {"name": "Dr. Test", "specialty": "ENT", "consultation_fee": -10},
            # Boolean fee
            {"name": "Dr. Test", "specialty": "ENT", "consultation_fee": True},
            # Non-numeric fee
            {"name": "Dr. Test", "specialty": "ENT", "consultation_fee": "free"},
        ]
        for payload in bad_payloads:
            res = self.client.post("/api/doctors", json=payload)
            self.assertEqual(res.status_code, 400, f"Expected 400 for {payload}")
            self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Invalid slot inputs
        for payload in [
            {"slot_date": "27-12-2026", "start_time": "10:00"},
            {"slot_date": "2026-12-27", "start_time": "25:00"},
            {"slot_date": "2026-12-27", "start_time": "10:00", "status": "CANCELLED"},
        ]:
            res = self.client.post("/api/doctors/1/slots", json=payload)
            self.assertEqual(res.status_code, 400, f"Expected 400 for {payload}")
            self.assertEqual(res.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Invalid slot ID
        bad_slot_id = self.client.put("/api/slots/not-an-id/reserve")
        self.assertEqual(bad_slot_id.status_code, 400)
        self.assertEqual(bad_slot_id.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Malformed JSON body
        bad_json = self.client.post(
            "/api/doctors",
            data="{invalid json",
            content_type="application/json",
        )
        self.assertEqual(bad_json.status_code, 400)
        self.assertEqual(bad_json.get_json()["error"]["code"], "VALIDATION_ERROR")

        # Update doctor validation and nonexistent doctor
        empty_update = self.client.put("/api/doctors/1", json={})
        self.assertEqual(empty_update.status_code, 400)
        self.assertEqual(empty_update.get_json()["error"]["code"], "VALIDATION_ERROR")

        missing_update = self.client.put("/api/doctors/999", json={"room": "C-100"})
        self.assertEqual(missing_update.status_code, 404)
        self.assertEqual(missing_update.get_json()["error"]["code"], "NOT_FOUND")

    def test_database_error_returns_503_without_leaking_internals(self):
        with patch.object(
            models,
            "get_db_connection",
            side_effect=mysql.connector.Error("secret_password_or_host"),
        ):
            res = self.client.get("/api/doctors")
            self.assertEqual(res.status_code, 503)
            body = res.get_json()
            self.assertEqual(body["error"]["code"], "SERVICE_UNAVAILABLE")
            self.assertNotIn("secret_password_or_host", str(body))

    def test_concurrent_slot_reservations_only_one_succeeds(self):
        num_threads = 10
        barrier = threading.Barrier(num_threads)
        results = []
        results_lock = threading.Lock()

        def attempt_reserve():
            local_client = doctor_app.app.test_client()
            barrier.wait()
            res = local_client.put("/api/slots/5/reserve")
            with results_lock:
                results.append((res.status_code, res.get_json()))

        threads = [threading.Thread(target=attempt_reserve) for _ in range(num_threads)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        successes = [r for r in results if r[0] == 200]
        conflicts = [r for r in results if r[0] == 409]

        self.assertEqual(len(successes), 1)
        self.assertEqual(successes[0][1]["status"], "BOOKED")
        self.assertEqual(len(conflicts), num_threads - 1)
        for _, body in conflicts:
            self.assertEqual(body["error"]["code"], "SLOT_NOT_AVAILABLE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
