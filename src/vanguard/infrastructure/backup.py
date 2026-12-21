"""Backup and restore foundation with staged validation and attachment support."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
from dataclasses import dataclass, field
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
    attachments: dict[str, str] = field(default_factory=dict)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_relpath(name: str) -> str:
    if not name or name != Path(name).name:
        raise BackupError(f"unsafe database path in manifest: {name!r}")
    if ".." in name or name.startswith("/") or "\\" in name:
        raise BackupError(f"unsafe database path in manifest: {name!r}")
    return name


def _safe_attachment_relpath(rel: str) -> Path:
    if not rel or rel.startswith("/") or "\\" in rel or ".." in rel.split("/"):
        raise BackupError(f"unsafe attachment path in manifest: {rel!r}")
    parts = Path(rel).parts
    if len(parts) < 2 or parts[0] not in {"documents", "reports"}:
        raise BackupError(f"attachment path must live under documents/ or reports/: {rel!r}")
    return Path(*parts)


def create_backup(
    db_path: Path,
    backups_dir: Path,
    *,
    workspace_kind: str,
    workspace_id: str,
    documents_dir: Path | None = None,
) -> Path:
    """Create a consistent SQLite snapshot plus referenced immutable attachments & manifest."""
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = backups_dir / f"{workspace_kind}-{stamp}"
    # Avoid collision if called twice in the same second
    suffix = 1
    while dest.exists():
        dest = backups_dir / f"{workspace_kind}-{stamp}-{suffix}"
        suffix += 1
    dest.mkdir(parents=True, exist_ok=False)
    db_name = "workspace.sqlite"
    tmp = dest / (db_name + ".tmp")
    final = dest / db_name

    src = connect(db_path, create=False)
    referenced: list[tuple[str, str]] = []
    try:
        schema = current_user_version(src)
        # Collect referenced managed documents if column exists
        cols = {r[1] for r in src.execute("PRAGMA table_info(source_document)").fetchall()}
        if "managed_path" in cols:
            for row in src.execute(
                "SELECT managed_path, sha256 FROM source_document WHERE managed_path <> ''"
            ).fetchall():
                referenced.append((str(row[0]), str(row[1])))
        dv_tables = {
            r[0]
            for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "dossier_version" in dv_tables:
            for row in src.execute(
                "SELECT pdf_path, pdf_sha256 FROM dossier_version WHERE pdf_path <> ''"
            ).fetchall():
                referenced.append((str(row[0]), str(row[1])))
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

    attachments: dict[str, str] = {}
    ws_dir = db_path.parent
    for rel, expected_sha in referenced:
        rel_p = _safe_attachment_relpath(rel)
        # Locate source attachment in workspace_dir/rel or documents_dir
        src_att = (ws_dir / rel_p) if documents_dir is None else (documents_dir.parent / rel_p)
        if not src_att.is_file():
            raise BackupError(f"referenced document missing during backup: {rel}")
        actual_sha = sha256_file(src_att)
        if actual_sha != expected_sha:
            raise BackupError(f"referenced document hash mismatch during backup: {rel}")
        dst_att = dest / rel_p
        dst_att.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_att, dst_att)
        attachments[rel] = actual_sha

    man = BackupManifest(
        database=db_name,
        sha256=digest,
        schema_version=schema,
        app_version=__version__,
        created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        workspace_kind=workspace_kind,
        workspace_id=workspace_id,
        attachments=attachments,
    )
    (dest / "manifest.json").write_text(
        json.dumps(man.__dict__, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return dest


def restore_backup(
    backup_dir: Path,
    staging_dir: Path,
    *,
    target_db: Path | None = None,
    switch: bool = False,
) -> Path:
    """Validate backup DB and all attachments into staging; optionally switch target workspace.

    Failed restore never replaces the existing database or attachments.
    """
    man_path = backup_dir / "manifest.json"
    if not man_path.exists():
        raise BackupError("manifest missing")
    if man_path.is_symlink():
        raise BackupError("symlink rejected in backup")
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
    if src_db.is_symlink():
        raise BackupError("symlink rejected in backup")

    actual = sha256_file(src_db)
    if actual != expected:
        raise BackupError("snapshot hash mismatch (corrupt or modified backup)")

    staging_dir.mkdir(parents=True, exist_ok=True)
    restored = staging_dir / "restored.sqlite"
    if restored.exists():
        restored.unlink()
    shutil.copy2(src_db, restored)

    if sha256_file(restored) != expected:
        restored.unlink(missing_ok=True)
        raise BackupError("staged copy hash mismatch")

    manifest_atts = data.get("attachments", {})
    if not isinstance(manifest_atts, dict):
        raise BackupError("manifest attachments must be an object")

    # Verify DB integrity and check that every referenced document in DB is present & valid
    conn = connect(restored, create=False)
    db_refs: dict[str, str] = {}
    try:
        if not integrity_ok(conn):
            raise BackupError("restored database failed integrity_check")
        if current_user_version(conn) != schema:
            raise BackupError("restored user_version does not match manifest")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(source_document)").fetchall()}
        if "managed_path" in cols:
            for row in conn.execute(
                "SELECT managed_path, sha256 FROM source_document WHERE managed_path <> ''"
            ).fetchall():
                db_refs[str(row[0])] = str(row[1])
        dv_tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "dossier_version" in dv_tables:
            for row in conn.execute(
                "SELECT pdf_path, pdf_sha256 FROM dossier_version WHERE pdf_path <> ''"
            ).fetchall():
                db_refs[str(row[0])] = str(row[1])
    finally:
        conn.close()

    # Verify every attachment listed in manifest
    staged_atts: list[tuple[Path, Path]] = []
    for rel, exp_sha in manifest_atts.items():
        rel_p = _safe_attachment_relpath(str(rel))
        src_att = backup_dir / rel_p
        if src_att.is_symlink():
            raise BackupError(f"symlink rejected for attachment: {rel}")
        if not src_att.is_file():
            raise BackupError(f"attachment missing from backup: {rel}")
        if sha256_file(src_att) != str(exp_sha):
            raise BackupError(f"attachment hash mismatch (corrupt): {rel}")
        st_att = staging_dir / rel_p
        st_att.parent.mkdir(parents=True, exist_ok=True)
        if st_att.exists():
            os.chmod(st_att, stat.S_IRUSR | stat.S_IWUSR)
        shutil.copyfile(src_att, st_att)
        staged_atts.append((rel_p, st_att))

    # Every document referenced by the DB must be in the verified manifest attachments
    for rel, exp_sha in db_refs.items():
        if rel not in manifest_atts or str(manifest_atts[rel]) != exp_sha:
            raise BackupError(f"database references missing/unverified attachment: {rel}")

    if switch:
        if target_db is None:
            raise BackupError("target_db required when switch=True")
        target_db.parent.mkdir(parents=True, exist_ok=True)
        safety = target_db.with_suffix(target_db.suffix + ".pre-restore")
        if target_db.exists():
            shutil.copy2(target_db, safety)
        # Copy staged attachments into target workspace
        for rel_p, st_att in staged_atts:
            dst_att = target_db.parent / rel_p
            dst_att.parent.mkdir(parents=True, exist_ok=True)
            if dst_att.exists():
                os.chmod(dst_att, stat.S_IRUSR | stat.S_IWUSR)
            shutil.copyfile(st_att, dst_att)
            os.chmod(dst_att, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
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
