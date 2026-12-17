import unittest
from unittest.mock import Mock

from werkzeug.security import check_password_hash

import Seed


class SeedPatientTestCase(unittest.TestCase):
    def test_seed_patients_inserts_examples_with_hashed_passwords(self):
        cursor = Mock()
        cursor.fetchone.side_effect = [(1,), None, None, None]

        Seed.seed_patients(cursor)

        inserts = [
            call
            for call in cursor.execute.call_args_list
            if call.args[0].startswith("INSERT INTO patients")
        ]
        self.assertEqual(len(inserts), len(Seed.SAMPLE_PATIENTS))
        for insert, sample in zip(inserts, Seed.SAMPLE_PATIENTS):
            password_hash = insert.args[1][3]
            self.assertNotEqual(password_hash, sample[3])
            self.assertTrue(check_password_hash(password_hash, sample[3]))

    def test_seed_patients_skips_existing_email_addresses(self):
        cursor = Mock()
        cursor.fetchone.side_effect = [(1,)] + [(1,)] * len(Seed.SAMPLE_PATIENTS)

        Seed.seed_patients(cursor)

        insert_queries = [
            call
            for call in cursor.execute.call_args_list
            if call.args[0].startswith("INSERT INTO patients")
        ]
        self.assertEqual(insert_queries, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
