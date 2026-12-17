import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app as notification_app
import config


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class NotificationLifecycleTestCase(unittest.TestCase):
    def setUp(self):
        self.client = notification_app.app.test_client()

    def _service_responses(self):
        return [
            _FakeResponse(
                200, {"patient_id": 3, "doctor_id": 1, "slot_id": 2}
            ),
            _FakeResponse(
                200,
                {
                    "name": "Sara Hassan",
                    "email": "sara@example.test",
                    "phone": "01012345678",
                },
            ),
            _FakeResponse(
                200, {"name": "Dr. Mona Khaled", "room": "A-101"}
            ),
            _FakeResponse(
                200,
                {
                    "slot_date": "2026-12-27",
                    "start_time": "10:30:00",
                },
            ),
        ]

    def test_cancel_and_complete_notifications_are_formatted_and_logged(self):
        expected_phrases = {
            "CANCELLED": ("has been cancelled", " cancelled "),
            "COMPLETED": ("has been completed", " completed "),
        }
        for notification_type, phrases in expected_phrases.items():
            with self.subTest(notification_type=notification_type):
                with patch.object(
                    notification_app.requests,
                    "get",
                    side_effect=self._service_responses(),
                ), patch.object(
                    notification_app.models, "insert_notifications"
                ) as insert_notifications, patch.object(
                    notification_app, "print_messages"
                ) as print_messages:
                    response = self.client.post(
                        "/api/notifications/send",
                        json={
                            "appointment_id": 42,
                            "type": notification_type,
                        },
                    )

                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.get_json(), {"logged": 2})
                insert_notifications.assert_called_once()
                args = insert_notifications.call_args.args
                self.assertEqual(args[:3], (42, 3, notification_type))
                self.assertIn(phrases[0], args[3])
                self.assertIn(phrases[1], args[4])
                print_messages.assert_called_once_with(args[3], args[4])

    def test_dependency_timeout_returns_clean_503(self):
        with patch.object(
            notification_app.requests,
            "get",
            side_effect=requests.exceptions.Timeout("appointment service down"),
        ), patch.object(
            notification_app.models, "insert_notifications"
        ) as insert_notifications:
            response = self.client.post(
                "/api/notifications/send",
                json={"appointment_id": 42, "type": "CANCELLED"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json()["error"]["code"], "SERVICE_UNAVAILABLE"
        )
        self.assertNotIn("appointment service down", response.get_data(as_text=True))
        insert_notifications.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
