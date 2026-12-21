"""Ordered schema migrations with checksums, snapshots and safe failure."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path

from vanguard.infrastructure.db import (
    DatabaseError,
    connect,
    foreign_key_violations,
    integrity_ok,
)

SCHEMA_VERSION = 7


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def _load_bundled() -> list[Migration]:
    root = resources.files("vanguard.infrastructure.migrations")
    items: list[Migration] = []
    paths = [p for p in root.iterdir() if p.name.endswith(".sql")]
    for path in sorted(paths, key=lambda p: p.name):
        # 0001_initial.sql
        stem = path.name[: -len(".sql")]
        version_s, name = stem.split("_", 1)
        sql = path.read_text(encoding="utf-8")
        items.append(Migration(version=int(version_s), name=name, sql=sql))
    return items


def load_migrations() -> list[Migration]:
    return _load_bundled()


def current_user_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("PRAGMA user_version").fetchone()
    return int(row[0]) if row else 0


def applied_migrations(conn: sqlite3.Connection) -> list[int]:
    try:
        rows = conn.execute("SELECT version FROM schema_migration ORDER BY version").fetchall()
    except sqlite3.OperationalError:
        return []
    return [int(r[0]) for r in rows]


def _snapshot_before(db_path: Path) -> Path | None:
    if not db_path.exists():
        return None
    snap = db_path.with_suffix(db_path.suffix + ".pre-migrate")
    shutil.copy2(db_path, snap)
    return snap


def _split_sql(sql: str) -> list[str]:
    """Split SQL script into statements. No semicolon inside comments expected."""
    parts: list[str] = []
    for chunk in sql.split(";"):
        stmt = chunk.strip()
        if stmt:
            parts.append(stmt)
    return parts


def migrate(
    db_path: Path,
    *,
    migrations: list[Migration] | None = None,
    fail_at_version: int | None = None,
) -> int:
    """Apply pending migrations. On failure, leave the original DB usable.

    fail_at_version: test hook — raise after starting that version's transaction.
    """
    migrations = migrations or load_migrations()
    if not migrations:
        raise DatabaseError("no migrations found")
    target = max(m.version for m in migrations)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    snap = _snapshot_before(db_path)

    conn = connect(db_path)
    try:
        version = current_user_version(conn)
        if version > target:
            raise DatabaseError(
                f"database schema {version} is newer than this app supports ({target})"
            )
        for mig in sorted(migrations, key=lambda m: m.version):
            if mig.version <= version:
                # verify checksum if already recorded
                rows = applied_migrations(conn)
                if mig.version in rows:
                    row = conn.execute(
                        "SELECT checksum FROM schema_migration WHERE version = ?",
                        (mig.version,),
                    ).fetchone()
                    if row and row[0] != mig.checksum:
                        raise DatabaseError(
                            f"migration {mig.version} checksum mismatch "
                            f"(db={row[0][:12]}… code={mig.checksum[:12]}…)"
                        )
                continue
            # executescript auto-commits; apply statements inside our own transaction.
            conn.execute("BEGIN")
            try:
                if fail_at_version is not None and mig.version == fail_at_version:
                    raise DatabaseError(f"injected migration failure at version {mig.version}")
                for stmt in _split_sql(mig.sql):
                    conn.execute(stmt)
                now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                conn.execute(
                    "INSERT INTO schema_migration (version, name, checksum, applied_at) "
                    "VALUES (?, ?, ?, ?)",
                    (mig.version, mig.name, mig.checksum, now),
                )
                conn.execute(f"PRAGMA user_version = {mig.version}")
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            if foreign_key_violations(conn):
                raise DatabaseError("foreign key check failed after migration")
            if not integrity_ok(conn):
                raise DatabaseError("integrity check failed after migration")
            version = mig.version
        return version
    except Exception:
        conn.close()
        # Restore snapshot if we had one and the DB is broken / half-written.
        if snap is not None and snap.exists():
            # Replace failed DB with the pre-migration copy.
            try:
                # close any leftover WAL by removing and restoring
                for suffix in ("", "-wal", "-shm"):
                    p = Path(str(db_path) + suffix) if suffix else db_path
                    if p.exists() and suffix:
                        p.unlink()
                shutil.copy2(snap, db_path)
            except OSError:
                pass
        raise
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass
