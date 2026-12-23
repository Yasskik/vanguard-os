"""Local maintenance: verified backups, isolated restores, metadata-only diagnostics."""

from __future__ import annotations

import json
import platform
import shutil
import sqlite3
import sys
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vanguard import __version__
from vanguard.application.health import build_health
from vanguard.application.workspaces import Workspace
from vanguard.infrastructure import backup
from vanguard.infrastructure.db import connect, foreign_key_violations
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings


def backup_workspace(
    paths: AppPaths, workspace: Workspace, destination: Path | None = None
) -> Path:
    dest = destination if destination is not None else paths.backups_dir()
    # Do not place a backup under the data being backed up.
    if dest.resolve().is_relative_to(workspace.path.resolve()):
        raise backup.BackupError("Select a folder outside the active workspace")
    return backup.create_backup(
        workspace.db_path,
        dest,
        workspace_kind=workspace.kind,
        workspace_id=workspace.manifest.workspace_id,
    )


def daily_backup_if_due(paths: AppPaths, workspace: Workspace) -> Path | None:
    if not load_settings(paths.settings_file())["daily_backup"]:
        return None
    last = backup.latest_backup_time(
        paths.backups_dir(), workspace.kind, workspace.manifest.workspace_id
    )
    if last and datetime.fromisoformat(last).astimezone(UTC).date() == datetime.now(UTC).date():
        return None
    return backup_workspace(paths, workspace)


def preview_backup(source: Path) -> backup.BackupManifest:
    """Metadata only; integrity is checked during restore, not in this preview."""
    return backup._read_manifest(source)


def recover_to_new_root(source: Path, parent: Path) -> tuple[Path, str]:
    """Never overwrite the active data root or any existing directory."""
    manifest = preview_backup(source)
    if any(p.is_symlink() for p in (parent, *parent.parents)):
        raise backup.BackupError("Symlinked recovery destination rejected")
    if parent.resolve().is_relative_to(source.resolve()):
        raise backup.BackupError("Recovery destination must be outside the backup")
    if not parent.is_dir():
        raise backup.BackupError("Choose an existing recovery parent folder")
    root = parent / f"vanguard-recovered-{uuid.uuid4().hex[:12]}"
    root.mkdir(mode=0o700, exist_ok=False)
    stage = root / ".verify"
    paths = AppPaths(data_root=root)
    try:
        backup.restore_backup(
            source, stage, target_db=paths.workspace_db(manifest.workspace_kind), switch=True
        )
        shutil.rmtree(stage)
        return root, manifest.workspace_kind
    except BaseException:
        # root was created by this invocation, not supplied by the user.
        shutil.rmtree(root, ignore_errors=True)
        raise


def diagnostics(paths: AppPaths, workspace: Workspace) -> dict[str, Any]:
    """No personal paths, issuer names, IDs, financial facts or document contents."""
    health = build_health(paths, workspace)
    with closing(connect(workspace.db_path, create=False)) as conn:
        fk_violations = len(foreign_key_violations(conn))
    return {
        "app_version": __version__,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "platform": sys.platform,
        "architecture": platform.machine(),
        "workspace_kind": workspace.kind,
        "schema_version": health.schema_version,
        "integrity": health.integrity,
        "foreign_keys_enabled": bool(health.foreign_keys),
        "foreign_key_violations": fk_violations,
        "counts": health.counts,
        "latest_backup_manifest_time": health.last_backup,
        "free_disk_mib": shutil.disk_usage(paths.data_root).free // (1024 * 1024),
        "daily_backup": load_settings(paths.settings_file())["daily_backup"],
    }


def export_diagnostics(path: Path, payload: dict[str, Any]) -> None:
    # Never overwrite existing files; restrict the new file to current user's permissions.
    import os

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def recent_actions(workspace: Workspace) -> list[tuple[str, str]]:
    with closing(connect(workspace.db_path, create=False)) as conn:
        return [
            (str(row[0]), str(row[1]))
            for row in conn.execute(
                "SELECT occurred_at, action FROM audit_event ORDER BY occurred_at DESC, rowid DESC LIMIT 100"
            )
        ]
