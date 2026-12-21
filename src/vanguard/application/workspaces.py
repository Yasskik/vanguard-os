"""Workspace create/open and demo/real separation."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.db import connect, integrity_ok, transaction
from vanguard.infrastructure.manifest import (
    WorkspaceManifest,
    new_manifest,
    read_manifest,
    write_manifest,
)
from vanguard.infrastructure.migrations import SCHEMA_VERSION, migrate
from vanguard.infrastructure.paths import AppPaths


@dataclass
class Workspace:
    kind: str
    path: Path
    db_path: Path
    manifest: WorkspaceManifest

    @property
    def sample_mode(self) -> bool:
        return self.kind == "demo"


def _seed_demo(conn: sqlite3.Connection) -> None:
    """Seed demo workspace with a synthetic source document only (no financial facts)."""
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Deterministic synthetic hash for the kit source note name.
    sha = "a" * 64
    conn.execute(
        "INSERT OR IGNORE INTO source_document (id, sha256, original_name, added_at) "
        "VALUES (?, ?, ?, ?)",
        ("00000000-0000-4000-8000-000000000001", sha, "synthetic_corporate_source.md", now),
    )
    record_event(
        conn,
        action="workspace.seed_demo",
        entity_type="workspace",
        summary="Seeded synthetic source document placeholder",
    )


def open_or_create_workspace(paths: AppPaths, kind: str) -> Workspace:
    if kind not in {"demo", "real"}:
        raise ValueError(f"unknown workspace kind: {kind}")
    paths.ensure()
    ws_dir = paths.workspace_dir(kind)
    ws_dir.mkdir(parents=True, exist_ok=True)
    db_path = paths.workspace_db(kind)
    man_path = paths.workspace_manifest(kind)

    if not man_path.exists():
        man = new_manifest(kind)
        write_manifest(man_path, man)
    else:
        man = read_manifest(man_path)
        if man.kind != kind:
            raise ValueError(f"manifest kind {man.kind} does not match requested {kind}")

    migrate(db_path)

    conn = connect(db_path)
    try:
        with transaction(conn):
            conn.execute(
                "INSERT INTO workspace_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("workspace_id", man.workspace_id),
            )
            conn.execute(
                "INSERT INTO workspace_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("kind", kind),
            )
            if kind == "demo":
                existing = conn.execute("SELECT COUNT(*) FROM source_document").fetchone()
                if existing and int(existing[0]) == 0:
                    _seed_demo(conn)
            record_event(
                conn,
                action="workspace.open",
                entity_type="workspace",
                entity_id=man.workspace_id,
                summary=f"Opened {kind} workspace",
            )
        if not integrity_ok(conn):
            raise RuntimeError("workspace failed integrity_check after open")
    finally:
        conn.close()

    # Refresh schema version on manifest if needed
    if man.schema_version != SCHEMA_VERSION:
        man.schema_version = SCHEMA_VERSION
        write_manifest(man_path, man)

    return Workspace(kind=kind, path=ws_dir, db_path=db_path, manifest=man)


def workspace_counts(db_path: Path) -> dict[str, int]:
    conn = connect(db_path, create=False)
    try:

        def count(table: str) -> int:
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            return int(row[0]) if row else 0

        return {
            "source_documents": count("source_document"),
            "audit_events": count("audit_event"),
            "settings": count("setting"),
        }
    finally:
        conn.close()
