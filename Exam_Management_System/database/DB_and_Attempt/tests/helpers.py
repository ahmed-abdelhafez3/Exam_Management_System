"""Shared test setup: every test gets its own temporary database."""
import tempfile
import unittest
from pathlib import Path

from db.connection import connect
from db.seed import seed

STUDENT, OTHER, EXAM = 2, 3, 1
T0 = 1_700_000_000          # fixed start time
LIMIT = 15 * 60             # duration of the seeded exam, in seconds


class DBTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "test.db")
        seed(self.db)

    def query(self, sql, params=()):
        with connect(self.db) as conn:
            return conn.execute(sql, params).fetchall()

    def correct_choice(self, question_id):
        return self.query(
            "SELECT id FROM choices WHERE question_id = ? AND is_correct = 1",
            (question_id,))[0][0]

    def wrong_choice(self, question_id):
        return self.query(
            "SELECT id FROM choices WHERE question_id = ? AND is_correct = 0",
            (question_id,))[0][0]
