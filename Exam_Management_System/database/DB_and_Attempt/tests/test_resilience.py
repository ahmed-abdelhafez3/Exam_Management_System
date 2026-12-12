"""Double-clicks, restarts, expired timers and SQLite locking."""
import subprocess
import sys
import textwrap
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from db.connection import transaction
from services import attempt_service as attempts
from services import grading_service as grading
from services.common import (AttemptExpiredError, AttemptLockedError,
                             DuplicateAttemptError)
from tests.helpers import EXAM, LIMIT, OTHER, STUDENT, T0, DBTestCase

ROOT = Path(__file__).resolve().parent.parent
CLICKS = 20


def at_once(action, count=CLICKS):
    """Run ``action(i)`` in ``count`` threads released at the same moment."""
    barrier = threading.Barrier(count)

    def run(index):
        barrier.wait()
        try:
            return action(index)
        except Exception as error:  # collected and checked by the test
            return error

    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, range(count)))


class DoubleClickTests(DBTestCase):
    def test_double_click_start_makes_one_attempt(self):
        results = at_once(lambda _: attempts.start_attempt(STUDENT, EXAM, self.db))
        created = [r for r in results if isinstance(r, dict)]
        blocked = [r for r in results if isinstance(r, DuplicateAttemptError)]
        self.assertEqual((len(created), len(blocked)), (1, CLICKS - 1), results)
        self.assertEqual(self.query("SELECT COUNT(*) FROM attempts")[0][0], 1)

    def test_double_click_submit_grades_once(self):
        attempt_id = attempts.start_attempt(STUDENT, EXAM, self.db)["attempt_id"]
        results = at_once(
            lambda _: grading.submit_attempt(attempt_id, STUDENT, self.db))
        self.assertTrue(all(isinstance(r, dict) for r in results), results)
        self.assertEqual(sum(not r["already_submitted"] for r in results), 1)

    def test_save_racing_submit_never_corrupts_score(self):
        attempt_id = attempts.start_attempt(STUDENT, EXAM, self.db)["attempt_id"]
        choice = self.correct_choice(1)

        def action(index):
            if index == 0:
                return grading.submit_attempt(attempt_id, STUDENT, self.db)
            return attempts.save_answer(attempt_id, STUDENT, 1, choice, self.db)

        results = at_once(action)
        for result in results:
            self.assertTrue(
                result is None or isinstance(result, (dict, AttemptLockedError)),
                result)
        score = self.query("SELECT score FROM attempts")[0][0]
        awarded = self.query("SELECT COALESCE(SUM(awarded_points), 0) FROM answers")
        self.assertEqual(score, awarded[0][0])


class LockingTests(DBTestCase):
    def test_many_students_at_once_no_lock_errors(self):
        students = list(range(100, 130))
        with transaction(self.db) as conn:
            conn.executemany(
                "INSERT INTO users VALUES (?, ?, 'Load Test', 'x', 'student')",
                [(i, f"load{i}") for i in students])
        correct = {q: self.correct_choice(q) for q in range(1, 6)}

        def whole_exam(index):
            student = students[index]
            attempt_id = attempts.start_attempt(student, EXAM, self.db)["attempt_id"]
            for question_id, choice_id in correct.items():
                attempts.save_answer(attempt_id, student, question_id,
                                     choice_id, self.db)
                attempts.get_attempt(attempt_id, student, self.db)
            return grading.submit_attempt(attempt_id, student, self.db)["score"]

        self.assertEqual(at_once(whole_exam, len(students)), [6] * len(students))

    def test_separate_processes_no_lock_errors(self):
        script = textwrap.dedent("""
            import sys
            from services import attempt_service as a
            db, student = sys.argv[1], int(sys.argv[2])
            view = a.start_attempt(student, 1, db)
            for _ in range(10):
                for q in view["questions"]:
                    a.save_answer(view["attempt_id"], student, q["question_id"],
                                  q["choices"][0]["choice_id"], db)
        """)
        processes = [
            subprocess.Popen([sys.executable, "-c", script, self.db, str(student)],
                             cwd=ROOT, stderr=subprocess.PIPE, text=True)
            for student in (2, 3, 4)
        ]
        for process in processes:
            _, errors = process.communicate(timeout=90)
            self.assertEqual(process.returncode, 0, errors)
        self.assertEqual(self.query("SELECT COUNT(*) FROM answers")[0][0], 15)


class RestartTests(DBTestCase):
    def crash(self, body):
        """Run code in a new process that dies without any cleanup."""
        script = ("import os, sys\n"
                  "from db.connection import get_connection\n"
                  "from services import attempt_service as a\n"
                  "db = sys.argv[1]\n"
                  + textwrap.dedent(body) + "\nos._exit(9)\n")
        run = subprocess.run([sys.executable, "-c", script, self.db], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 9, run.stderr)

    def test_saved_answers_survive_a_crash(self):
        self.crash(f"""
            v = a.start_attempt({STUDENT}, 1, db, now={T0})
            q = v["questions"][0]
            a.save_answer(v["attempt_id"], {STUDENT}, q["question_id"],
                          q["choices"][0]["choice_id"], db, now={T0 + 1})
        """)
        attempt_id = self.query("SELECT id FROM attempts")[0][0]
        view = attempts.get_attempt(attempt_id, STUDENT, self.db, now=T0 + 100)
        self.assertEqual(view["status"], "in_progress")
        self.assertEqual(view["remaining_seconds"], LIMIT - 100)  # no reset
        first = view["questions"][0]
        self.assertEqual(first["selected_choice_id"], first["choices"][0]["choice_id"])
        with self.assertRaises(DuplicateAttemptError):
            attempts.start_attempt(STUDENT, EXAM, self.db, now=T0 + 100)

    def test_crash_in_the_middle_of_a_write_leaves_no_partial_data(self):
        self.crash("""
            conn = get_connection(db)
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("UPDATE exams SET title = 'half written'")
        """)
        self.assertNotEqual(self.query("SELECT title FROM exams")[0][0], "half written")
        self.assertEqual(self.query("PRAGMA integrity_check")[0][0], "ok")
        attempts.start_attempt(STUDENT, EXAM, self.db)  # lock was released


class ExpiredTimerTests(DBTestCase):
    def setUp(self):
        super().setUp()
        self.id = attempts.start_attempt(STUDENT, EXAM, self.db, now=T0)["attempt_id"]
        attempts.save_answer(self.id, STUDENT, 1, self.correct_choice(1),
                             self.db, now=T0 + 1)

    def row(self):
        return self.query("SELECT * FROM attempts WHERE id = ?", (self.id,))[0]

    def test_last_second_is_accepted(self):
        attempts.save_answer(self.id, STUDENT, 2, self.correct_choice(2),
                             self.db, now=T0 + LIMIT - 1)
        self.assertEqual(self.row()["status"], "in_progress")

    def test_late_answer_is_rejected_and_attempt_submitted(self):
        with self.assertRaises(AttemptExpiredError):
            attempts.save_answer(self.id, STUDENT, 2, self.correct_choice(2),
                                 self.db, now=T0 + LIMIT)
        row = self.row()
        self.assertEqual((row["status"], row["score"]), ("submitted", 1))
        with self.assertRaises(AttemptLockedError):
            attempts.save_answer(self.id, STUDENT, 2, self.correct_choice(2),
                                 self.db, now=T0 + LIMIT + 1)

    def test_opening_an_expired_attempt_submits_it(self):
        view = attempts.get_attempt(self.id, STUDENT, self.db, now=T0 + LIMIT + 999)
        self.assertEqual((view["status"], view["remaining_seconds"]), ("submitted", 0))
        self.assertEqual(self.row()["submitted_at"], T0 + LIMIT)

    def test_late_submit_uses_saved_answers(self):
        result = grading.submit_attempt(self.id, STUDENT, self.db, now=T0 + 99_999)
        self.assertEqual((result["score"], result["submitted_at"]), (1, T0 + LIMIT))

    def test_startup_cleanup_only_closes_expired_attempts(self):
        other = attempts.start_attempt(OTHER, EXAM, self.db, now=T0 + 600)
        self.assertEqual(grading.finalize_expired(self.db, now=T0 + LIMIT), 1)
        self.assertEqual(grading.finalize_expired(self.db, now=T0 + LIMIT), 0)
        view = attempts.get_attempt(other["attempt_id"], OTHER, self.db,
                                    now=T0 + LIMIT)
        self.assertEqual(view["status"], "in_progress")


if __name__ == "__main__":
    unittest.main()
