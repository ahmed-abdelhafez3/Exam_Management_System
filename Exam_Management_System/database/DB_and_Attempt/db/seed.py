"""Create the database and fill it with demo data.

    python -m db.seed            # safe to run many times
    python -m db.seed --reset    # delete the database first (close the app!)
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow: python db/seed.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.connection import connect, init_db, resolve_db_path, transaction  # noqa: E402

DEMO_PASSWORD = "pass123"  # demo accounts only

USERS = [
    (1, "instructor", "Demo Instructor", "instructor"),
    (2, "student1", "Student One", "student"),
    (3, "student2", "Student Two", "student"),
    (4, "student3", "Student Three", "student"),
]

# (exam id, title, description, minutes, published)
EXAMS = [
    (1, "Information Systems - Quiz 1", "Basic IS concepts.", 15, 1),
]

# (question id, exam id, text, points, [choices]); the FIRST choice is correct.
QUESTIONS = [
    (1, 1, "What does DBMS stand for?", 1,
     ["Database Management System", "Data Backup Management Service",
      "Digital Binary Memory System", "Database Monitoring Software"]),
    (2, 1, "Which key uniquely identifies a row in a table?", 1,
     ["Primary key", "Foreign key", "Search key", "Sort key"]),
    (3, 1, "Which ACID property means 'all or nothing'?", 2,
     ["Atomicity", "Consistency", "Isolation", "Durability"]),
    (4, 1, "Which system supports daily business transactions?", 1,
     ["TPS", "DSS", "ESS", "Expert system"]),
    (5, 1, "Which SQL statement retrieves data?", 1,
     ["SELECT", "UPDATE", "INSERT", "DELETE"]),
]


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Format: pbkdf2_sha256$iterations$salt_hex$hash_hex"""
    salt = salt or os.urandom(16)
    iterations = 200_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def seed(db_path=None) -> None:
    init_db(db_path)
    with transaction(db_path) as conn:
        for user_id, username, full_name, role in USERS:
            conn.execute(
                "INSERT INTO users (id, username, full_name, password_hash, role) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (user_id, username, full_name, hash_password(DEMO_PASSWORD), role),
            )
        for exam in EXAMS:
            conn.execute(
                "INSERT INTO exams (id, title, description, duration_minutes, "
                "is_published, created_by) VALUES (?, ?, ?, ?, ?, 1) "
                "ON CONFLICT(id) DO NOTHING",
                exam,
            )
        positions: dict[int, int] = {}
        for question_id, exam_id, body, points, choices in QUESTIONS:
            positions[exam_id] = positions.get(exam_id, 0) + 1
            conn.execute(
                "INSERT INTO questions (id, exam_id, body, points, position) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (question_id, exam_id, body, points, positions[exam_id]),
            )
            for index, text in enumerate(choices, start=1):
                conn.execute(
                    "INSERT INTO choices (id, question_id, body, is_correct, position) "
                    "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                    (question_id * 100 + index, question_id, text,
                     int(index == 1), index),
                )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the exam database.")
    parser.add_argument("--db", help="database file (default: db/exam.db)")
    parser.add_argument("--reset", action="store_true", help="delete existing data")
    args = parser.parse_args()

    path = resolve_db_path(args.db)
    if args.reset:
        for suffix in ("", "-wal", "-shm"):
            Path(f"{path}{suffix}").unlink(missing_ok=True)

    seed(path)
    with connect(path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "exams", "questions", "choices")
        }
    print(f"Seed OK -> {path}")
    print(", ".join(f"{name}: {count}" for name, count in counts.items()))
    print(f"Demo login: student1 / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
