"""SQLite persistence layer for the authentication system."""
import sqlite3
from contextlib import contextmanager


class DuplicateUserError(Exception):
    """Raised when an email address already exists."""


class AdminAlreadyExistsError(Exception):
    """Raised when the initial administrator has already been created."""


class UserRepository:
    def __init__(self, db="exam.db"):
        self.db = db
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
                    salt TEXT NOT NULL,
                    pw_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('student','teacher','admin')),
                    failed INTEGER NOT NULL DEFAULT 0,
                    locked_until REAL NOT NULL DEFAULT 0
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)")

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db, timeout=10)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def add(self, email, salt, pw_hash, role):
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO users(email, salt, pw_hash, role) VALUES (?, ?, ?, ?)",
                    (email, salt, pw_hash, role),
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise DuplicateUserError(email) from exc
            raise

    def add_initial_admin(self, email, salt, pw_hash):
        """Create the first admin atomically; only one bootstrap can succeed."""
        try:
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                if conn.execute(
                    "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
                ).fetchone():
                    raise AdminAlreadyExistsError(
                        "An admin account already exists. Use the admin interface."
                    )
                conn.execute(
                    "INSERT INTO users(email, salt, pw_hash, role) VALUES (?, ?, ?, 'admin')",
                    (email, salt, pw_hash),
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise DuplicateUserError(email) from exc
            raise

    def get(self, email):
        """Return (salt, pw_hash, role, failed, locked_until), or None."""
        with self._connect() as conn:
            return conn.execute(
                """SELECT salt, pw_hash, role, failed, locked_until
                   FROM users WHERE email = ?""",
                (email,),
            ).fetchone()

    def record_failed_attempt(self, email, max_failed, locked_until):
        """Increment and apply lock in one write transaction."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """UPDATE users
                   SET failed = failed + 1,
                       locked_until = CASE
                           WHEN failed + 1 >= ? THEN MAX(locked_until, ?)
                           ELSE locked_until
                       END
                   WHERE email = ?""",
                (max_failed, locked_until, email),
            )
            row = conn.execute(
                "SELECT failed FROM users WHERE email = ?", (email,)
            ).fetchone()
            return row[0] if row else 0

    def reset_failed(self, email):
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET failed = 0, locked_until = 0 WHERE email = ?",
                (email,),
            )

    def delete(self, email):
        with self._connect() as conn:
            conn.execute("DELETE FROM users WHERE email = ?", (email,))

    def count_by_role(self, role):
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM users WHERE role = ?", (role,)).fetchone()
            return row[0] if row else 0
