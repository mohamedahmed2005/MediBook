from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SERVICE_DIR = Path(__file__).resolve().parent
COMMON_DIR = SERVICE_DIR.parents[1] / "Common"
sys.path.insert(0, str(COMMON_DIR))

from services.notification import app as notification_app
from services.notification import models as notification_models


class FakeResponse:
    def __init__(self, status_code=200, payload=None, json_error=False):
        self.status_code = status_code
        self.payload = payload
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise ValueError("Invalid JSON")
        return self.payload


class FakeCursor:
    def __init__(self, rowcount=2):
        self.rowcount = rowcount
        self.executemany_calls = []
        self.executed = []
        self.rows = []
        self.closed = False

    def executemany(self, sql, rows):
        self.executemany_calls.append((sql, tuple(rows)))

    def execute(self, sql, params):
        self.executed.append((sql, params))

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def start_transaction(self):
        pass

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def is_connected(self):
        return not self.closed

    def close(self):
        self.closed = True


class NotificationServiceTests(unittest.TestCase):
    def setUp(self):
        self.client = notification_app.app.test_client()
        self.appointment = {
            "patient_id": 7,
            "doctor_id": 3,
            "slot_id": 22,
        }
        self.patient = {
            "patient_id": 7,
            "name": "Sara Ali",
            "email": "sara@example.com",
            "phone": "01012345678",
        }
        self.doctor = {
            "doctor_id": 3,
            "name": "Dr. Mona Khaled",
            "room": "A-101",
        }
        self.slot = {
            "slot_id": 22,
            "doctor_id": 3,
            "slot_date": "2026-12-27",
            "start_time": "10:30:00",
        }

    def service_response(self, url, timeout=None):
        if "/api/appointments/" in url:
            return FakeResponse(payload=self.appointment)
        if "/api/patients/" in url:
            return FakeResponse(payload=self.patient)
        if "/api/doctors/" in url:
            return FakeResponse(payload=self.doctor)
        if "/api/slots/" in url:
            return FakeResponse(payload=self.slot)
        if "/api/billing/invoices/" in url:
            return FakeResponse(payload={"total": 135})
        self.fail(f"Unexpected service URL: {url}")

    def test_health_is_lowercase_and_does_not_require_database(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(), {"service": "notification", "status": "UP"}
        )

    def test_confirmed_notification_calls_all_dependencies_and_logs_two_messages(self):
        with patch.object(
            notification_app.requests, "get", side_effect=self.service_response
        ) as service_get, patch.object(
            notification_app.models, "insert_notifications"
        ) as insert, patch.object(notification_app, "print_messages") as printer:
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 15, "type": "CONFIRMED"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {"logged": 2})
        self.assertEqual(service_get.call_count, 5)
        self.assertTrue(
            all(call_args.kwargs["timeout"] == 3 for call_args in service_get.call_args_list)
        )
        self.assertIn("/api/doctors/3", service_get.call_args_list[2].args[0])
        self.assertIn("/api/slots/22", service_get.call_args_list[3].args[0])
        self.assertIn("/api/billing/invoices/15", service_get.call_args_list[4].args[0])

        appointment_id, patient_id, kind, email, sms = insert.call_args.args[:5]
        self.assertEqual((appointment_id, patient_id), (15, 7))
        self.assertEqual(kind, "CONFIRMED")
        self.assertIn("EMAIL TO: sara@example.com", email)
        self.assertIn("Appointment #15 confirmed", email)
        self.assertIn("Dr. Mona Khaled", email)
        self.assertIn("2026-12-27 at 10:30, room A-101", email)
        self.assertIn("135.00 EGP", email)
        self.assertIn("SMS TO: 01012345678", sms)
        self.assertIn("Pay 135.00 EGP", sms)
        printer.assert_called_once_with(email, sms)

    def test_cancelled_notification_does_not_call_billing(self):
        with patch.object(
            notification_app.requests, "get", side_effect=self.service_response
        ) as service_get, patch.object(
            notification_app.models, "insert_notifications"
        ) as insert, patch.object(notification_app, "print_messages"):
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 15, "type": "CANCELLED"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(service_get.call_count, 4)
        self.assertFalse(
            any("/api/billing/" in item.args[0] for item in service_get.call_args_list)
        )
        self.assertEqual(insert.call_args.args[2], "CANCELLED")
        self.assertIn("cancelled", insert.call_args.args[3].lower())

    def test_rescheduled_type_is_supported(self):
        with patch.object(
            notification_app.requests, "get", side_effect=self.service_response
        ), patch.object(
            notification_app.models, "insert_notifications"
        ) as insert, patch.object(notification_app, "print_messages"):
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 15, "type": "RESCHEDULED"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(insert.call_args.args[2], "RESCHEDULED")
        self.assertIn("rescheduled", insert.call_args.args[3].lower())

    def test_invalid_send_requests_return_standard_json_without_service_calls(self):
        bad_requests = (
            (None, 400),
            ({}, 400),
            ({"appointment_id": 0, "type": "CONFIRMED"}, 400),
            ({"appointment_id": -1, "type": "CONFIRMED"}, 400),
            ({"appointment_id": "15", "type": "CONFIRMED"}, 400),
            ({"appointment_id": "abc", "type": "CONFIRMED"}, 400),
            ({"appointment_id": True, "type": "CONFIRMED"}, 400),
            ({"appointment_id": 1}, 400),
            ({"appointment_id": 1, "type": "UNKNOWN"}, 400),
        )
        with patch.object(notification_app.requests, "get") as service_get:
            for body, expected_status in bad_requests:
                with self.subTest(body=body):
                    response = self.client.post(
                        "/api/notifications/send", json=body
                    )
                    self.assertEqual(response.status_code, expected_status)
                    self.assertEqual(
                        set(response.get_json()["error"]), {"code", "message"}
                    )
                    self.assertEqual(
                        response.get_json()["error"]["code"], "VALIDATION_ERROR"
                    )
        service_get.assert_not_called()

    def test_missing_or_invalid_patient_id_is_rejected(self):
        for query in ("", "?patient_id=0", "?patient_id=-2", "?patient_id=nope"):
            with self.subTest(query=query):
                response = self.client.get(f"/api/notifications{query}")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.get_json()["error"]["code"], "VALIDATION_ERROR"
                )

    def test_patient_notifications_are_returned_as_iso_json(self):
        row = {
            "notification_id": 8,
            "appointment_id": 15,
            "patient_id": 7,
            "channel": "EMAIL",
            "type": "CONFIRMED",
            "message": "logged email",
            "sent_at": datetime(2026, 12, 13, 10, 5, 6),
        }
        with patch.object(
            notification_app.models, "get_patient_notifications", return_value=[row]
        ) as get_notifications:
            response = self.client.get("/api/notifications?patient_id=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()[0]["sent_at"], "2026-12-13 10:05:06")
        get_notifications.assert_called_once_with(7, notification_app.config.DB_CONFIG)

    def test_nonexistent_appointment_returns_404(self):
        with patch.object(
            notification_app.requests,
            "get",
            return_value=FakeResponse(status_code=404, payload={"error": {}}),
        ):
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 999, "type": "CONFIRMED"},
            )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "NOT_FOUND")

    def test_dependency_failure_or_invalid_json_returns_503(self):
        import requests

        cases = (
            ("timeout", requests.exceptions.Timeout("timeout")),
            ("connection_error", requests.exceptions.ConnectionError("offline")),
            ("server_error", FakeResponse(status_code=500, payload={"error": "failed"})),
            ("invalid_shape", FakeResponse(status_code=200, payload=[])),
            ("invalid_json", FakeResponse(status_code=200, json_error=True)),
        )
        for case_name, failure in cases:
            patch_kwargs = (
                {"side_effect": failure}
                if isinstance(failure, requests.exceptions.RequestException)
                else {"return_value": failure}
            )
            with self.subTest(case=case_name), patch.object(
                notification_app.requests, "get", **patch_kwargs
            ):
                response = self.client.post(
                    "/api/notifications/send",
                    json={"appointment_id": 15, "type": "CANCELLED"},
                )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(
                response.get_json()["error"]["code"], "SERVICE_UNAVAILABLE"
            )

    def test_unavailable_database_does_not_return_success(self):
        with patch.object(
            notification_app.requests, "get", side_effect=self.service_response
        ), patch.object(
            notification_app.models,
            "insert_notifications",
            side_effect=notification_models.mysql.connector.DatabaseError("offline"),
        ), patch.object(notification_app, "print_messages") as printer:
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 15, "type": "CANCELLED"},
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json()["error"]["code"], "SERVICE_UNAVAILABLE"
        )
        printer.assert_not_called()


class NotificationPersistenceTests(unittest.TestCase):
    def test_two_rows_commit_together(self):
        cursor = FakeCursor()
        connection = FakeConnection(cursor)
        with patch.object(
            notification_models, "get_db_connection", return_value=connection
        ):
            notification_models.insert_notifications(
                15,
                7,
                "CONFIRMED",
                "email body",
                "sms body",
                {},
            )
        self.assertEqual(len(cursor.executemany_calls), 1)
        rows = cursor.executemany_calls[0][1]
        self.assertEqual(len(rows), 2)
        self.assertEqual([row[2] for row in rows], ["EMAIL", "SMS"])
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.closed)

    def test_partial_insert_rolls_back(self):
        cursor = FakeCursor(rowcount=1)
        connection = FakeConnection(cursor)
        with patch.object(
            notification_models, "get_db_connection", return_value=connection
        ):
            with self.assertRaises(notification_models.mysql.connector.DatabaseError):
                notification_models.insert_notifications(
                    15, 7, "CONFIRMED", "email body", "sms body", {}
                )
        self.assertFalse(connection.committed)
        self.assertTrue(connection.rolled_back)

    def test_notification_query_is_patient_scoped_and_newest_first(self):
        cursor = FakeCursor()
        connection = FakeConnection(cursor)
        with patch.object(
            notification_models, "get_db_connection", return_value=connection
        ):
            notification_models.get_patient_notifications(7, {})
        sql, params = cursor.executed[0]
        self.assertIn("WHERE patient_id = %s", sql)
        self.assertIn("ORDER BY sent_at DESC, notification_id DESC", sql)
        self.assertEqual(params, (7,))

    def test_console_output_labels_email_and_sms(self):
        output = StringIO()
        with redirect_stdout(output):
            notification_app.print_messages("EMAIL message", "SMS message")
        rendered = output.getvalue()
        self.assertIn("EMAIL message", rendered)
        self.assertIn("SMS message", rendered)
        self.assertEqual(rendered.count("=" * 40), 2)


if __name__ == "__main__":
    unittest.main()
