"""Workspace health read-model for Overview and diagnostics."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from vanguard.application.workspaces import Workspace, workspace_counts
from vanguard.infrastructure.backup import latest_backup_time
from vanguard.infrastructure.db import connect, integrity_ok
from vanguard.infrastructure.migrations import current_user_version
from vanguard.infrastructure.paths import AppPaths


@dataclass
class HealthReport:
    workspace_id: str
    kind: str
    schema_version: int
    foreign_keys: int
    integrity: str
    counts: dict[str, int]
    last_backup: str | None


def build_health(paths: AppPaths, workspace: Workspace) -> HealthReport:
    conn = connect(workspace.db_path, create=False)
    try:
        fk = conn.execute("PRAGMA foreign_keys").fetchone()
        fk_on = int(fk[0]) if fk else 0
        integ = "ok" if integrity_ok(conn) else "FAILED"
        schema = current_user_version(conn)
    finally:
        conn.close()
    counts = workspace_counts(workspace.db_path)
    last = latest_backup_time(paths.backups_dir(), workspace.kind, workspace.manifest.workspace_id)
    return HealthReport(
        workspace_id=workspace.manifest.workspace_id,
        kind=workspace.kind,
        schema_version=schema,
        foreign_keys=fk_on,
        integrity=integ,
        counts=counts,
        last_backup=last,
    )


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None
