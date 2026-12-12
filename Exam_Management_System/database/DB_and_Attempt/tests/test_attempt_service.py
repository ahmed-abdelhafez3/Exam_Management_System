import random
import unittest

from db.connection import transaction
from services import attempt_service as attempts
from services.common import (DuplicateAttemptError, InvalidAnswerError,
                             NotAllowedError, NotFoundError)
from tests.helpers import EXAM, LIMIT, OTHER, STUDENT, T0, DBTestCase


def order(view):
    return [(q["question_id"], [c["choice_id"] for c in q["choices"]])
            for q in view["questions"]]


class AttemptTests(DBTestCase):
    def start(self, student=STUDENT, **kwargs):
        return attempts.start_attempt(student, EXAM, self.db, now=T0, **kwargs)

    def test_start_creates_full_attempt(self):
        view = self.start()
        self.assertEqual(view["status"], "in_progress")
        self.assertEqual(view["remaining_seconds"], LIMIT)
        self.assertEqual(len(view["questions"]), 5)
        self.assertNotIn("is_correct", str(view))

    def test_duplicate_start_is_blocked(self):
        first = self.start()
        with self.assertRaises(DuplicateAttemptError) as caught:
            self.start()
        self.assertEqual(caught.exception.attempt_id, first["attempt_id"])
        self.assertEqual(self.query("SELECT COUNT(*) FROM attempts")[0][0], 1)

    def test_order_is_shuffled_and_stays_fixed(self):
        a = self.start(rng=random.Random(1))
        b = self.start(OTHER, rng=random.Random(2))
        self.assertNotEqual(order(a), order(b))
        for _ in range(3):
            again = attempts.get_attempt(a["attempt_id"], STUDENT, self.db, now=T0 + 5)
            self.assertEqual(order(again), order(a))

    def test_answers_save_and_can_change(self):
        attempt_id = self.start()["attempt_id"]
        for choice in (self.wrong_choice(1), self.correct_choice(1),
                       self.correct_choice(1)):
            attempts.save_answer(attempt_id, STUDENT, 1, choice, self.db, now=T0 + 1)
        view = attempts.get_attempt(attempt_id, STUDENT, self.db, now=T0 + 2)
        selected = {q["question_id"]: q["selected_choice_id"] for q in view["questions"]}
        self.assertEqual(selected[1], self.correct_choice(1))
        self.assertEqual(self.query("SELECT COUNT(*) FROM answers")[0][0], 1)

    def test_choice_from_another_question_is_rejected(self):
        attempt_id = self.start()["attempt_id"]
        with self.assertRaises(InvalidAnswerError):
            attempts.save_answer(attempt_id, STUDENT, 1, self.correct_choice(2),
                                 self.db, now=T0 + 1)
        self.assertEqual(self.query("SELECT COUNT(*) FROM answers")[0][0], 0)

    def test_other_student_cannot_read_or_write(self):
        attempt_id = self.start()["attempt_id"]
        with self.assertRaises(NotFoundError):
            attempts.get_attempt(attempt_id, OTHER, self.db, now=T0)
        with self.assertRaises(NotFoundError):
            attempts.save_answer(attempt_id, OTHER, 1, self.correct_choice(1),
                                 self.db, now=T0)

    def test_instructor_cannot_start(self):
        with self.assertRaises(NotAllowedError):
            self.start(1)

    def test_unpublished_exam_cannot_start(self):
        with transaction(self.db) as conn:
            conn.execute("UPDATE exams SET is_published = 0")
        with self.assertRaises(NotFoundError):
            self.start()

    def test_incomplete_question_leaves_no_half_attempt(self):
        with transaction(self.db) as conn:
            conn.execute("UPDATE choices SET is_correct = 0 WHERE question_id = 5")
        with self.assertRaises(NotAllowedError):
            self.start()
        for table in ("attempts", "attempt_questions", "attempt_choices"):
            self.assertEqual(self.query(f"SELECT COUNT(*) FROM {table}")[0][0], 0)


if __name__ == "__main__":
    unittest.main()
