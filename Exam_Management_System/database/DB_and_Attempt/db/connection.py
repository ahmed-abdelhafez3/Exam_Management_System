"""SQLite3 connection helpers (WAL mode).

Rules used everywhere in the project:
  * One short-lived connection per operation. Never share a connection
    between threads.
  * Every write goes through ``transaction()``, which uses BEGIN IMMEDIATE:
    the write lock is taken up front, so two writers queue (busy_timeout)
    instead of failing half-way with "database is locked".
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Union

DB_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = DB_DIR / "schema.sql"
DEFAULT_DB_PATH = DB_DIR / "exam.db"
BUSY_TIMEOUT_MS = 10_000

PathLike = Union[str, os.PathLike]


def resolve_db_path(db_path: Optional[PathLike] = None) -> Path:
    """Explicit argument, then EXAM_DB_PATH env var, then db/exam.db."""
    return Path(db_path or os.environ.get("EXAM_DB_PATH") or DEFAULT_DB_PATH)


def get_connection(db_path: Optional[PathLike] = None) -> sqlite3.Connection:
    """Open a configured connection. The caller must close it."""
    path = resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # isolation_level=None: we control BEGIN/COMMIT ourselves.
    conn = sqlite3.connect(
        str(path), timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None
    )
    try:
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA foreign_keys = ON")
        # Makes delete triggers fire for INSERT OR REPLACE too.
        conn.execute("PRAGMA recursive_triggers = ON")
        mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        if mode.lower() != "wal":
            raise RuntimeError(f"Could not enable WAL mode (got {mode!r})")
        # FULL: a committed answer survives a power cut, not only an app crash.
        conn.execute("PRAGMA synchronous = FULL")
    except BaseException:
        conn.close()
        raise
    return conn


@contextmanager
def connect(db_path: Optional[PathLike] = None) -> Iterator[sqlite3.Connection]:
    """Connection that is always closed (use for reads)."""
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(db_path: Optional[PathLike] = None) -> Iterator[sqlite3.Connection]:
    """Atomic write: commit on success, roll back on any error."""
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def init_db(db_path: Optional[PathLike] = None) -> Path:
    """Create all tables, indexes and triggers if they do not exist."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect(db_path) as conn:
        conn.executescript(schema)
    return resolve_db_path(db_path)
