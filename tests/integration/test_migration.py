"""Migration success, failure leaves original usable, newer schema refused."""

from __future__ import annotations

from pathlib import Path

import pytest

from vanguard.infrastructure.db import DatabaseError, connect, integrity_ok
from vanguard.infrastructure.migrations import (
    SCHEMA_VERSION,
    Migration,
    current_user_version,
    migrate,
)


def test_fresh_migrates_to_v1(tmp_path: Path) -> None:
    db = tmp_path / "fresh.sqlite"
    version = migrate(db)
    assert version == SCHEMA_VERSION
    conn = connect(db, create=False)
    assert current_user_version(conn) == SCHEMA_VERSION
    assert integrity_ok(conn)
    tables = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    assert "workspace_meta" in tables
    assert "schema_migration" in tables
    assert "audit_event" in tables
    assert "source_document" in tables
    conn.close()


def test_migration_failure_leaves_original(tmp_path: Path) -> None:
    db = tmp_path / "ws.sqlite"
    migrate(db)
    conn = connect(db, create=False)
    with conn:
        conn.execute("BEGIN")
        conn.execute("INSERT INTO setting (key, value) VALUES ('keep', 'yes')")
        conn.execute("COMMIT")
    conn.close()
    before = db.read_bytes()

    # Inject a fake next migration that fails
    bad = Migration(version=2, name="boom", sql="CREATE TABLE boom (id TEXT);")
    from vanguard.infrastructure import migrations as migmod

    original = migmod.load_migrations()
    with pytest.raises(DatabaseError):
        migrate(db, migrations=original + [bad], fail_at_version=2)

    # Original data still present and usable
    conn = connect(db, create=False)
    assert current_user_version(conn) == SCHEMA_VERSION
    assert conn.execute("SELECT value FROM setting WHERE key='keep'").fetchone()[0] == "yes"
    assert integrity_ok(conn)
    conn.close()
    # File was restored or left at v1; either way setting remains
    assert db.exists()
    assert len(db.read_bytes()) > 0
    _ = before  # documented: snapshot taken before attempted upgrade


def test_newer_schema_refused(tmp_path: Path) -> None:
    db = tmp_path / "newer.sqlite"
    migrate(db)
    conn = connect(db, create=False)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 5}")
    conn.close()
    with pytest.raises(DatabaseError, match="newer"):
        migrate(db)
