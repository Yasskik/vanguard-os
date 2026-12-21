"""Backup and restore foundation with staged validation."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from vanguard import __version__
from vanguard.infrastructure.db import connect, integrity_ok
from vanguard.infrastructure.migrations import SCHEMA_VERSION, current_user_version


class BackupError(RuntimeError):
    """Backup or restore validation failure."""


@dataclass
class BackupManifest:
    database: str
    sha256: str
    schema_version: int
    app_version: str
    created_at: str
    workspace_kind: str
    workspace_id: str


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup(
    db_path: Path,
    backups_dir: Path,
    *,
    workspace_kind: str,
    workspace_id: str,
) -> Path:
    """Create a consistent SQLite snapshot plus a SHA-256 manifest."""
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = backups_dir / f"{workspace_kind}-{stamp}"
    dest.mkdir(parents=True, exist_ok=False)
    db_name = "workspace.sqlite"
    tmp = dest / (db_name + ".tmp")
    final = dest / db_name

    src = connect(db_path, create=False)
    try:
        schema = current_user_version(src)
        dst = sqlite3.connect(str(tmp))
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()

    tmp.replace(final)
    digest = sha256_file(final)
    man = BackupManifest(
        database=db_name,
        sha256=digest,
        schema_version=schema,
        app_version=__version__,
        created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        workspace_kind=workspace_kind,
        workspace_id=workspace_id,
    )
    (dest / "manifest.json").write_text(
        json.dumps(man.__dict__, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return dest


def _safe_relpath(name: str) -> str:
    if not name or name != Path(name).name:
        raise BackupError(f"unsafe database path in manifest: {name!r}")
    if ".." in name or name.startswith("/") or "\\" in name:
        raise BackupError(f"unsafe database path in manifest: {name!r}")
    return name


def restore_backup(
    backup_dir: Path,
    staging_dir: Path,
    *,
    target_db: Path | None = None,
    switch: bool = False,
) -> Path:
    """Validate a backup into staging. Optionally switch target_db after validation.

    Failed restore never replaces the existing database.
    """
    man_path = backup_dir / "manifest.json"
    if not man_path.exists():
        raise BackupError("manifest missing")
    try:
        data = json.loads(man_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BackupError("manifest is not valid JSON") from exc
    if not isinstance(data, dict):
        raise BackupError("manifest must be a JSON object")

    db_name = _safe_relpath(str(data.get("database", "")))
    expected = str(data.get("sha256", ""))
    schema = int(data.get("schema_version", -1))
    if schema < 1 or schema > SCHEMA_VERSION:
        raise BackupError(f"unsupported backup schema version: {schema}")

    src_db = backup_dir / db_name
    if not src_db.is_file():
        raise BackupError("backup database file missing")
    # Reject symlinks
    if src_db.is_symlink() or man_path.is_symlink():
        raise BackupError("symlink rejected in backup")

    actual = sha256_file(src_db)
    if actual != expected:
        raise BackupError("snapshot hash mismatch (corrupt or modified backup)")

    staging_dir.mkdir(parents=True, exist_ok=True)
    restored = staging_dir / "restored.sqlite"
    if restored.exists():
        restored.unlink()
    shutil.copy2(src_db, restored)

    # Verify the staged copy independently
    if sha256_file(restored) != expected:
        restored.unlink(missing_ok=True)
        raise BackupError("staged copy hash mismatch")

    conn = connect(restored, create=False)
    try:
        if not integrity_ok(conn):
            raise BackupError("restored database failed integrity_check")
        if current_user_version(conn) != schema:
            raise BackupError("restored user_version does not match manifest")
    finally:
        conn.close()

    if switch:
        if target_db is None:
            raise BackupError("target_db required when switch=True")
        target_db.parent.mkdir(parents=True, exist_ok=True)
        safety = target_db.with_suffix(target_db.suffix + ".pre-restore")
        if target_db.exists():
            shutil.copy2(target_db, safety)
        # Atomic-ish replace: copy to temp then rename
        tmp = target_db.with_suffix(target_db.suffix + ".new")
        shutil.copy2(restored, tmp)
        tmp.replace(target_db)

    return restored


def latest_backup_time(backups_dir: Path, workspace_kind: str) -> str | None:
    if not backups_dir.exists():
        return None
    candidates = sorted(
        [
            p
            for p in backups_dir.iterdir()
            if p.is_dir() and p.name.startswith(workspace_kind + "-")
        ],
        reverse=True,
    )
    for c in candidates:
        man = c / "manifest.json"
        if man.exists():
            try:
                data = json.loads(man.read_text(encoding="utf-8"))
                return str(data.get("created_at"))
            except (OSError, json.JSONDecodeError):
                continue
    return None
