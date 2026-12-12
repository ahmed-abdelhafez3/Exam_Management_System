"""Grade attempts atomically and lock them.

Grading, the final score and the 'submitted' status are written in ONE
transaction: either all of them are saved or none. After that the database
triggers keep the attempt read-only.
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from db.connection import PathLike, connect, transaction
from services.common import ExamError, current_time, load_attempt


def grade_in_transaction(
    conn: sqlite3.Connection, attempt: sqlite3.Row, now: int
) -> None:
    """Grade an open attempt. The caller must hold a write transaction."""
    if not conn.in_transaction:
        raise RuntimeError("grade_in_transaction() needs an open transaction")
    attempt_id = attempt["id"]

    conn.execute(
        """
        UPDATE answers
           SET is_correct = (SELECT c.is_correct FROM choices c
                              WHERE c.id = answers.choice_id),
               awarded_points = (SELECT c.is_correct * aq.points
                                   FROM choices c
                                   JOIN attempt_questions aq
                                     ON aq.attempt_id = answers.attempt_id
                                    AND aq.question_id = answers.question_id
                                  WHERE c.id = answers.choice_id)
         WHERE attempt_id = ?
        """,
        (attempt_id,),
    )
    score = conn.execute(
        "SELECT COALESCE(SUM(awarded_points), 0) FROM answers WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()[0]
    max_score = conn.execute(
        "SELECT COALESCE(SUM(points), 0) FROM attempt_questions WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()[0]

    # A late submission is stamped with the deadline, not the click time.
    submitted_at = min(now, attempt["expires_at"])
    changed = conn.execute(
        "UPDATE attempts SET status = 'submitted', submitted_at = ?, "
        "score = ?, max_score = ? WHERE id = ? AND status = 'in_progress'",
        (submitted_at, score, max_score, attempt_id),
    ).rowcount
    if changed != 1:
        raise ExamError("Attempt could not be submitted.")


def _result(conn: sqlite3.Connection, attempt: sqlite3.Row) -> dict:
    rows = conn.execute(
        """
        SELECT aq.question_id, aq.display_order, aq.points, a.choice_id,
               COALESCE(a.is_correct, 0)     AS is_correct,
               COALESCE(a.awarded_points, 0) AS awarded_points
          FROM attempt_questions aq
          LEFT JOIN answers a
            ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
         WHERE aq.attempt_id = ?
         ORDER BY aq.display_order
        """,
        (attempt["id"],),
    ).fetchall()
    return {
        "attempt_id": attempt["id"],
        "exam_id": attempt["exam_id"],
        "status": attempt["status"],
        "score": attempt["score"],
        "max_score": attempt["max_score"],
        "submitted_at": attempt["submitted_at"],
        "questions": [
            {**dict(row), "is_correct": bool(row["is_correct"])} for row in rows
        ],
    }


def submit_attempt(
    attempt_id: int,
    student_id: int,
    db_path: Optional[PathLike] = None,
    now: Optional[int] = None,
) -> dict:
    """Submit and grade. Safe to call twice (double-click).

    The second call changes nothing and returns the stored result with
    ``already_submitted=True``. Submitting after the deadline is accepted
    and grades only what was saved in time.
    """
    with transaction(db_path) as conn:
        attempt = load_attempt(conn, attempt_id, student_id)
        already = attempt["status"] == "submitted"
        if not already:
            # Read the clock after the write lock is ours.
            grade_in_transaction(conn, attempt, current_time(now))
            attempt = load_attempt(conn, attempt_id, student_id)
        result = _result(conn, attempt)
    result["already_submitted"] = already
    return result


def get_result(
    attempt_id: int, student_id: int, db_path: Optional[PathLike] = None
) -> dict:
    """Result of a submitted attempt."""
    with connect(db_path) as conn:
        attempt = load_attempt(conn, attempt_id, student_id)
        if attempt["status"] != "submitted":
            raise ExamError("This attempt has not been submitted yet.")
        return _result(conn, attempt)


def finalize_expired(
    db_path: Optional[PathLike] = None, now: Optional[int] = None
) -> int:
    """Submit every open attempt whose time is over; return how many.

    Call it when the application starts (covers timers that ran out while
    the app was closed) and optionally on a periodic timer.
    """
    with transaction(db_path) as conn:
        moment = current_time(now)
        expired = conn.execute(
            "SELECT * FROM attempts WHERE status = 'in_progress' AND expires_at <= ?",
            (moment,),
        ).fetchall()
        for attempt in expired:
            grade_in_transaction(conn, attempt, moment)
    return len(expired)
