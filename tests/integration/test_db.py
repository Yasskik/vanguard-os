"""Integration: SQLite conventions, FK, rollback, persistence."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.migrations import migrate


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "t.sqlite"
    migrate(path)
    return path


def test_foreign_keys_on(db: Path) -> None:
    conn = connect(db, create=False)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_persistence_after_reopen(db: Path) -> None:
    conn = connect(db, create=False)
    with transaction(conn):
        conn.execute(
            "INSERT INTO setting (key, value) VALUES (?, ?)",
            ("theme_test", "light"),
        )
        record_event(conn, action="setting.set", summary="theme_test")
    conn.close()
    conn = connect(db, create=False)
    assert conn.execute("SELECT value FROM setting WHERE key='theme_test'").fetchone()[0] == "light"
    assert conn.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0] >= 1
    conn.close()


def test_forced_rollback_leaves_no_partial(db: Path) -> None:
    conn = connect(db, create=False)
    before_settings = conn.execute("SELECT COUNT(*) FROM setting").fetchone()[0]
    before_audit = conn.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError), transaction(conn):
        conn.execute("INSERT INTO setting (key, value) VALUES (?, ?)", ("a", "1"))
        record_event(conn, action="will_rollback")
        # duplicate PK
        conn.execute("INSERT INTO setting (key, value) VALUES (?, ?)", ("a", "2"))
    conn.close()
    conn = connect(db, create=False)
    assert conn.execute("SELECT COUNT(*) FROM setting").fetchone()[0] == before_settings
    assert conn.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0] == before_audit
    conn.close()


def test_duplicate_source_hash_rejected(db: Path) -> None:
    conn = connect(db, create=False)
    with transaction(conn):
        conn.execute(
            "INSERT INTO source_document (id, sha256, original_name, added_at) VALUES (?, ?, ?, ?)",
            ("id-1", "b" * 64, "a.md", "2026-01-01T00:00:00Z"),
        )
    with pytest.raises(sqlite3.IntegrityError), transaction(conn):
        conn.execute(
            "INSERT INTO source_document (id, sha256, original_name, added_at) VALUES (?, ?, ?, ?)",
            ("id-2", "b" * 64, "b.md", "2026-01-01T00:00:00Z"),
        )
    conn.close()
