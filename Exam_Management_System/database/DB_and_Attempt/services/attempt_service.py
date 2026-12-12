"""Start an attempt, read it back and save answers.

Guarantees:
  * one attempt per student per exam;
  * question and choice order is shuffled once and stored, so a page refresh
    or app restart shows the same order;
  * every answer is committed immediately;
  * the server clock decides the deadline, never the client.
"""
from __future__ import annotations

import random
import sqlite3
from typing import Optional

from db.connection import PathLike, connect, transaction
from services.common import (
    AttemptExpiredError,
    AttemptLockedError,
    DuplicateAttemptError,
    InvalidAnswerError,
    NotAllowedError,
    NotFoundError,
    current_time,
    load_attempt,
)
from services.grading_service import grade_in_transaction

_system_random = random.SystemRandom()


def start_attempt(
    student_id: int,
    exam_id: int,
    db_path: Optional[PathLike] = None,
    now: Optional[int] = None,
    rng: Optional[random.Random] = None,
) -> dict:
    """Create the student's only attempt and return it.

    Raises DuplicateAttemptError (it carries ``attempt_id`` so the caller can
    resume) if an attempt already exists.
    """
    rng = rng or _system_random
    with transaction(db_path) as conn:
        # BEGIN IMMEDIATE already holds the write lock, so no other request
        # can insert between this check and our insert.
        user = conn.execute(
            "SELECT role FROM users WHERE id = ?", (student_id,)
        ).fetchone()
        if user is None or user["role"] != "student":
            raise NotAllowedError("Only students can take exams.")

        existing = conn.execute(
            "SELECT id, status FROM attempts WHERE exam_id = ? AND student_id = ?",
            (exam_id, student_id),
        ).fetchone()
        if existing is not None:
            raise DuplicateAttemptError(existing["id"], existing["status"])

        exam = conn.execute(
            "SELECT duration_minutes, is_published FROM exams WHERE id = ?",
            (exam_id,),
        ).fetchone()
        if exam is None or not exam["is_published"]:
            raise NotFoundError("Exam is not available.")

        questions = conn.execute(
            "SELECT id, points FROM questions WHERE exam_id = ? ORDER BY position",
            (exam_id,),
        ).fetchall()
        if not questions:
            raise NotAllowedError("This exam has no questions.")

        started = current_time(now)
        attempt_id = conn.execute(
            "INSERT INTO attempts (exam_id, student_id, started_at, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (exam_id, student_id, started, started + exam["duration_minutes"] * 60),
        ).lastrowid

        questions = list(questions)
        rng.shuffle(questions)
        for order, question in enumerate(questions, start=1):
            _add_question(conn, attempt_id, question, order, rng)

        return _view(conn, load_attempt(conn, attempt_id, student_id), started)


def _add_question(
    conn: sqlite3.Connection,
    attempt_id: int,
    question: sqlite3.Row,
    order: int,
    rng: random.Random,
) -> None:
    choices = conn.execute(
        "SELECT id, is_correct FROM choices WHERE question_id = ? ORDER BY position",
        (question["id"],),
    ).fetchall()
    if len(choices) < 2 or sum(c["is_correct"] for c in choices) != 1:
        # Raising rolls back the whole attempt.
        raise NotAllowedError("This exam has an incomplete question.")

    conn.execute(
        "INSERT INTO attempt_questions (attempt_id, question_id, display_order, points) "
        "VALUES (?, ?, ?, ?)",
        (attempt_id, question["id"], order, question["points"]),
    )
    choices = list(choices)
    rng.shuffle(choices)
    conn.executemany(
        "INSERT INTO attempt_choices (attempt_id, question_id, choice_id, display_order) "
        "VALUES (?, ?, ?, ?)",
        [
            (attempt_id, question["id"], choice["id"], position)
            for position, choice in enumerate(choices, start=1)
        ],
    )


def get_attempt(
    attempt_id: int,
    student_id: int,
    db_path: Optional[PathLike] = None,
    now: Optional[int] = None,
) -> dict:
    """The attempt in its stored order, with saved answers (no answer key).

    If the timer has run out, the attempt is submitted first.
    """
    with connect(db_path) as conn:
        attempt = load_attempt(conn, attempt_id, student_id)

    if attempt["status"] == "in_progress" and current_time(now) >= attempt["expires_at"]:
        with transaction(db_path) as conn:
            attempt = load_attempt(conn, attempt_id, student_id)
            if attempt["status"] == "in_progress":  # nobody beat us to it
                grade_in_transaction(conn, attempt, current_time(now))

    with connect(db_path) as conn:
        conn.execute("BEGIN")  # one consistent snapshot for all the reads
        try:
            attempt = load_attempt(conn, attempt_id, student_id)
            return _view(conn, attempt, current_time(now))
        finally:
            conn.execute("ROLLBACK")


def save_answer(
    attempt_id: int,
    student_id: int,
    question_id: int,
    choice_id: int,
    db_path: Optional[PathLike] = None,
    now: Optional[int] = None,
) -> None:
    """Save or change one answer. Repeating the same call is harmless."""
    expired = False
    with transaction(db_path) as conn:
        attempt = load_attempt(conn, attempt_id, student_id)
        if attempt["status"] != "in_progress":
            raise AttemptLockedError("This attempt is already submitted.")

        moment = current_time(now)
        if moment >= attempt["expires_at"]:
            # Do not raise inside the block: that would undo the grading.
            grade_in_transaction(conn, attempt, moment)
            expired = True
        else:
            valid = conn.execute(
                "SELECT 1 FROM attempt_choices "
                "WHERE attempt_id = ? AND question_id = ? AND choice_id = ?",
                (attempt_id, question_id, choice_id),
            ).fetchone()
            if valid is None:
                raise InvalidAnswerError("That choice is not part of this question.")
            conn.execute(
                "INSERT INTO answers (attempt_id, question_id, choice_id, saved_at) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT (attempt_id, question_id) DO UPDATE SET "
                "choice_id = excluded.choice_id, saved_at = excluded.saved_at",
                (attempt_id, question_id, choice_id, moment),
            )
    if expired:
        raise AttemptExpiredError("Time is up. Your saved answers were submitted.")


def _view(conn: sqlite3.Connection, attempt: sqlite3.Row, now: int) -> dict:
    """Student-facing data. Never includes which choice is correct."""
    rows = conn.execute(
        """
        SELECT aq.question_id, q.body AS question, aq.points,
               c.id AS choice_id, c.body AS choice,
               a.choice_id AS selected
          FROM attempt_questions aq
          JOIN questions q        ON q.id = aq.question_id
          JOIN attempt_choices ac ON ac.attempt_id = aq.attempt_id
                                 AND ac.question_id = aq.question_id
          JOIN choices c          ON c.id = ac.choice_id
          LEFT JOIN answers a     ON a.attempt_id = aq.attempt_id
                                 AND a.question_id = aq.question_id
         WHERE aq.attempt_id = ?
         ORDER BY aq.display_order, ac.display_order
        """,
        (attempt["id"],),
    ).fetchall()

    questions: dict[int, dict] = {}
    for row in rows:
        question = questions.setdefault(
            row["question_id"],
            {
                "question_id": row["question_id"],
                "body": row["question"],
                "points": row["points"],
                "selected_choice_id": row["selected"],
                "choices": [],
            },
        )
        question["choices"].append(
            {"choice_id": row["choice_id"], "body": row["choice"]}
        )

    remaining = 0
    if attempt["status"] == "in_progress":
        remaining = max(0, attempt["expires_at"] - now)
    return {
        "attempt_id": attempt["id"],
        "exam_id": attempt["exam_id"],
        "status": attempt["status"],
        "started_at": attempt["started_at"],
        "expires_at": attempt["expires_at"],
        "remaining_seconds": remaining,
        "questions": list(questions.values()),
    }
