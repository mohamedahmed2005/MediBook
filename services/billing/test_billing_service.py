import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import mysql.connector

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app as billing_app


class BillingInvoiceCancellationTestCase(unittest.TestCase):
    def setUp(self):
        self.client = billing_app.app.test_client()

    def _connection(self, invoice_status="ISSUED", rowcount=1):
        cursor = Mock()
        cursor.fetchone.return_value = (
            {"status": invoice_status} if invoice_status is not None else None
        )
        cursor.rowcount = rowcount
        connection = Mock()
        connection.cursor.return_value = cursor
        connection.is_connected.return_value = True
        return connection, cursor

    def test_cancel_invoice_updates_issued_status(self):
        connection, cursor = self._connection()
        with patch.object(
            billing_app, "get_db_connection", return_value=connection
        ):
            response = self.client.put("/api/billing/invoices/12/cancel")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"appointment_id": 12, "status": "CANCELLED"},
        )
        self.assertEqual(cursor.execute.call_count, 2)
        connection.commit.assert_called_once_with()

    def test_cancel_invoice_not_found_or_already_cancelled(self):
        for status, expected_status in ((None, 404), ("CANCELLED", 409)):
            with self.subTest(invoice_status=status):
                connection, _cursor = self._connection(invoice_status=status)
                with patch.object(
                    billing_app, "get_db_connection", return_value=connection
                ):
                    response = self.client.put("/api/billing/invoices/12/cancel")
                self.assertEqual(response.status_code, expected_status)

    def test_cancel_invoice_database_failure_returns_clean_503(self):
        connection, cursor = self._connection()
        cursor.execute.side_effect = mysql.connector.DatabaseError("database down")
        with patch.object(
            billing_app, "get_db_connection", return_value=connection
        ):
            response = self.client.put("/api/billing/invoices/12/cancel")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json()["error"]["code"], "SERVICE_UNAVAILABLE"
        )
        connection.rollback.assert_called_once_with()


if __name__ == "__main__":
    unittest.main(verbosity=2)
