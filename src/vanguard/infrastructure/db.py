"""SQLite connection conventions: foreign_keys ON, parameterized SQL, transactions."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class DatabaseError(RuntimeError):
    """Database integrity or connection error."""


def connect(path: str | Path, *, create: bool = True) -> sqlite3.Connection:
    """Open a SQLite connection with foreign_keys enabled and verified."""
    p = Path(path)
    if not create and not p.exists():
        raise DatabaseError(f"database does not exist: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    # WAL is suitable for a single-user desktop app; verified by tests.
    conn.execute("PRAGMA journal_mode = WAL")
    fk = conn.execute("PRAGMA foreign_keys").fetchone()
    if fk is None or int(fk[0]) != 1:
        conn.close()
        raise DatabaseError("PRAGMA foreign_keys is not ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Explicit transaction. Rolls back on any exception."""
    conn.execute("BEGIN")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def integrity_ok(conn: sqlite3.Connection) -> bool:
    row = conn.execute("PRAGMA integrity_check").fetchone()
    return row is not None and row[0] == "ok"


def foreign_key_violations(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(conn.execute("PRAGMA foreign_key_check"))
