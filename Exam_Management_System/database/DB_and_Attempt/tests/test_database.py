import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

from db.connection import connect, transaction
from db.seed import seed
from tests.helpers import DBTestCase

ROOT = Path(__file__).resolve().parent.parent


class DatabaseTests(DBTestCase):
    def test_seed_command_runs_twice_without_errors(self):
        for _ in range(2):
            run = subprocess.run(
                [sys.executable, "-m", "db.seed", "--db", self.db],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.query("SELECT COUNT(*) FROM questions")[0][0], 5)
        self.assertEqual(self.query("SELECT COUNT(*) FROM choices")[0][0], 20)

    def test_wal_and_foreign_keys_are_on(self):
        with connect(self.db) as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_integrity(self):
        seed(self.db)
        self.assertEqual(self.query("PRAGMA integrity_check")[0][0], "ok")
        self.assertEqual(self.query("PRAGMA foreign_key_check"), [])

    def test_failed_transaction_rolls_back(self):
        with self.assertRaises(ZeroDivisionError):
            with transaction(self.db) as conn:
                conn.execute("UPDATE exams SET title = 'changed'")
                1 / 0
        self.assertNotEqual(self.query("SELECT title FROM exams")[0][0], "changed")

    def test_only_one_correct_choice_per_question(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction(self.db) as conn:
                conn.execute("UPDATE choices SET is_correct = 1 WHERE question_id = 1")

    def test_passwords_are_not_stored_in_plain_text(self):
        for row in self.query("SELECT password_hash FROM users"):
            self.assertTrue(row[0].startswith("pbkdf2_sha256$"))
            self.assertNotIn("pass123", row[0])


if __name__ == "__main__":
    unittest.main()
