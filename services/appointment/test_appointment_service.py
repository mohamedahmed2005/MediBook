from datetime import datetime
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

import mysql.connector
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app as appointment_app
import config


class _FakeResponse:
    def __init__(self, status_code, payload=None, json_error=False):
        self.status_code = status_code
        self._payload = payload
        self._json_error = json_error

    def json(self):
        if self._json_error:
            raise ValueError("Invalid JSON")
        return self._payload


class _FakeCursor:
    def __init__(self, sqlite_conn, dictionary=False):
        self._conn = sqlite_conn
        self._dictionary = dictionary
        self._cursor = sqlite_conn.cursor()
        self.rowcount = 0
        self.lastrowid = None

    def execute(self, sql, params=()):
        sqlite_sql = sql.replace("%s", "?")
        try:
            self._cursor.execute(sqlite_sql, params)
            self.rowcount = self._cursor.rowcount
            self.lastrowid = self._cursor.lastrowid
        except sqlite3.Error as exc:
            raise mysql.connector.DatabaseError(str(exc)) from exc

    def _convert_row(self, raw_row):
        if raw_row is None:
            return None
        col_names = [desc[0] for desc in self._cursor.description]
        converted = {}
        for col, val in zip(col_names, raw_row):
            if col in ("created_at", "updated_at") and isinstance(val, str):
                converted[col] = datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
            else:
                converted[col] = val
        if self._dictionary:
            return converted
        return tuple(converted[col] for col in col_names)

    def fetchone(self):
        return self._convert_row(self._cursor.fetchone())

    def fetchall(self):
        return [self._convert_row(row) for row in self._cursor.fetchall()]

    def close(self):
        self._cursor.close()


class _FakeConnection:
    def __init__(self, sqlite_conn):
        self._conn = sqlite_conn
        self._connected = True

    def cursor(self, dictionary=False):
        return _FakeCursor(self._conn, dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def is_connected(self):
        return self._connected

    def close(self):
        self._connected = False


class AppointmentBookTestCase(unittest.TestCase):
    def setUp(self):
        self.sqlite_conn = sqlite3.connect(":memory:")
        self.sqlite_conn.execute(
            """
            CREATE TABLE appointments (
                appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                slot_id INTEGER NOT NULL,
                reason TEXT,
                status TEXT NOT NULL DEFAULT 'CONFIRMED',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        self.sqlite_conn.commit()

        self.db_patcher = patch.object(
            appointment_app,
            "get_db_connection",
            side_effect=lambda _cfg=None: _FakeConnection(self.sqlite_conn),
        )
        self.db_patcher.start()
        self.client = appointment_app.app.test_client()

    def tearDown(self):
        self.db_patcher.stop()
        self.sqlite_conn.close()

    def _get_appointments_in_db(self):
        rows = self.sqlite_conn.execute(
            "SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status "
            "FROM appointments ORDER BY appointment_id ASC"
        ).fetchall()
        return rows

    def _insert_appointment(self, status="CONFIRMED"):
        cursor = self.sqlite_conn.execute(
            "INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status) "
            "VALUES (3, 1, 2, 'Checkup', ?)",
            (status,),
        )
        self.sqlite_conn.commit()
        return cursor.lastrowid

    def _default_responses(self, overrides=None):
        overrides = overrides or {}
        recorded_calls = []

        def fake_request(method, url, **kwargs):
            recorded_calls.append((method, url, kwargs))
            key = (method.upper(), url)
            if key in overrides:
                result = overrides[key]
                if isinstance(result, Exception):
                    raise result
                return result(kwargs) if callable(result) else result

            if url == f"{config.PATIENT_SERVICE_URL}/api/patients/3" and method == "GET":
                return _FakeResponse(200, {"patient_id": 3, "name": "Sara"})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/2" and method == "GET":
                return _FakeResponse(
                    200,
                    {
                        "slot_id": 2,
                        "doctor_id": 1,
                        "slot_date": "2026-12-27",
                        "start_time": "10:30",
                        "status": "AVAILABLE",
                    },
                )
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/2/reserve" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 2, "status": "BOOKED"})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/2/release" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 2, "status": "AVAILABLE"})
            if url == f"{config.BILLING_SERVICE_URL}/api/billing/invoices" and method == "POST":
                return _FakeResponse(
                    201,
                    {
                        "invoice_id": 10,
                        "appointment_id": 1,
                        "patient_id": 3,
                        "total": 135.00,
                        "insurance_covered": 432.00,
                        "booking_fee": 27.00,
                        "status": "ISSUED",
                    },
                )
            if url == f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send" and method == "POST":
                return _FakeResponse(201, {"logged": 2})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/doctors/1" and method == "GET":
                return _FakeResponse(
                    200,
                    {
                        "doctor_id": 1,
                        "name": "Dr. Mona Khaled",
                        "specialty": "Cardiology",
                        "consultation_fee": 600.00,
                        "room": "A-101",
                    },
                )
            raise AssertionError(f"Unexpected call: {method} {url}")

        return fake_request, recorded_calls

    def test_existing_health_and_get_endpoints_intact(self):
        health_resp = self.client.get("/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(
            health_resp.get_json(),
            {"service": "Appointment Service", "status": "UP", "team": 3},
        )

        self.sqlite_conn.execute(
            "INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status) "
            "VALUES (3, 1, 2, 'Checkup', 'CONFIRMED')"
        )
        self.sqlite_conn.commit()

        get_one = self.client.get("/api/appointments/1")
        self.assertEqual(get_one.status_code, 200)
        self.assertEqual(get_one.get_json()["reason"], "Checkup")

        get_missing = self.client.get("/api/appointments/999")
        self.assertEqual(get_missing.status_code, 404)
        self.assertEqual(get_missing.get_json()["error"]["code"], "NOT_FOUND")

        get_list = self.client.get("/api/appointments?patient_id=3")
        self.assertEqual(get_list.status_code, 200)
        self.assertEqual(len(get_list.get_json()), 1)

        get_bad = self.client.get("/api/appointments")
        self.assertEqual(get_bad.status_code, 400)
        self.assertEqual(get_bad.get_json()["error"]["code"], "VALIDATION_ERROR")

    def test_book_happy_path(self):
        fake_req, calls = self._default_responses()
        with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
             patch.object(appointment_app.requests, "post", side_effect=lambda u, **kw: fake_req("POST", u, **kw)), \
             patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)):
            resp = self.client.post(
                "/api/appointments/book",
                json={
                    "patient_id": 3,
                    "doctor_id": 1,
                    "slot_id": 2,
                    "reason": "  Chest pain follow-up  ",
                },
            )

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            resp.get_json(),
            {
                "appointment_id": 1,
                "status": "CONFIRMED",
                "doctor": {
                    "doctor_id": 1,
                    "name": "Dr. Mona Khaled",
                    "room": "A-101",
                },
                "slot": {
                    "slot_id": 2,
                    "slot_date": "2026-12-27",
                    "start_time": "10:30",
                },
                "invoice": {
                    "total": 135.0,
                    "insurance_covered": 432.0,
                    "booking_fee": 27.0,
                },
                "notification": "SENT",
            },
        )
        self.assertEqual(
            self._get_appointments_in_db(),
            [(1, 3, 1, 2, "Chest pain follow-up", "CONFIRMED")],
        )
        for _method, _url, kwargs in calls:
            self.assertEqual(kwargs.get("timeout"), 3)

    def test_book_validation_errors(self):
        invalid_payloads = [
            None,
            [],
            {"patient_id": 3, "doctor_id": 1, "slot_id": 2},
            {"patient_id": True, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            {"patient_id": "3", "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            {"patient_id": 0, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            {"patient_id": 3, "doctor_id": False, "slot_id": 2, "reason": "Checkup"},
            {"patient_id": 3, "doctor_id": 1, "slot_id": -5, "reason": "Checkup"},
            {"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "   "},
            {"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": 123},
            {"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "x" * 256},
        ]
        for payload in invalid_payloads:
            if payload is None:
                resp = self.client.post("/api/appointments/book", data="not json", content_type="application/json")
            else:
                resp = self.client.post("/api/appointments/book", json=payload)
            self.assertEqual(resp.status_code, 400, f"Expected 400 for {payload!r}")
            body = resp.get_json()
            self.assertEqual(body["error"]["code"], "VALIDATION_ERROR")
            self.assertTrue(body["error"]["message"])

    def test_patient_not_found_and_unavailable(self):
        fake_req, _ = self._default_responses({
            ("GET", f"{config.PATIENT_SERVICE_URL}/api/patients/3"): _FakeResponse(404)
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["error"]["code"], "NOT_FOUND")

        fake_req, _ = self._default_responses({
            ("GET", f"{config.PATIENT_SERVICE_URL}/api/patients/3"): requests.exceptions.ConnectTimeout("timeout")
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")

    def test_slot_not_found_and_doctor_mismatch(self):
        fake_req, _ = self._default_responses({
            ("GET", f"{config.DOCTOR_SERVICE_URL}/api/slots/2"): _FakeResponse(404)
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["error"]["code"], "NOT_FOUND")

        fake_req, calls = self._default_responses({
            ("GET", f"{config.DOCTOR_SERVICE_URL}/api/slots/2"): _FakeResponse(
                200, {"slot_id": 2, "doctor_id": 99, "slot_date": "2026-12-27", "start_time": "10:30"}
            )
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(len(calls), 2)  # Patient + Slot only, reserve not called

    def test_reserve_conflict_409(self):
        fake_req, _ = self._default_responses({
            ("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/2/reserve"): _FakeResponse(409)
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.get_json()["error"]["code"], "SLOT_NOT_AVAILABLE")
        self.assertEqual(self._get_appointments_in_db(), [])

    def test_billing_failure_triggers_compensation(self):
        for failure in (
            requests.exceptions.ConnectionError("billing down"),
            _FakeResponse(500, {"error": {"code": "SERVICE_UNAVAILABLE", "message": "boom"}}),
        ):
            with self.subTest(failure=failure):
                self.sqlite_conn.execute("DELETE FROM appointments")
                self.sqlite_conn.commit()
                fake_req, calls = self._default_responses({
                    ("POST", f"{config.BILLING_SERVICE_URL}/api/billing/invoices"): failure
                })
                with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
                     patch.object(appointment_app.requests, "post", side_effect=lambda u, **kw: fake_req("POST", u, **kw)), \
                     patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)):
                    resp = self.client.post(
                        "/api/appointments/book",
                        json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
                    )
                self.assertEqual(resp.status_code, 503)
                self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")
                called_endpoints = [(m, u) for m, u, _ in calls]
                self.assertIn(("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/2/release"), called_endpoints)
                rows = self._get_appointments_in_db()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][5], "CANCELLED")

    def test_notification_failure_still_succeeds(self):
        for failure in (
            requests.exceptions.ReadTimeout("notification timeout"),
            _FakeResponse(500, {"error": {"code": "INTERNAL_ERROR", "message": "err"}}),
        ):
            with self.subTest(failure=failure):
                self.sqlite_conn.execute("DELETE FROM appointments")
                self.sqlite_conn.commit()
                fake_req, _ = self._default_responses({
                    ("POST", f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send"): failure
                })
                with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
                     patch.object(appointment_app.requests, "post", side_effect=lambda u, **kw: fake_req("POST", u, **kw)), \
                     patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)):
                    resp = self.client.post(
                        "/api/appointments/book",
                        json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
                    )
                self.assertEqual(resp.status_code, 201)
                body = resp.get_json()
                self.assertEqual(body["status"], "CONFIRMED")
                self.assertEqual(body["notification"], "FAILED")
                rows = self._get_appointments_in_db()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][5], "CONFIRMED")

    def test_db_insert_failure_releases_slot_and_returns_503(self):
        fake_req, calls = self._default_responses()
        with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
             patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)), \
             patch.object(
                 appointment_app,
                 "insert_appointment",
                 side_effect=mysql.connector.DatabaseError("db down"),
             ):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")
        called_endpoints = [(m, u) for m, u, _ in calls]
        self.assertIn(("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/2/release"), called_endpoints)

    def test_step8_doctor_fetch_failure_returns_503(self):
        fake_req, _ = self._default_responses({
            ("GET", f"{config.DOCTOR_SERVICE_URL}/api/doctors/1"): requests.exceptions.ConnectionError("doctor down")
        })
        with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
             patch.object(appointment_app.requests, "post", side_effect=lambda u, **kw: fake_req("POST", u, **kw)), \
             patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)):
            resp = self.client.post(
                "/api/appointments/book",
                json={"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "Checkup"},
            )
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")

    def test_cancel_releases_slot_cancels_invoice_and_ignores_notification_failure(self):
        appointment_id = self._insert_appointment()
        fake_req, calls = self._default_responses({
            ("PUT", f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}/cancel"):
                _FakeResponse(200, {"appointment_id": appointment_id, "status": "CANCELLED"}),
            ("POST", f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send"):
                _FakeResponse(503),
        })

        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.put(f"/api/appointments/{appointment_id}/cancel")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "CANCELLED")
        self.assertEqual(self._get_appointments_in_db()[0][5], "CANCELLED")
        self.assertEqual(
            [(method, url) for method, url, _ in calls],
            [
                ("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/2/release"),
                (
                    "PUT",
                    f"{config.BILLING_SERVICE_URL}/api/billing/invoices/"
                    f"{appointment_id}/cancel",
                ),
                ("POST", f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send"),
            ],
        )

    def test_cancel_billing_failure_restores_confirmed_appointment_and_slot(self):
        appointment_id = self._insert_appointment()
        fake_req, calls = self._default_responses({
            ("PUT", f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}/cancel"):
                requests.exceptions.ConnectionError("billing down"),
        })

        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.put(f"/api/appointments/{appointment_id}/cancel")

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")
        self.assertEqual(self._get_appointments_in_db()[0][5], "CONFIRMED")
        self.assertIn(
            ("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/2/reserve"),
            [(method, url) for method, url, _ in calls],
        )

    def test_cancel_missing_appointment_and_repeated_transition(self):
        missing = self.client.put("/api/appointments/999/cancel")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.get_json()["error"]["code"], "NOT_FOUND")

        appointment_id = self._insert_appointment(status="CANCELLED")
        repeated = self.client.put(f"/api/appointments/{appointment_id}/cancel")
        self.assertEqual(repeated.status_code, 409)
        self.assertEqual(repeated.get_json()["error"]["code"], "INVALID_STATUS")

    def test_complete_updates_patient_and_ignores_notification_failure(self):
        appointment_id = self._insert_appointment()
        fake_req, calls = self._default_responses({
            ("PUT", f"{config.PATIENT_SERVICE_URL}/api/patients/3/visits"):
                _FakeResponse(200, {"patient_id": 3, "completed_visits": 1}),
            ("POST", f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send"):
                requests.exceptions.ConnectionError("notification down"),
        })

        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.put(f"/api/appointments/{appointment_id}/complete")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "COMPLETED")
        self.assertEqual(self._get_appointments_in_db()[0][5], "COMPLETED")
        self.assertEqual(
            [(method, url) for method, url, _ in calls],
            [
                ("PUT", f"{config.PATIENT_SERVICE_URL}/api/patients/3/visits"),
                ("POST", f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send"),
            ],
        )

    def test_complete_patient_failure_restores_confirmed_appointment_and_returns_503(self):
        appointment_id = self._insert_appointment()
        fake_req, _ = self._default_responses({
            ("PUT", f"{config.PATIENT_SERVICE_URL}/api/patients/3/visits"):
                _FakeResponse(503),
        })

        with patch.object(appointment_app.requests, "request", side_effect=fake_req):
            resp = self.client.put(f"/api/appointments/{appointment_id}/complete")

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")
        self.assertEqual(self._get_appointments_in_db()[0][5], "CONFIRMED")

    def test_complete_rejects_missing_or_nonconfirmed_appointment(self):
        missing = self.client.put("/api/appointments/999/complete")
        self.assertEqual(missing.status_code, 404)

        appointment_id = self._insert_appointment(status="COMPLETED")
        repeated = self.client.put(f"/api/appointments/{appointment_id}/complete")
        self.assertEqual(repeated.status_code, 409)
        self.assertEqual(repeated.get_json()["error"]["code"], "INVALID_STATUS")

    def _insert_reschedule_appointment(self, status="CONFIRMED"):
        """Appointment on slot 2 for doctor 1 with patient 3."""
        return self._insert_appointment(status=status)

    def _reschedule_responses(self, overrides=None):
        """Fake responses for reschedule: slot 2 is current, slot 3 is the new slot."""
        overrides = overrides or {}
        recorded_calls = []

        def fake_request(method, url, **kwargs):
            recorded_calls.append((method, url, kwargs))
            key = (method.upper(), url)
            if key in overrides:
                result = overrides[key]
                if isinstance(result, Exception):
                    raise result
                return result(kwargs) if callable(result) else result

            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/3" and method == "GET":
                return _FakeResponse(200, {
                    "slot_id": 3, "doctor_id": 1,
                    "slot_date": "2026-12-28", "start_time": "11:00",
                    "status": "AVAILABLE",
                })
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/3/reserve" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 3, "status": "BOOKED"})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/2/release" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 2, "status": "AVAILABLE"})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/2/reserve" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 2, "status": "BOOKED"})
            if url == f"{config.DOCTOR_SERVICE_URL}/api/slots/3/release" and method == "PUT":
                return _FakeResponse(200, {"slot_id": 3, "status": "AVAILABLE"})
            if url == f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send" and method == "POST":
                return _FakeResponse(201, {"logged": 2})
            raise AssertionError(f"Unexpected call: {method} {url}")

        return fake_request, recorded_calls

    def _reschedule(self, appointment_id, body, fake_req):
        with patch.object(appointment_app.requests, "request", side_effect=fake_req), \
             patch.object(appointment_app.requests, "post", side_effect=lambda u, **kw: fake_req("POST", u, **kw)), \
             patch.object(appointment_app.requests, "put", side_effect=lambda u, **kw: fake_req("PUT", u, **kw)):
            return self.client.put(
                f"/api/appointments/{appointment_id}/reschedule",
                json=body,
            )

if __name__ == "__main__":
    unittest.main(verbosity=2)
