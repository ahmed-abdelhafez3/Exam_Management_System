import sqlite3
import unittest

from db.connection import transaction
from services import attempt_service as attempts
from services import grading_service as grading
from services.common import AttemptLockedError, ExamError
from tests.helpers import EXAM, STUDENT, T0, DBTestCase


class GradingTests(DBTestCase):
    def setUp(self):
        super().setUp()
        self.id = attempts.start_attempt(STUDENT, EXAM, self.db, now=T0)["attempt_id"]

    def save(self, question_id, choice_id):
        attempts.save_answer(self.id, STUDENT, question_id, choice_id,
                             self.db, now=T0 + 10)

    def submit(self):
        return grading.submit_attempt(self.id, STUDENT, self.db, now=T0 + 60)

    def test_score_matches(self):
        self.save(1, self.correct_choice(1))   # 1 point
        self.save(2, self.wrong_choice(2))     # 0
        self.save(3, self.correct_choice(3))   # 2 points; 4 and 5 unanswered
        result = self.submit()
        self.assertEqual((result["score"], result["max_score"]), (3, 6))
        self.assertEqual(len(result["questions"]), 5)
        self.assertEqual(grading.get_result(self.id, STUDENT, self.db)["score"], 3)

    def test_full_and_empty_scores(self):
        for question_id in range(1, 6):
            self.save(question_id, self.correct_choice(question_id))
        self.assertEqual(self.submit()["score"], 6)
        other = attempts.start_attempt(3, EXAM, self.db, now=T0)["attempt_id"]
        self.assertEqual(grading.submit_attempt(other, 3, self.db, now=T0)["score"], 0)

    def test_second_submit_changes_nothing(self):
        self.save(1, self.correct_choice(1))
        first = self.submit()
        second = grading.submit_attempt(self.id, STUDENT, self.db, now=T0 + 500)
        self.assertFalse(first.pop("already_submitted"))
        self.assertTrue(second.pop("already_submitted"))
        self.assertEqual(first, second)

    def test_no_result_before_submit(self):
        with self.assertRaises(ExamError):
            grading.get_result(self.id, STUDENT, self.db)

    def test_locked_after_submit(self):
        self.save(1, self.wrong_choice(1))
        self.submit()
        with self.assertRaises(AttemptLockedError):
            self.save(1, self.correct_choice(1))

    def test_database_blocks_direct_changes_after_submit(self):
        self.save(1, self.wrong_choice(1))
        self.submit()
        statements = [
            "UPDATE attempts SET score = 6",
            "UPDATE attempts SET status = 'in_progress', submitted_at = NULL, "
            "score = NULL, max_score = NULL",
            "DELETE FROM attempts",
            "UPDATE answers SET awarded_points = 1",
            "DELETE FROM answers",
            "INSERT INTO answers SELECT attempt_id, question_id, choice_id, 0, 1, 1 "
            "FROM attempt_choices WHERE question_id = 2 LIMIT 1",
            "INSERT OR REPLACE INTO answers SELECT attempt_id, question_id, choice_id, "
            "0, 1, 1 FROM attempt_choices WHERE question_id = 1 LIMIT 1",
            "DELETE FROM attempt_questions",
            "UPDATE attempt_choices SET display_order = display_order + 10",
        ]
        for sql in statements:
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                with transaction(self.db) as conn:
                    conn.execute(sql)

    def test_grading_is_atomic(self):
        self.save(1, self.correct_choice(1))
        # Make the LAST step of grading fail.
        with transaction(self.db) as conn:
            conn.execute("CREATE TRIGGER boom BEFORE UPDATE ON attempts "
                         "BEGIN SELECT RAISE(ABORT, 'simulated crash'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.submit()
        answer = self.query("SELECT is_correct, awarded_points FROM answers")[0]
        self.assertEqual(tuple(answer), (None, None))
        self.assertEqual(self.query("SELECT status FROM attempts")[0][0], "in_progress")

    def test_later_exam_edit_keeps_old_score(self):
        self.save(1, self.correct_choice(1))
        self.submit()
        with transaction(self.db) as conn:
            conn.execute("UPDATE questions SET points = 10")
        result = grading.get_result(self.id, STUDENT, self.db)
        self.assertEqual((result["score"], result["max_score"]), (1, 6))


if __name__ == "__main__":
    unittest.main()
