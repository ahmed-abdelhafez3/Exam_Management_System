"""Errors and small helpers shared by the services."""
from __future__ import annotations

import sqlite3
import time
from typing import Optional


class ExamError(Exception):
    """Base class: the message is safe to show to the user."""


class NotFoundError(ExamError):
    """The exam or attempt does not exist (or belongs to someone else)."""


class NotAllowedError(ExamError):
    """The user may not perform this action."""


class DuplicateAttemptError(ExamError):
    """The student already has an attempt for this exam."""

    def __init__(self, attempt_id: int, status: str) -> None:
        super().__init__("You already have an attempt for this exam.")
        self.attempt_id = attempt_id
        self.status = status


class AttemptLockedError(ExamError):
    """The attempt was submitted and can no longer change."""


class AttemptExpiredError(ExamError):
    """Time is up. The attempt has been submitted with the saved answers."""


class InvalidAnswerError(ExamError):
    """The question or choice is not part of this attempt."""


def current_time(now: Optional[int] = None) -> int:
    """Server time in epoch seconds. ``now`` exists only for tests."""
    return int(time.time()) if now is None else int(now)


def load_attempt(
    conn: sqlite3.Connection, attempt_id: int, student_id: int
) -> sqlite3.Row:
    """Fetch an attempt, but only for the student who owns it."""
    row = conn.execute(
        "SELECT * FROM attempts WHERE id = ? AND student_id = ?",
        (attempt_id, student_id),
    ).fetchone()
    if row is None:
        raise NotFoundError("Attempt not found.")
    return row
